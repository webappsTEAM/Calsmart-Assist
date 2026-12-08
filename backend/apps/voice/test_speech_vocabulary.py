"""Speech vocabulary, Groq prompting and administrator management (V01-V20, server side).

The provider is mocked. These tests show what the software sends and enforces; they say
nothing about recognition accuracy for any accent.
"""
import hashlib
import uuid
from datetime import timedelta
from unittest.mock import patch, MagicMock

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.conversations.models import Conversation, ConversationMessage
from apps.products.models import Product, ProductCapability
from apps.sessions_app.models import VisitorSession
from apps.staff.models import StaffAssignment, StaffSession
from apps.visitors.models import Visitor
from .models import SpeechVocabularyTerm, VoiceReservation
from .providers import transcribe
from .vocabulary import (PROMPT_TOKEN_BUDGET, build_prompt, build_vocabulary, estimate_tokens, is_prompt_echo)


def product(name, slug, **kwargs):
    kwargs.setdefault('description', name)
    return Product.objects.create(name=name, slug=slug, **kwargs)


class VocabularyCase(TestCase):
    def setUp(self):
        self.times = product('CALTIMS', 'caltims-v', category='Workforce Management',
                             description='Employee timesheet and attendance management.')
        ProductCapability.objects.create(product=self.times, name='Timesheet Approval', description='Approve timesheets.')
        self.misc = product('CALMISC', 'calmisc-v', category='Structural Steel Estimation',
                            description='Structural steel estimation and fabrication.')
        ProductCapability.objects.create(product=self.misc, name='Miscellaneous Steel Takeoff', description='Takeoff.')
        self.hidden = product('CALSECRET', 'calsecret-v', status='draft')
        visitor = Visitor.objects.create(full_name='Asha', company_name='Test')
        self.session = VisitorSession.objects.create(visitor=visitor, session_token=uuid.uuid4())
        self.conv = Conversation.objects.create(visitor=visitor, session=self.session)
        self.client = APIClient()
        self.header = {'HTTP_X_SESSION_TOKEN': str(self.session.session_token)}


class VocabularyTests(VocabularyCase):
    def test_v01_company_and_published_names_reach_both_recognizers(self):
        prompt = build_prompt(build_vocabulary())
        body = self.client.get('/api/v1/voice/vocabulary/', **self.header).json()
        phrases = [p['phrase'] for p in body['phrases']]
        for name in ('CALDIM', 'CALTIMS', 'CALMISC'):
            self.assertIn(name, prompt)
            self.assertIn(name, phrases)

    def test_v02_catalog_changes_update_vocabulary_and_unpublished_names_never_appear(self):
        SpeechVocabularyTerm.objects.create(canonical='CALSECRET', kind='product', alternatives=['call secret'])
        self.assertNotIn('CALSECRET', str(build_vocabulary()))
        product('CALNEWTOOL (Beta Suite)', 'calnewtool-v')
        self.assertIn('CALNEWTOOL', build_vocabulary()['names'])
        self.times.name = 'CALCLOCK'
        self.times.save()
        names = build_vocabulary()['names']
        self.assertIn('CALCLOCK', names)
        self.assertNotIn('CALTIMS', names)

    def test_v10_scoped_product_terms_come_first(self):
        for scoped, expected, other in ((self.times, 'Timesheet Approval', 'Miscellaneous Steel Takeoff'),
                                        (self.misc, 'Miscellaneous Steel Takeoff', 'Timesheet Approval')):
            self.conv.product = scoped
            self.conv.save()
            vocabulary = build_vocabulary(self.conv)
            self.assertEqual(vocabulary['names'][:2], ['CALDIM', scoped.name])
            self.assertIn(expected, vocabulary['terms'])
            self.assertNotIn(other, vocabulary['terms'])
        self.assertLess(vocabulary['terms'].index('structural steel'), vocabulary['terms'].index('payroll'))

    def test_v12_prompt_stays_within_budget_and_omits_contacts_and_numbers(self):
        for i in range(60):
            product(f'CALEXTRAPRODUCT{i}', f'extra-{i}')
        prompt = build_prompt(build_vocabulary(), 'auto', 'call me on 9876543210 or asha@example.com about payroll')
        self.assertLessEqual(estimate_tokens(prompt), PROMPT_TOKEN_BUDGET)
        self.assertIn('payroll', prompt)
        for private in ('9876543210', 'asha@example.com', 'Asha'):
            self.assertNotIn(private, prompt)

    def test_other_languages_get_names_without_an_english_word_list(self):
        SpeechVocabularyTerm.objects.create(canonical='வருகைப் பதிவு', language='ta')
        prompt = build_prompt(build_vocabulary(language='ta'), 'ta')
        self.assertIn('CALDIM', prompt)
        self.assertIn('வருகைப் பதிவு', prompt)
        self.assertNotIn('payroll', prompt)

    def test_disabled_entries_are_not_used(self):
        SpeechVocabularyTerm.objects.filter(canonical='CALDIM').update(enabled=False)
        company = build_vocabulary()['corrections'][0]
        self.assertEqual((company['canonical'], company['alternatives']), ('CALDIM', []))

    def test_a_long_repetition_of_the_prompt_is_not_treated_as_speech(self):
        prompt = build_prompt(build_vocabulary())
        self.assertTrue(is_prompt_echo(prompt.split('. ')[0][:120].rsplit(', ', 1)[0], prompt))
        self.assertFalse(is_prompt_echo('CALDIM, CALTIMS', prompt))
        self.assertFalse(is_prompt_echo('I do not need payroll but I do need the timesheet for CALTIMS', prompt))

    def test_v20_vocabulary_requires_the_owner_session(self):
        self.assertEqual(self.client.get('/api/v1/voice/vocabulary/').status_code, 401)
        other = VisitorSession.objects.create(visitor=Visitor.objects.create(full_name='B', company_name='B'),
                                              session_token=uuid.uuid4())
        response = self.client.get(f'/api/v1/voice/vocabulary/?conversation_id={self.conv.id}',
                                   HTTP_X_SESSION_TOKEN=str(other.session_token))
        self.assertEqual(response.status_code, 403)


@override_settings(GROQ_API_KEY='test-key', GROQ_STT_MODEL='whisper-large-v3-turbo')
class ProviderRequestTests(TestCase):
    def sent(self, language, prompt):
        response = MagicMock()
        response.json.return_value = {'text': 'ok'}
        with patch('apps.voice.providers.requests.post', return_value=response) as post:
            transcribe(b'wav', language, prompt)
        return post.call_args.kwargs['data']

    def test_v04_v05_iso_code_only_when_selected_and_prompt_with_temperature_zero(self):
        data = self.sent('en', 'CALDIM, payroll')
        self.assertEqual((data['model'], data['language'], data['temperature']), ('whisper-large-v3-turbo', 'en', '0'))
        self.assertEqual(data['prompt'], 'CALDIM, payroll')
        self.assertNotIn('language', self.sent('auto', ''))
        self.assertNotIn('prompt', self.sent('auto', ''))


@override_settings(VOICE_ENABLED=True, GROQ_API_KEY='test-key', VOICE_STT_MINUTE_REQUESTS=100,
                   VOICE_DECODE_PER_SESSION_MINUTE=100, VOICE_SESSION_STT_SECONDS=1000, VOICE_STT_DAILY_REQUESTS=1000,
                   VOICE_STT_HOURLY_SECONDS=10000, VOICE_STT_DAILY_SECONDS=10000)
@patch('apps.voice.views.enabled', return_value=True)
@patch('apps.voice.views.decode_audio', return_value=(b'wav', 2))
class TranscribeRequestTests(VocabularyCase):
    def post(self, **extra):
        data = {'audio': SimpleUploadedFile('a.wav', b'audio'), 'conversation_id': str(self.conv.id),
                'request_id': str(uuid.uuid4()), 'language': 'auto', **extra}
        return self.client.post('/api/v1/voice/transcribe/', data, format='multipart', **self.header)

    @patch('apps.voice.views.transcribe', return_value=('I do not need 25 mm plates', 'en'))
    def test_v15_v16_v17_one_provider_request_no_chat_turn_and_quota_still_counted(self, provider, *_):
        with patch('apps.ai.service.AIOrchestrator.generate_staged_turn') as consultation:
            body = self.post(previous_text='we make steel').json()
        consultation.assert_not_called()
        self.assertEqual(body['transcript'], 'I do not need 25 mm plates')   # returned exactly as heard
        self.assertEqual(provider.call_count, 1)
        self.assertIn('CALDIM', provider.call_args.args[2])
        self.assertIn('we make steel', provider.call_args.args[2])
        self.assertEqual(VoiceReservation.objects.count(), 1)
        self.assertEqual(ConversationMessage.objects.count(), 0)

    @override_settings(VOICE_SESSION_STT_SECONDS=1)
    @patch('apps.voice.views.transcribe')
    def test_v16_exhausted_quota_never_reaches_the_provider(self, provider, *_):
        self.assertEqual(self.post().status_code, 429)
        provider.assert_not_called()

    @patch('apps.voice.views.build_vocabulary', side_effect=RuntimeError('catalog down'))
    @patch('apps.voice.views.transcribe', return_value=('hello', 'en'))
    def test_vocabulary_failure_does_not_stop_transcription(self, provider, *_):
        with self.assertLogs('apps.voice.views', level='ERROR'):
            self.assertEqual(self.post().json()['transcript'], 'hello')
        self.assertEqual(provider.call_args.args[2], '')


class AdminVocabularyTests(TestCase):
    URL = '/api/v1/dashboard/speech-vocabulary/'

    def staff(self, role):
        user = User.objects.create_user(username=f'speech_{role}', password=uuid.uuid4().hex)
        assignment = StaffAssignment.objects.create(user=user, role=role, is_active=True)
        token = f'speech-{role}-token'
        StaffSession.objects.create(staff_assignment=assignment, is_active=True,
                                    token_hash=hashlib.sha256(token.encode()).hexdigest(),
                                    expires_at=timezone.now() + timedelta(hours=1))
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        return client

    def test_only_administrators_change_the_persisted_configuration(self):
        entry = {'canonical': 'CALDIM Labs', 'kind': 'term', 'aliases': ['kaldim labs'], 'language': 'any'}
        self.assertIn(APIClient().get(self.URL).status_code, (401, 403))
        manager = self.staff('manager')
        self.assertEqual(manager.get(self.URL).status_code, 200)
        self.assertEqual(manager.post(self.URL, entry, format='json').status_code, 403)
        admin = self.staff('admin')
        created = admin.post(self.URL, entry, format='json')
        self.assertEqual(created.status_code, 201)
        self.assertIn('kaldim labs', str(build_vocabulary()['corrections']))
        self.assertEqual(admin.post(self.URL, entry, format='json').status_code, 400)      # duplicate
        self.assertEqual(admin.patch(f"{self.URL}{created.json()['id']}/", {'enabled': False}, format='json').status_code, 200)
        self.assertNotIn('kaldim labs', str(build_vocabulary()['corrections']))

    def test_contact_details_and_unknown_languages_are_rejected(self):
        admin = self.staff('admin')
        for bad in ({'canonical': 'asha@example.com'}, {'canonical': 'Term', 'aliases': ['9876543210']},
                    {'canonical': 'Term', 'language': 'en-IN'}):
            self.assertEqual(admin.post(self.URL, bad, format='json').status_code, 400, bad)
