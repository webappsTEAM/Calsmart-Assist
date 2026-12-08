"""Task 3: automated tests must never reach live providers, even with real keys in .env."""
import socket
from unittest.mock import patch

from django.conf import settings
from django.core import mail
from django.test import SimpleTestCase, override_settings

from config.test_runner import ExternalNetworkBlocked


class ProviderGuardTests(SimpleTestCase):
    def test_external_socket_connection_is_refused_before_any_traffic(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            with self.assertRaises(ExternalNetworkBlocked):
                sock.connect(('203.0.113.10', 443))  # TEST-NET-3, never routed
            with self.assertRaises(ExternalNetworkBlocked):
                sock.connect_ex(('203.0.113.10', 443))
        finally:
            sock.close()

    def test_external_name_resolution_is_refused(self):
        for host in ('api.groq.com', 'generativelanguage.googleapis.com', 'texttospeech.googleapis.com',
                     'oauth2.googleapis.com', 'smtp.zoho.in'):
            with self.assertRaises(ExternalNetworkBlocked, msg=host):
                socket.getaddrinfo(host, 443)

    def test_loopback_remains_available(self):
        self.assertTrue(socket.getaddrinfo('127.0.0.1', 5432))
        self.assertTrue(socket.getaddrinfo('localhost', 5432))

    def test_live_keys_are_absent_and_gemini_client_is_not_built(self):
        self.assertEqual(settings.GEMINI_API_KEY, '')
        self.assertEqual(settings.GROQ_API_KEY, '')
        from apps.ai.service import AIOrchestrator, ai_orchestrator
        self.assertIsNone(ai_orchestrator.client)
        self.assertIsNone(AIOrchestrator().client)

    def test_gemini_client_with_a_key_still_cannot_reach_the_network(self):
        from google import genai
        with override_settings(GEMINI_API_KEY='synthetic-not-a-real-key'):
            from apps.ai.service import AIOrchestrator
            orchestrator = AIOrchestrator()
        self.assertIsNotNone(orchestrator.client)
        with self.assertRaises(Exception) as caught:
            orchestrator.client.models.generate_content(model='gemini-3.5-flash-lite', contents='ping')
        self.assertTrue(self._blocked(caught.exception), repr(caught.exception))

    def test_unmocked_groq_transcription_cannot_reach_the_network(self):
        from apps.voice import providers
        with override_settings(GROQ_API_KEY='synthetic-not-a-real-key'):
            with self.assertRaises(Exception) as caught:
                providers.transcribe(b'RIFF', 'en')
        self.assertTrue(self._blocked(caught.exception), repr(caught.exception))

    def test_unmocked_google_tts_cannot_reach_the_network(self):
        from apps.voice import providers
        with override_settings(VOICE_TTS_VOICE_MAP='{"en-IN": "en-IN-Standard-A"}'), \
             patch('google.auth.default', return_value=(type('C', (), {
                 'token': 'synthetic', 'refresh': lambda self, request: None})(), None)):
            with self.assertRaises(Exception) as caught:
                providers.synthesize('hello', 'en-IN')
        self.assertTrue(self._blocked(caught.exception), repr(caught.exception))

    def test_email_is_captured_never_delivered(self):
        self.assertEqual(settings.EMAIL_BACKEND, 'django.core.mail.backends.locmem.EmailBackend')
        mail.send_mail('Synthetic', 'Body', 'noreply@example.test', ['visitor@example.test'])
        self.assertEqual(len(mail.outbox), 1)

    def test_smtp_connection_attempt_is_blocked(self):
        import smtplib
        with self.assertRaises(ExternalNetworkBlocked):
            smtplib.SMTP('smtp.example.test', 587, timeout=1)

    @staticmethod
    def _blocked(exc):
        seen = set()
        while exc is not None and id(exc) not in seen:
            seen.add(id(exc))
            if isinstance(exc, ExternalNetworkBlocked) or 'blocked during tests' in str(exc):
                return True
            exc = exc.__cause__ or exc.__context__
        return False
