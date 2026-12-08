"""Live dictation backend behaviour: language handling, silence guard, segment metadata, quota.

Providers are mocked; no network request is made.
"""
import math
import struct
import uuid
from unittest.mock import patch, MagicMock
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from rest_framework.test import APIClient
from apps.visitors.models import Visitor
from apps.sessions_app.models import VisitorSession
from apps.conversations.models import Conversation
from .models import VoiceReservation
from .providers import has_speech, reported_language, transcribe, NoSpeech
from .quota import stt_status


def pcm(seconds, amplitude=0, frequency=220):
    count = int(16000 * seconds)
    return b''.join(struct.pack('<h', int(amplitude * math.sin(2 * math.pi * frequency * i / 16000))) for i in range(count))


class SpeechGuardTests(SimpleTestCase):
    def test_silence_and_low_noise_are_not_speech(self):
        self.assertFalse(has_speech(pcm(2)))
        self.assertFalse(has_speech(pcm(2, amplitude=120)))          # faint hiss / hum

    def test_voice_level_signal_is_speech(self):
        self.assertTrue(has_speech(pcm(1, amplitude=6000)))

    def test_a_click_shorter_than_onset_is_not_speech(self):
        self.assertFalse(has_speech(pcm(0.06, amplitude=8000) + pcm(2)))


@override_settings(GROQ_API_KEY='test-key', GROQ_STT_MODEL='whisper-large-v3-turbo')
class ProviderLanguageTests(SimpleTestCase):
    def call(self, language, payload):
        response = MagicMock()
        response.json.return_value = payload
        with patch('apps.voice.providers.requests.post', return_value=response) as post:
            result = transcribe(b'wav', language)
        return result, post.call_args.kwargs['data']

    def test_v04_auto_mode_sends_no_language_hint(self):
        (text, detected), data = self.call('auto', {'text': ' வணக்கம் ', 'language': 'Tamil'})
        self.assertNotIn('language', data)
        self.assertEqual((text, detected), ('வணக்கம்', 'ta'))

    def test_manual_language_is_only_a_hint(self):
        _, data = self.call('te', {'text': 'నమస్కారం', 'language': 'telugu'})
        self.assertEqual(data['language'], 'te')

    def test_v05_detected_language_is_never_fabricated(self):
        (_, detected), _ = self.call('auto', {'text': 'hello'})
        self.assertIsNone(detected)
        (_, detected), _ = self.call('ta', {'text': 'hello', 'language': ''})
        self.assertIsNone(detected)

    def test_provider_language_names_are_normalised(self):
        for raw, code in (('English', 'en'), ('hindi', 'hi'), ('Kannada', 'kn'), ('MALAYALAM', 'ml'), ('ta', 'ta')):
            self.assertEqual(reported_language(raw), code)


# Independent of the environment's quota settings (the UAT stack runs with strict limits).
@override_settings(VOICE_ENABLED=True, GROQ_API_KEY='test-key', VOICE_STT_MINUTE_REQUESTS=100, VOICE_DECODE_PER_SESSION_MINUTE=100,
                   VOICE_SESSION_STT_SECONDS=1000, VOICE_STT_DAILY_REQUESTS=1000, VOICE_STT_HOURLY_SECONDS=10000, VOICE_STT_DAILY_SECONDS=10000)
@patch('apps.voice.views.enabled', return_value=True)
class LiveDictationViewTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        visitor = Visitor.objects.create(full_name='Test', company_name='Test')
        self.session = VisitorSession.objects.create(visitor=visitor, session_token=uuid.uuid4())
        self.conv = Conversation.objects.create(visitor=visitor, session=self.session)
        self.header = {'HTTP_X_SESSION_TOKEN': str(self.session.session_token)}

    def post(self, **extra):
        data = {'audio': SimpleUploadedFile('a.wav', b'audio'), 'conversation_id': str(self.conv.id),
                'request_id': str(uuid.uuid4()), 'language': 'auto', **extra}
        return self.client.post('/api/v1/voice/transcribe/', data, format='multipart', **self.header)

    @patch('apps.voice.views.transcribe')
    @patch('apps.voice.views.decode_audio', side_effect=NoSpeech('No speech detected.'))
    def test_v09_silence_reserves_no_quota_and_never_reaches_provider(self, _decode, provider, _enabled):
        response = self.post()
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()['error'], 'No speech detected.')
        provider.assert_not_called()
        self.assertEqual(VoiceReservation.objects.count(), 0)

    @patch('apps.voice.views.transcribe', return_value=('இந்த machine-ல downtime report வேணும்', 'ta'))
    @patch('apps.voice.views.decode_audio', return_value=(b'wav', 3.2))
    def test_v06_mixed_language_text_is_returned_verbatim_with_metadata(self, _decode, provider, _enabled):
        recording = str(uuid.uuid4())
        body = self.post(recording_id=recording, segment_index='2').json()
        self.assertEqual(body['transcript'], 'இந்த machine-ல downtime report வேணும்')
        self.assertEqual((body['language'], body['requested_language']), ('ta', 'auto'))
        self.assertEqual((body['recording_id'], body['segment_index']), (recording, 2))
        self.assertEqual(provider.call_args.args[1], 'auto')               # no hint forwarded
        self.assertEqual(body['stt_quota']['min_seconds_per_request'], 10)

    @patch('apps.voice.views.transcribe', return_value=('ok', 'te'))
    @patch('apps.voice.views.decode_audio', return_value=(b'wav', 1))
    def test_indian_languages_accepted_and_bad_metadata_rejected(self, _decode, _provider, _enabled):
        for code in ('te', 'kn', 'ml', 'ta', 'hi', 'en'):
            self.assertEqual(self.post(language=code).status_code, 200, code)
        self.assertEqual(self.post(language='fr').status_code, 400)
        self.assertEqual(self.post(segment_index='64').status_code, 400)
        self.assertEqual(self.post(recording_id='not-a-uuid').status_code, 400)

    @override_settings(VOICE_SESSION_STT_SECONDS=60, VOICE_STT_MINUTE_REQUESTS=100, VOICE_DECODE_PER_SESSION_MINUTE=100)
    @patch('apps.voice.views.transcribe', return_value=('segment', 'en'))
    @patch('apps.voice.views.decode_audio', return_value=(b'wav', 1.5))
    def test_v16_short_segments_cannot_bypass_session_seconds(self, _decode, provider, _enabled):
        codes = [self.post(recording_id=str(uuid.uuid4()), segment_index=str(i)).status_code for i in range(8)]
        self.assertEqual(codes, [200] * 6 + [429] * 2)                       # each segment reserves 10 s
        self.assertEqual(provider.call_count, 6)
        refused = self.post().json()
        self.assertTrue(refused['quota_exhausted'])
        self.assertEqual(refused['stt_quota']['seconds_remaining'], 0)
        self.assertEqual(stt_status(self.session.id)['seconds_remaining'], 0)

    @patch('apps.voice.views.transcribe', return_value=('segment', 'en'))
    @patch('apps.voice.views.decode_audio', return_value=(b'wav', 1))
    def test_reused_request_id_is_rejected(self, _decode, provider, _enabled):
        rid = str(uuid.uuid4())
        self.assertEqual(self.post(request_id=rid).status_code, 200)
        self.assertEqual(self.post(request_id=rid).status_code, 409)
        self.assertEqual(provider.call_count, 1)

    def test_config_exposes_dictation_settings_and_quota(self, _enabled):
        body = self.client.get('/api/v1/voice/config/', **self.header).json()
        self.assertEqual(body['languages'], ['auto', 'en', 'ta', 'hi', 'te', 'kn', 'ml', 'mr', 'bn', 'gu', 'pa', 'ur'])
        self.assertTrue(body['live_transcription'])
        self.assertEqual(set(body['vad']), {'initial_silence_ms', 'end_silence_ms', 'pause_ms', 'min_rms', 'onset_ms'})
        self.assertGreaterEqual(body['stt_quota']['seconds_remaining'], 0)
