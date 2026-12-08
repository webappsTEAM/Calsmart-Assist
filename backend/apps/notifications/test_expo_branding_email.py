"""E01-E10: expo event branding, consultation summary email and PDF report.

Email uses Django's in-memory backend; the Gemini client is disabled so the
report takes its deterministic, grounded path. No real email is sent.
"""
import importlib
import shutil
import tempfile

from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.ai.service import ai_orchestrator
from apps.consultations.models import ConsultationState
from apps.conversations.models import Conversation, ConversationMessage
from apps.expo.branding import event_branding
from apps.expo.models import ExpoEvent, ExpoEventDay
from apps.knowledge.models import KnowledgeDocument
from apps.notifications.email_content import REPORT_BODY_HTML_V2, REPORT_SUBJECT_V2
from apps.notifications.models import TranscriptEmailJob
from apps.notifications.report_ai_service import generate_structured_consultation_report
from apps.notifications.report_pdf_service import build_consultation_report_html
from apps.notifications.transcript_service import (DEFAULT_REPORT_BODY_HTML, DEFAULT_REPORT_BODY_TEXT,
                                                   LEGACY_REPORT_SUBJECT, ensure_default_transcript_template,
                                                   process_transcript_email_job)
from apps.products.models import Product, ProductCapability
from apps.sessions_app.models import VisitorSession
from apps.staff.models import EmailTemplate
from apps.visitors.models import Visitor, VisitorConsent, VisitorIdentity

EVENT = 'PSG Technology & Innovation Expo 2026'


class ExpoBrandedEmailTests(TestCase):
    def setUp(self):
        self.media_dir = tempfile.mkdtemp(prefix='caldim_brand_test_')
        self._ov = override_settings(MEDIA_ROOT=self.media_dir, BACKGROUND_WORKER_MODE='external',
                                     EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
        self._ov.enable()
        self._client = ai_orchestrator.client
        ai_orchestrator.client = None
        self.event = ExpoEvent.objects.create(name=EVENT, slug='psg-tech-2026', booth_number='B45', is_active=True)
        self.day = ExpoEventDay.objects.create(event=self.event, day_number=1, is_current=True, is_active=True)
        self.product = Product.objects.create(name='CALBUY', slug='calbuy', category='Procurement',
                                              description='Procurement suite.')
        doc = KnowledgeDocument.objects.create(product=self.product, title='CALBUY Spec', status='published',
                                               raw_text='CALBUY routes purchase requisitions through approval chains.')
        ProductCapability.objects.create(product=self.product, name='Approvals', source_reference=doc.title,
                                         description='CALBUY routes purchase requisitions through approval chains.')

    def tearDown(self):
        ai_orchestrator.client = self._client
        self._ov.disable()
        shutil.rmtree(self.media_dir, ignore_errors=True)

    def visitor_session(self, name='Priya Raman', email='priya@acme.test', mode='registered'):
        visitor = Visitor.objects.create(full_name=name, company_name='Acme Gears', visitor_mode=mode,
                                         email_verification_status='VERIFIED')
        VisitorIdentity.objects.create(visitor=visitor, identity_type='email', identity_value=email,
                                       is_verified=True, verified_at=timezone.now())
        VisitorConsent.objects.create(visitor=visitor, consent_type='email_summary', purpose='Report',
                                      is_granted=True, granted_at=timezone.now())
        session = VisitorSession.objects.create(visitor=visitor, expo_event=self.event, expo_day=self.day, is_active=True)
        return visitor, session

    def conversation(self, visitor, session, product=None, question='We need faster purchase approvals across plants.'):
        conv = Conversation.objects.create(visitor=visitor, session=session, product=product, title='Chat')
        ConsultationState.objects.create(conversation=conv, current_phase='discovery')
        if question:
            ConversationMessage.objects.create(conversation=conv, role='user', content=question)
            ConversationMessage.objects.create(conversation=conv, role='assistant', content='Noted.')
        return conv

    def send(self, session):
        api = APIClient()
        res = api.post(f'/api/v1/sessions/{session.id}/end/', {'send_report_email': True}, format='json',
                       HTTP_X_SESSION_TOKEN=str(session.session_token))
        self.assertEqual(res.status_code, 200)
        job = TranscriptEmailJob.objects.get(session=session)
        mail.outbox.clear()
        self.assertTrue(process_transcript_email_job(str(job.id), worker_id='test'))
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        job.refresh_from_db()
        return message, message.alternatives[0][0], job

    # E01 ------------------------------------------------------------------
    def test_e01_event_configuration_and_closing_message(self):
        branding = event_branding()
        self.assertEqual((branding.event_name, branding.booth_number, branding.company_name, branding.website_url),
                         (EVENT, 'B45', 'CALDIM', 'https://caldimproducts.com/'))
        self.assertEqual(branding.closing_message(),
                         'Thank you for exploring CALDIM at the PSG Technology & Innovation Expo 2026. '
                         'Visit us at Booth B45 to learn more about our solutions.')
        public = APIClient().get('/api/v1/expo/access-mode/').json()
        self.assertEqual(public['booth_number'], 'B45')
        self.assertEqual(public['event_name'], EVENT)
        self.assertNotIn('email', public['closing_message'].lower())

    def test_e01b_seed_event_rename_keeps_history(self):
        migration = importlib.import_module('apps.expo.migrations.0004_event_branding')
        old = ExpoEvent.objects.create(name='PSG Alumni Expo 2026', slug='psg-alumni-expo-2026', is_active=False)
        day = ExpoEventDay.objects.create(event=old, day_number=1)
        custom = ExpoEvent.objects.create(name='Admin Named Fair', slug='admin-fair', is_active=False)
        from django.apps import apps as global_apps
        migration.reconcile_event_branding(global_apps, None)
        old.refresh_from_db()
        custom.refresh_from_db()
        self.assertEqual((old.name, old.booth_number, old.slug), (EVENT, 'B45', 'psg-alumni-expo-2026'))
        self.assertTrue(ExpoEventDay.objects.filter(id=day.id, event=old).exists())
        self.assertEqual((custom.name, custom.booth_number), ('Admin Named Fair', ''))

    # E02 / E03 --------------------------------------------------------------
    def test_e02_e03_subject_header_and_footer_are_branded(self):
        visitor, session = self.visitor_session()
        self.conversation(visitor, session)
        message, body_html, _ = self.send(session)
        self.assertEqual(message.subject, f'Your CALDIM Consultation Summary | {EVENT}')
        self.assertIn('PSG Technology &amp; Innovation Expo 2026', body_html)
        self.assertIn('Booth No. B45', body_html)
        self.assertIn('Visit us at Booth B45', body_html)
        self.assertIn('https://caldimproducts.com/', body_html)
        self.assertIn('max-width:600px', body_html)
        for line in (EVENT, 'Visit us at Booth B45', 'CALDIM', 'https://caldimproducts.com/'):
            self.assertIn(line, message.body)

    # E04 ------------------------------------------------------------------
    def test_e04_greeting_only_uses_an_authorized_name(self):
        visitor, session = self.visitor_session(name='Priya Raman')
        self.conversation(visitor, session)
        _, body_html, _ = self.send(session)
        self.assertIn('Dear <strong>Priya Raman</strong>', body_html)
        anon, anon_session = self.visitor_session(name='Expo Visitor', email='walkin@acme.test')
        self.conversation(anon, anon_session)
        message, body_html, _ = self.send(anon_session)
        self.assertNotIn('Dear <strong>Expo Visitor', body_html)
        self.assertIn('>Hello,</p>', body_html)
        self.assertTrue(message.body.startswith('Hello,'))

    # E05 ------------------------------------------------------------------
    def test_e05_products_explored_grouped_and_general_shown_separately(self):
        visitor, session = self.visitor_session()
        self.conversation(visitor, session, question='How should we reduce stockouts?')
        self.conversation(visitor, session, product=self.product, question='Can CALBUY handle multi-level approvals?')
        _, body_html, job = self.send(session)
        report = job.structured_report_json
        self.assertEqual([p['product_name'] for p in report['products_explored']], ['CALBUY'])
        self.assertEqual(report['products_explored'][0]['questions'], ['Can CALBUY handle multi-level approvals?'])
        self.assertIn('CALBUY routes purchase requisitions through approval chains.',
                      report['products_explored'][0]['documented_information'])
        self.assertTrue(report['includes_general_consultation'])
        self.assertIn('Product Explored: CALBUY', body_html)
        self.assertIn('Your general consultation is summarised above', body_html)

    # E06 ------------------------------------------------------------------
    def test_e06_pdf_report_carries_event_booth_and_products(self):
        visitor, session = self.visitor_session()
        conv = self.conversation(visitor, session, product=self.product, question='Can CALBUY handle approvals?')
        _, report, _ = generate_structured_consultation_report(conv, visitor)
        from apps.notifications.report_ai_service import get_effective_report_config
        html_out = build_consultation_report_html(report, {
            'visitor_name': 'Priya Raman', 'session_date': '2026-12-07', 'duration': '5m',
            'consultation_reference': 'CAL-TEST', 'event_name': EVENT, 'booth_number': 'B45'},
            [], get_effective_report_config(), '')
        self.assertIn('PSG Technology &amp; Innovation Expo 2026', html_out)
        self.assertIn('Booth No. B45', html_out)
        self.assertIn('Product Explored: CALBUY', html_out)
        self.assertIn('Visit us at Booth B45', html_out)

    # E07 ------------------------------------------------------------------
    def test_e07_visitor_text_is_escaped_in_email(self):
        visitor, session = self.visitor_session(name='<b>Priya</b>')
        self.conversation(visitor, session, product=self.product,
                          question='Does CALBUY <script>alert(1)</script> approvals?')
        _, body_html, _ = self.send(session)
        self.assertNotIn('<script>', body_html)
        self.assertNotIn('<b>Priya</b>', body_html)
        self.assertIn('&lt;script&gt;', body_html)

    # E08 ------------------------------------------------------------------
    def test_e08_untouched_legacy_default_upgrades_but_custom_template_is_kept(self):
        EmailTemplate.objects.create(name='consultation_transcript_report', category='consultation_report',
                                     subject=LEGACY_REPORT_SUBJECT, body_text=DEFAULT_REPORT_BODY_TEXT,
                                     body_html=DEFAULT_REPORT_BODY_HTML, version=1, is_active=True)
        tpl = ensure_default_transcript_template()
        self.assertEqual((tpl.subject, tpl.body_html), (REPORT_SUBJECT_V2, REPORT_BODY_HTML_V2))
        tpl.subject = 'Custom subject'
        tpl.version = 2
        tpl.save()
        self.assertEqual(ensure_default_transcript_template().subject, 'Custom subject')

    # E09 ------------------------------------------------------------------
    def test_e09_single_pdf_attachment_and_consent_still_enforced(self):
        visitor, session = self.visitor_session()
        self.conversation(visitor, session)
        message, _, job = self.send(session)
        self.assertEqual(len(message.attachments), 1)
        self.assertEqual(message.attachments[0][2], 'application/pdf')
        self.assertTrue(process_transcript_email_job(str(job.id)))   # duplicate dispatch is a no-op
        self.assertEqual(len(mail.outbox), 1)
        other, other_session = self.visitor_session(email='revoked@acme.test')
        self.conversation(other, other_session)
        APIClient().post(f'/api/v1/sessions/{other_session.id}/end/', {'send_report_email': True}, format='json',
                         HTTP_X_SESSION_TOKEN=str(other_session.session_token))
        other.consents.update(is_granted=False)
        mail.outbox.clear()
        revoked_job = TranscriptEmailJob.objects.get(session=other_session)
        self.assertFalse(process_transcript_email_job(str(revoked_job.id)))
        self.assertEqual(len(mail.outbox), 0)

    # E10 ------------------------------------------------------------------
    def test_e10_product_introduction_alone_is_not_a_reportable_consultation(self):
        visitor, session = self.visitor_session()
        api = APIClient()
        api.credentials(HTTP_X_SESSION_TOKEN=str(session.session_token))
        self.assertEqual(api.post('/api/v1/conversations/create/', {'product_id': str(self.product.id)},
                                  format='json').status_code, 201)
        self.assertFalse(TranscriptEmailJob.objects.exists())
        res = api.post(f'/api/v1/sessions/{session.id}/end/', {'send_report_email': True}, format='json')
        self.assertEqual(res.json()['report_status'], 'skipped_empty_conversation')
        self.assertFalse(TranscriptEmailJob.objects.exists())
        self.assertEqual(len(mail.outbox), 0)
