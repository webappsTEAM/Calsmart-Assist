from datetime import timedelta
from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone
from apps.voice.models import VoiceReservation


class Command(BaseCommand):
    help = 'Report or delete expired voice reservation records (minimum retention 62 days).'

    def add_arguments(self, parser):
        parser.add_argument('--execute', action='store_true', help='Delete eligible records; default is a dry run.')

    def handle(self, *args, **options):
        days = max(62, settings.VOICE_RESERVATION_RETENTION_DAYS)
        queryset = VoiceReservation.objects.filter(created_at__lt=timezone.now() - timedelta(days=days))
        count = queryset.count()
        if options['execute']:
            queryset.delete()
        self.stdout.write(f"{'Deleted' if options['execute'] else 'Eligible'} reservations: {count}; retention: {days} days.")
