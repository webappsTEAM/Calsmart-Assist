import json
from datetime import timedelta
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db.models import Sum
from django.utils import timezone
from apps.voice.models import VoiceReservation


class Command(BaseCommand):
    help = 'Show conservative local voice reservations, without visitor identifiers.'

    def handle(self, *args, **options):
        now = timezone.now()
        month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        stt = VoiceReservation.objects.filter(kind='stt', created_at__gt=now - timedelta(days=1))
        tts = VoiceReservation.objects.filter(kind='tts', created_at__gte=month)
        metrics = {
            'groq_requests_24h': (stt.count(), settings.VOICE_STT_DAILY_REQUESTS),
            'groq_reserved_seconds_24h': (stt.aggregate(n=Sum('units'))['n'] or 0, settings.VOICE_STT_DAILY_SECONDS),
            'google_reserved_chars_month': (tts.aggregate(n=Sum('units'))['n'] or 0, settings.VOICE_TTS_MONTHLY_CHARS),
        }
        output = {'notice': 'Reservations are conservative application counts, not provider billing or account-wide usage.', 'metrics': {}}
        for name, (used, limit) in metrics.items():
            percent = round(used * 100 / limit, 1) if limit > 0 else None
            output['metrics'][name] = {'reserved': used, 'limit': limit, 'percent': percent,
                                       'alert': limit <= 0 or percent >= settings.VOICE_QUOTA_ALERT_PERCENT}
        self.stdout.write(json.dumps(output))
