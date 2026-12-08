from django.conf import settings
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from datetime import timedelta
from .models import VoiceQuota, VoiceReservation


# Every transcription request is accounted at least this many seconds.
MIN_STT_SECONDS = 10


class QuotaExceeded(Exception):
    pass


class DuplicateVoiceRequest(Exception):
    pass


def admit_decode(session_id):
    """Atomically limit expensive decode attempts before invoking ffmpeg."""
    now = timezone.now().timestamp()
    with transaction.atomic():
        row = VoiceQuota.objects.select_for_update().get(pk='global')
        data = row.counters
        attempts = [entry for entry in data.get('decode_attempts', []) if entry[0] > now - 60]
        if (settings.VOICE_STT_MINUTE_REQUESTS <= 0 or settings.VOICE_DECODE_PER_SESSION_MINUTE <= 0
                or len(attempts) >= settings.VOICE_STT_MINUTE_REQUESTS
                or sum(1 for entry in attempts if entry[1] == str(session_id)) >= settings.VOICE_DECODE_PER_SESSION_MINUTE):
            raise QuotaExceeded()
        attempts.append([now, str(session_id)])
        data['decode_attempts'] = attempts
        row.counters = data
        row.save(update_fields=['counters'])


def reserve(session_id, kind, units, request_id, fingerprint=''):
    """Reserve before a call; never refund ambiguous failures. PostgreSQL required."""
    now = timezone.now()
    day, month = now.strftime('%Y-%m-%d'), now.strftime('%Y-%m')
    minute, hour = now.strftime('%Y-%m-%dT%H:%M'), now.strftime('%Y-%m-%dT%H')
    with transaction.atomic():
        row = VoiceQuota.objects.select_for_update().get(pk='global')
        prior = VoiceReservation.objects.filter(request_id=request_id).first()
        if prior:
            if prior.session_id != session_id or prior.kind != kind or prior.fingerprint != fingerprint:
                raise DuplicateVoiceRequest('Request identifier conflicts with an earlier request.')
            raise DuplicateVoiceRequest('Request was already submitted; its result is not retained.')
        if kind == 'stt':
            recent = VoiceReservation.objects.filter(kind='stt')
            if recent.filter(created_at__gt=now - timedelta(minutes=1)).count() >= settings.VOICE_STT_MINUTE_REQUESTS:
                raise QuotaExceeded()
            for period, limit in ((timedelta(hours=1), settings.VOICE_STT_HOURLY_SECONDS),
                                  (timedelta(days=1), settings.VOICE_STT_DAILY_SECONDS)):
                used = recent.filter(created_at__gt=now - period).aggregate(total=Sum('units'))['total'] or 0
                if used + units > limit:
                    raise QuotaExceeded()
        data = row.counters
        # Remove old windows, including per-session counters.
        data = {k: v for k, v in data.items() if k == 'decode_attempts' or day in k or month in k}
        if kind == 'stt':
            entries = [(f'stt:minute:{minute}', 1, settings.VOICE_STT_MINUTE_REQUESTS),
                       (f'stt:hour:{hour}', units, settings.VOICE_STT_HOURLY_SECONDS),
                       (f'stt:requests:{day}', 1, settings.VOICE_STT_DAILY_REQUESTS),
                       (f'stt:seconds:{day}', units, settings.VOICE_STT_DAILY_SECONDS),
                       (f'stt:session:{session_id}:{day}', units, settings.VOICE_SESSION_STT_SECONDS)]
        else:
            entries = [(f'tts:chars:{month}', units, settings.VOICE_TTS_MONTHLY_CHARS),
                       (f'tts:session:{session_id}:{month}', units, settings.VOICE_SESSION_TTS_CHARS)]
        for key, amount, limit in entries:
            if limit <= 0 or data.get(key, 0) + amount > limit:
                raise QuotaExceeded()
        for key, amount, _ in entries:
            data[key] = data.get(key, 0) + amount
        row.counters = data
        row.save(update_fields=['counters'])
        VoiceReservation.objects.create(request_id=request_id, session_id=session_id, kind=kind, units=units, fingerprint=fingerprint)


def stt_status(session_id):
    """Read-only remaining speech-to-text allowance for one session (no lock, advisory).

    Reservations remain the enforcement point; this only lets the client choose
    between segmented live dictation and a single complete-recording request.
    """
    now = timezone.now()
    day, hour = now.strftime('%Y-%m-%d'), now.strftime('%Y-%m-%dT%H')
    row = VoiceQuota.objects.filter(pk='global').first()
    data = row.counters if row else {}
    minute_used = VoiceReservation.objects.filter(kind='stt', created_at__gt=now - timedelta(minutes=1)).count()
    seconds = min(settings.VOICE_SESSION_STT_SECONDS - data.get(f'stt:session:{session_id}:{day}', 0),
                  settings.VOICE_STT_DAILY_SECONDS - data.get(f'stt:seconds:{day}', 0),
                  settings.VOICE_STT_HOURLY_SECONDS - data.get(f'stt:hour:{hour}', 0))
    return {'seconds_remaining': max(0, seconds),
            'requests_remaining': max(0, settings.VOICE_STT_DAILY_REQUESTS - data.get(f'stt:requests:{day}', 0)),
            'minute_requests_remaining': max(0, settings.VOICE_STT_MINUTE_REQUESTS - minute_used),
            'min_seconds_per_request': MIN_STT_SECONDS}
