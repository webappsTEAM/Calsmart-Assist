import os
import socket
import time
import signal
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.conversations.queue_service import queue_service
from apps.notifications.transcript_service import (
    cleanup_expired_consultation_reports,
    close_inactive_sessions,
    dispatch_due_transcript_jobs,
)
from apps.staff.models import QueueWorkerHeartbeat
from apps.uploads.lifecycle import cleanup_expired_visitor_documents


class Command(BaseCommand):
    help = 'Runs the durable supervised background worker for AI FIFO queue turns, transcript emails, session expiry, and 5-day document cleanup.'

    def add_arguments(self, parser):
        parser.add_argument('--once', action='store_true', help='Process one sweep and exit cleanly (useful for cron/testing).')
        parser.add_argument('--poll-interval', type=float, default=2.0)
        parser.add_argument('--cleanup-interval', type=int, default=300, help='Seconds between temporary upload expiry sweeps (default 300s / 5m).')

    def handle(self, *args, **options):
        worker_id = f"{socket.gethostname()}-{os.getpid()}"
        running = True

        def _stop(*_):
            nonlocal running
            running = False

        try:
            signal.signal(signal.SIGINT, _stop)
            signal.signal(signal.SIGTERM, _stop)
        except Exception:
            pass

        last_cleanup = 0.0
        cleanup_interval = int(options['cleanup_interval'])
        poll_interval = float(options['poll_interval'])

        self.stdout.write(self.style.SUCCESS(f"Started CALDIM durable background worker: {worker_id}"))

        while running:
            now_mono = time.monotonic()
            try:
                QueueWorkerHeartbeat.objects.update_or_create(
                    worker_id=worker_id,
                    defaults={'pid': os.getpid(), 'status': 'active', 'last_seen_at': timezone.now()},
                )

                # 1. Process FIFO AI conversation turns (with lease recovery)
                while queue_service.claim_and_process_next_conversation(worker_id=worker_id):
                    pass

                # 2. Dispatch queued/retry-due consultation report emails (atomic claim + recovery)
                dispatch_due_transcript_jobs(batch_size=20, worker_id=worker_id)

                # 3. Periodic cleanup of expired temporary visitor uploads, expired reports & inactive sessions
                if options['once'] or (now_mono - last_cleanup) >= cleanup_interval:
                    cleanup_expired_visitor_documents(batch_size=50)
                    cleanup_expired_consultation_reports(batch_size=50)
                    close_inactive_sessions()
                    last_cleanup = now_mono

            except Exception as exc:
                self.stderr.write(self.style.ERROR(f"Worker cycle error: {exc}"))

            if options['once']:
                break
            time.sleep(poll_interval)
