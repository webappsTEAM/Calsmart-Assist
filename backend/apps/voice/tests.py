import uuid
from unittest.mock import patch
import requests
import threading
import io
from datetime import timedelta
from django.core.management import call_command
from django.utils import timezone
from django.test import TestCase, TransactionTestCase, override_settings
from django.db import close_old_connections, connection
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient
from apps.visitors.models import Visitor
from apps.sessions_app.models import VisitorSession
from apps.conversations.models import Conversation, ConversationMessage
from .quota import reserve, admit_decode, QuotaExceeded, DuplicateVoiceRequest
from .providers import InvalidAudio, split_speech


@override_settings(VOICE_ENABLED=True, GROQ_API_KEY='test-key')
class VoiceTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.visitor = Visitor.objects.create(full_name='Test', company_name='Test')
        self.session = VisitorSession.objects.create(visitor=self.visitor, session_token=uuid.uuid4())
        self.conv = Conversation.objects.create(visitor=self.visitor, session=self.session)
        self.message = ConversationMessage.objects.create(conversation=self.conv, role='assistant', content='Hello **world**')
        self.header = {'HTTP_X_SESSION_TOKEN': str(self.session.session_token)}

    @patch('apps.voice.views.enabled', return_value=True)
    def test_requires_session_and_conversation(self, _enabled):
        response = self.client.post('/api/v1/voice/transcribe/', {}, format='multipart')
        self.assertEqual(response.status_code, 401)
        response = self.client.post('/api/v1/voice/synthesize/', {'conversation_id': str(uuid.uuid4())}, format='json', **self.header)
        self.assertEqual(response.status_code, 403)

    @patch('apps.voice.views.enabled', return_value=True)
    @patch('apps.voice.views.reserve')
    @patch('apps.voice.views.transcribe', return_value=('hello', 'en'))
    @patch('apps.voice.views.decode_audio', return_value=(b'wav', 1.1))
    def test_transcription_returns_draft(self, decode, provider, reservation, _enabled):
        data = {'conversation_id': str(self.conv.id), 'request_id': str(uuid.uuid4()),
                'audio': SimpleUploadedFile('clip', b'abc'), 'language': 'en'}
        response = self.client.post('/api/v1/voice/transcribe/', data, format='multipart', **self.header)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['transcript'], 'hello')
        self.assertEqual(self.conv.messages.count(), 1)
        reservation.assert_called_once()

    @patch('apps.voice.views.enabled', return_value=True)
    @patch('apps.voice.views.reserve')
    @patch('apps.voice.views.synthesize', return_value=b'mp3')
    def test_synthesis_uses_owned_persisted_message(self, provider, reservation, _enabled):
        payload = {'conversation_id': str(self.conv.id), 'message_id': str(self.message.id), 'request_id': str(uuid.uuid4())}
        response = self.client.post('/api/v1/voice/synthesize/', payload, format='json', **self.header)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['audio_chunks'], ['bXAz'])
        provider.assert_called_once_with('Hello world', 'en-IN')
        payload['message_id'] = str(uuid.uuid4())
        self.assertEqual(self.client.post('/api/v1/voice/synthesize/', payload, format='json', **self.header).status_code, 404)

    @patch('apps.voice.views.enabled', return_value=True)
    @patch('apps.voice.views.reserve')
    @patch('apps.voice.views.synthesize', return_value=b'mp3')
    def test_synthesis_speaks_stored_narration_by_default_and_full_answer_on_request(self, provider, reservation, _enabled):
        message = ConversationMessage.objects.create(
            conversation=self.conv, role='assistant', content='### Plan\n\n| A | B |\n|---|---|\n| 1 | 2 |\n\nFull **answer**.',
            metadata={'speech_text': 'A short natural narration.'})
        payload = {'conversation_id': str(self.conv.id), 'message_id': str(message.id), 'request_id': str(uuid.uuid4())}
        self.assertEqual(self.client.post('/api/v1/voice/synthesize/', payload, format='json', **self.header).status_code, 200)
        provider.assert_called_once_with('A short natural narration.', 'en-IN')
        provider.reset_mock()
        payload.update(request_id=str(uuid.uuid4()), variant='full')
        self.assertEqual(self.client.post('/api/v1/voice/synthesize/', payload, format='json', **self.header).status_code, 200)
        spoken = provider.call_args[0][0]
        self.assertIn('Full answer', spoken)
        self.assertNotIn('**', spoken)
        self.assertNotIn('###', spoken)
        payload.update(request_id=str(uuid.uuid4()), variant='bogus')
        self.assertEqual(self.client.post('/api/v1/voice/synthesize/', payload, format='json', **self.header).status_code, 400)

    @patch('apps.voice.views.enabled', return_value=True)
    @patch('apps.voice.views.reserve')
    @patch('apps.voice.views.transcribe', side_effect=requests.Timeout())
    @patch('apps.voice.views.decode_audio', return_value=(b'wav', 1))
    def test_timeout_is_sanitized(self, decode, provider, reservation, _enabled):
        data = {'conversation_id': str(self.conv.id), 'request_id': str(uuid.uuid4()), 'audio': SimpleUploadedFile('clip', b'abc')}
        self.assertEqual(self.client.post('/api/v1/voice/transcribe/', data, format='multipart', **self.header).status_code, 504)

    @patch('apps.voice.views.enabled', return_value=True)
    @patch('apps.voice.views.decode_audio', side_effect=InvalidAudio('Invalid audio.'))
    @patch('apps.voice.views.transcribe')
    def test_invalid_audio_never_reaches_provider(self, provider, decode, _enabled):
        data = {'conversation_id': str(self.conv.id), 'request_id': str(uuid.uuid4()), 'audio': SimpleUploadedFile('bad', b'bad')}
        self.assertEqual(self.client.post('/api/v1/voice/transcribe/', data, format='multipart', **self.header).status_code, 400)
        provider.assert_not_called()

    @override_settings(GROQ_API_KEY='')
    @patch('apps.voice.views.enabled', return_value=True)
    @patch('apps.voice.views.transcribe')
    def test_missing_groq_credentials_fail_closed(self, provider, _enabled):
        data = {'conversation_id': str(self.conv.id), 'request_id': str(uuid.uuid4()), 'audio': SimpleUploadedFile('clip', b'a')}
        self.assertEqual(self.client.post('/api/v1/voice/transcribe/', data, format='multipart', **self.header).status_code, 503)
        provider.assert_not_called()

    def test_quota_reservation_and_duplicate(self):
        rid = uuid.uuid4()
        reserve(self.session.id, 'stt', 10, rid)
        with self.assertRaises(DuplicateVoiceRequest):
            reserve(self.session.id, 'stt', 10, rid)
        with self.assertRaises(DuplicateVoiceRequest):
            reserve(self.session.id, 'stt', 10, rid, 'different-fingerprint')

    def test_quota_monitor_and_retention_dry_run(self):
        from .models import VoiceReservation
        current = uuid.uuid4()
        reserve(self.session.id, 'stt', 10, current, 'current')
        old = VoiceReservation.objects.create(request_id=uuid.uuid4(), session_id=self.session.id, kind='stt', units=10)
        VoiceReservation.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=100))
        output = io.StringIO()
        call_command('voice_quota_status', stdout=output)
        self.assertIn('groq_reserved_seconds_24h', output.getvalue())
        self.assertNotIn(str(self.session.id), output.getvalue())
        call_command('cleanup_voice_reservations', stdout=io.StringIO())
        self.assertTrue(VoiceReservation.objects.filter(pk=old.pk).exists())
        call_command('cleanup_voice_reservations', '--execute', stdout=io.StringIO())
        self.assertFalse(VoiceReservation.objects.filter(pk=old.pk).exists())
        self.assertTrue(VoiceReservation.objects.filter(pk=current).exists())

    @override_settings(VOICE_STT_DAILY_SECONDS=5)
    def test_quota_exhaustion(self):
        with self.assertRaises(QuotaExceeded):
            reserve(self.session.id, 'stt', 10, uuid.uuid4())

    def test_unicode_speech_chunks_obey_byte_limit_without_truncation(self):
        text = ('வணக்கம் दुनिया 123. ' * 20).strip()
        chunks = split_speech(text, 80, 30)
        self.assertTrue(all(len(part.encode('utf-8')) <= 80 for part in chunks))
        self.assertEqual(' '.join(chunks), text)
        with self.assertRaises(ValueError):
            split_speech(text, 80, 1)

    @override_settings(VOICE_TTS_MAX_BYTES=50, VOICE_TTS_MAX_CHUNKS=20)
    @patch('apps.voice.views.enabled', return_value=True)
    @patch('apps.voice.views.reserve')
    @patch('apps.voice.views.synthesize', return_value=b'audio')
    def test_long_synthesis_reserves_once_before_chunks(self, provider, reservation, _enabled):
        self.message.content = 'வணக்கம் உலகம். ' * 12
        self.message.save(update_fields=['content'])
        payload = {'conversation_id': str(self.conv.id), 'message_id': str(self.message.id), 'request_id': str(uuid.uuid4())}
        response = self.client.post('/api/v1/voice/synthesize/', payload, format='json', **self.header)
        self.assertEqual(response.status_code, 200)
        self.assertGreater(len(response.data['audio_chunks']), 1)
        reservation.assert_called_once()
        self.assertEqual(provider.call_count, len(response.data['audio_chunks']))

    @override_settings(VOICE_DECODE_PER_SESSION_MINUTE=1)
    def test_decode_rate_limit_precedes_provider(self):
        admit_decode(self.session.id)
        with self.assertRaises(QuotaExceeded):
            admit_decode(self.session.id)

    @override_settings(VOICE_TTS_MAX_BYTES=50, VOICE_TTS_MAX_CHUNKS=20)
    @patch('apps.voice.views.enabled', return_value=True)
    @patch('apps.voice.views.reserve')
    @patch('apps.voice.views.synthesize', side_effect=[b'first', requests.Timeout()])
    def test_partial_synthesis_failure_returns_no_audio(self, provider, reservation, _enabled):
        self.message.content = 'வணக்கம் உலகம். ' * 12
        self.message.save(update_fields=['content'])
        payload = {'conversation_id': str(self.conv.id), 'message_id': str(self.message.id), 'request_id': str(uuid.uuid4())}
        response = self.client.post('/api/v1/voice/synthesize/', payload, format='json', **self.header)
        self.assertEqual(response.status_code, 504)
        self.assertNotIn('audio_chunks', response.data)
        reservation.assert_called_once()

    @override_settings(VOICE_MAX_UPLOAD_BYTES=2)
    @patch('apps.voice.views.enabled', return_value=True)
    @patch('apps.voice.views.decode_audio')
    def test_oversize_rejected_before_decode(self, decode, _enabled):
        payload = {'conversation_id': str(self.conv.id), 'request_id': str(uuid.uuid4()), 'audio': SimpleUploadedFile('clip', b'abc')}
        self.assertEqual(self.client.post('/api/v1/voice/transcribe/', payload, format='multipart', **self.header).status_code, 413)
        decode.assert_not_called()


@override_settings(VOICE_STT_DAILY_SECONDS=10, VOICE_STT_HOURLY_SECONDS=10)
class VoiceQuotaConcurrencyTests(TransactionTestCase):
    def test_only_one_worker_can_reserve_remaining_quota(self):
        if connection.vendor != 'postgresql':
            self.skipTest('Requires PostgreSQL row locking')
        from .models import VoiceQuota, VoiceReservation
        VoiceQuota.objects.get_or_create(name='global')
        barrier = threading.Barrier(2)
        outcomes = []
        def worker():
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                reserve(uuid.uuid4(), 'stt', 10, uuid.uuid4())
                outcomes.append('reserved')
            except QuotaExceeded:
                outcomes.append('rejected')
            finally:
                close_old_connections()
        threads = [threading.Thread(target=worker) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=15)
        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertCountEqual(outcomes, ['reserved', 'rejected'])
        self.assertEqual(VoiceReservation.objects.count(), 1)
