"""Voice stays off by default; a configured Groq key alone never enables it."""
import os
import uuid
from unittest.mock import patch

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.conversations.models import Conversation, ConversationMessage
from apps.sessions_app.models import VisitorSession
from apps.visitors.models import Visitor


class VoiceDefaultTests(TestCase):
    def setUp(self):
        visitor = Visitor.objects.create(full_name='Voice visitor', company_name='Example')
        self.session = VisitorSession.objects.create(visitor=visitor)
        self.conv = Conversation.objects.create(visitor=visitor, session=self.session)
        self.msg = ConversationMessage.objects.create(conversation=self.conv, role='assistant', content='Hello')
        self.client = APIClient()
        self.client.credentials(HTTP_X_SESSION_TOKEN=str(self.session.session_token))

    def calls(self):
        audio = SimpleUploadedFile('a.webm', b'\x1aE\xdf\xa3' + b'0' * 64, content_type='audio/webm')
        return [
            self.client.post('/api/v1/voice/transcribe/', {'conversation_id': str(self.conv.id),
                             'request_id': str(uuid.uuid4()), 'audio': audio}, format='multipart'),
            self.client.post('/api/v1/voice/synthesize/', {'conversation_id': str(self.conv.id),
                             'request_id': str(uuid.uuid4()), 'message_id': str(self.msg.id)}, format='json'),
        ]

    def test_v01_default_setting_is_disabled_without_env(self):
        self.assertNotEqual(os.getenv('VOICE_ENABLED', 'false').lower(), 'true')
        self.assertFalse(settings.VOICE_ENABLED)

    @patch('apps.voice.views.synthesize')
    @patch('apps.voice.views.transcribe')
    @patch('apps.voice.views.decode_audio')
    def test_v02_disabled_voice_refuses_before_decode_quota_or_provider(self, decode, stt, tts):
        response = self.client.get('/api/v1/voice/config/')
        self.assertEqual((response.status_code, response.data['enabled']), (200, False))
        for result in self.calls():
            self.assertEqual(result.status_code, 503)
        decode.assert_not_called(); stt.assert_not_called(); tts.assert_not_called()

    @override_settings(VOICE_ENABLED=True, GROQ_API_KEY='synthetic-not-a-key')
    @patch('apps.voice.views.synthesize')
    @patch('apps.voice.views.transcribe')
    def test_v03_enabled_flag_on_non_postgresql_still_fails_closed(self, stt, tts):
        from django.db import connection
        if connection.vendor == 'postgresql':
            self.skipTest('PostgreSQL run: shared quota locking is available')
        self.assertFalse(self.client.get('/api/v1/voice/config/').data['enabled'])
        for result in self.calls():
            self.assertEqual(result.status_code, 503)
        stt.assert_not_called(); tts.assert_not_called()

    def test_v04_config_requires_an_active_session(self):
        self.assertEqual(APIClient().get('/api/v1/voice/config/').status_code, 401)
        self.session.is_active = False
        self.session.save(update_fields=['is_active'])
        self.assertEqual(self.client.get('/api/v1/voice/config/').status_code, 401)


class VoiceProviderReadinessTests(TestCase):
    """V05: the config endpoint reports server STT/TTS readiness without any network call."""
    setUp = VoiceDefaultTests.setUp

    def config(self):
        return self.client.get('/api/v1/voice/config/').json()

    def test_v05_readiness_flags_follow_configuration(self):
        import tempfile
        from apps.voice.providers import speech_configured
        with patch('apps.voice.views.enabled', return_value=True), \
                override_settings(GROQ_API_KEY='test-key', VOICE_TTS_VOICE_MAP='{}'), \
                patch.dict(os.environ, {'GOOGLE_APPLICATION_CREDENTIALS': ''}), \
                patch('socket.socket.connect', side_effect=AssertionError('network used')):
            body = self.config()
            self.assertTrue(body['server_transcription_available'])
            self.assertFalse(body['server_speech_available'])           # no voice map
        with tempfile.NamedTemporaryFile(suffix='.json', delete=False) as handle:
            creds = handle.name
        try:
            good = '{"en-IN": "en-IN-Standard-A"}'
            with override_settings(VOICE_TTS_VOICE_MAP=good), patch.dict(os.environ, {'GOOGLE_APPLICATION_CREDENTIALS': creds}):
                self.assertTrue(speech_configured())
            with override_settings(VOICE_TTS_VOICE_MAP='{"en-IN": "en-IN-Wavenet-A"}'), \
                    patch.dict(os.environ, {'GOOGLE_APPLICATION_CREDENTIALS': creds}):
                self.assertFalse(speech_configured())                    # not a Standard voice
            with override_settings(VOICE_TTS_VOICE_MAP=good), \
                    patch.dict(os.environ, {'GOOGLE_APPLICATION_CREDENTIALS': creds + '.missing'}):
                self.assertFalse(speech_configured())                    # credentials file absent
            with override_settings(VOICE_TTS_VOICE_MAP='not json'):
                self.assertFalse(speech_configured())
        finally:
            os.unlink(creds)

    def test_v05_disabled_voice_reports_no_server_providers(self):
        body = self.config()
        self.assertFalse(body['enabled'])
        self.assertFalse(body['server_transcription_available'])
        self.assertFalse(body['server_speech_available'])
