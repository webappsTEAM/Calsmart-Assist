from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone

from apps.uploads.lifecycle import cleanup_expired_visitor_documents


class Command(BaseCommand):
    help = 'Cleans up expired temporary visitor uploaded documents and their derived artifacts.'

    def add_arguments(self, parser):
        parser.add_argument('--batch-size', type=int, default=50)
        parser.add_argument('--dry-run', action='store_true',
                            help='Report expired documents eligible for cleanup without deleting anything.')

    def handle(self, *args, **options):
        if options['dry_run']:
            from apps.uploads.models import UploadedDocument
            eligible = UploadedDocument.objects.filter(
                Q(expires_at__lte=timezone.now()) & Q(status__in=['active', 'expired', 'deletion_failed'])).count()
            self.stdout.write(f'Dry run: {eligible} expired document(s) eligible for cleanup; nothing deleted.')
            return
        stats = cleanup_expired_visitor_documents(batch_size=options['batch_size'])
        self.stdout.write(
            self.style.SUCCESS(
                f"Cleanup complete: claimed={stats['claimed']}, deleted={stats['deleted']}, failed={stats['failed']}"
            )
        )
