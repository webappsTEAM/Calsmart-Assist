from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone

from apps.ai.solution_recommendation import (
    custom_development_card,
    evaluate,
    report_section,
    speech,
)
from apps.ai.business_requirements import Understanding, Requirement
from apps.conversations.models import Conversation, ConversationMessage
from apps.knowledge.models import KnowledgeChunk, KnowledgeDocument
from apps.notifications.models import ConsultationReportConfig, TranscriptEmailJob
from apps.notifications.report_ai_service import (
    generate_structured_consultation_report,
    validate_and_ground_report,
)
from apps.notifications.report_pdf_service import (
    build_consultation_report_html,
    render_consultation_report_pdf_bytes,
)
from apps.notifications.transcript_service import process_transcript_email_job
from apps.products.models import Product, ProductCapability
from apps.sessions_app.models import VisitorSession
from apps.visitors.models import Visitor, VisitorConsent, VisitorIdentity


@override_settings(
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    GEMINI_API_KEY='',
)
class DynamicPdfAndCustomDevTests(TestCase):
    def setUp(self):
        self.cfg = ConsultationReportConfig.objects.create(
            auto_reports_enabled=True,
            report_title='Business Consultation Report',
            company_branding='CAL SmartAssist',
            company_website='https://caldimproducts.com/',
            support_contact='support@caldimengg.in',
            section_visibility={
                'summary': True,
                'problem_statements': True,
                'suggested_solutions': True,
                'available_products': True,
                'next_steps': True,
                'document_privacy': True,
            },
        )
        self.visitor = Visitor.objects.create(full_name='Sentinel Visitor', company_name='Sentinel Org')
        VisitorIdentity.objects.create(
            visitor=self.visitor, identity_type='email', identity_value='sentinel@example.com', is_verified=True,
        )
        VisitorConsent.objects.create(
            visitor=self.visitor, consent_type='email_summary', is_granted=True, policy_version='v1.0',
        )
        self.session = VisitorSession.objects.create(
            visitor=self.visitor, report_consent_granted=True, report_consent_version='v1.0',
        )
        self.conv = Conversation.objects.create(visitor=self.visitor, session=self.session)

    def test_anti_hardcoding_dynamic_product_rename_and_branding(self):
        prod = Product.objects.create(
            name='SENTINEL_WIDGET_99',
            slug='sentinel-widget-99',
            category='SENTINEL_CAT_X',
            tagline='SENTINEL_OVERVIEW_XYZ',
            description='SENTINEL_DESC_LONG_' + ('detail ' * 30),
            website_url='https://caldimproducts.com/products/sentinel-99',
            status='approved',
            is_active=True,
        )
        doc = KnowledgeDocument.objects.create(
            product=prod, title='Sentinel Spec', status='approved',
            raw_text='SENTINEL_CAP_ALPHA tracks calibration certificates.',
        )
        KnowledgeChunk.objects.create(document=doc, chunk_index=0, chunk_text=doc.raw_text)
        cap = ProductCapability.objects.create(
            product=prod, name='Calibration Tracker', description='SENTINEL_CAP_ALPHA tracks calibration certificates.',
            source_reference=str(doc.id), is_verified=True,
        )

        ConversationMessage.objects.create(
            conversation=self.conv, role='user', content='Need custom calibration tracking for laboratory gauges.'
        )
        raw = {
            'consultation_summary': {'purpose': 'Laboratory Calibration Governance', 'executive_overview': 'Track lab gauge calibration.'},
            'problem_statements': [{'problem_id': 'PROB-01', 'title': 'Missed calibration dates', 'description': 'Need custom calibration tracking for laboratory gauges.', 'source_type': 'visitor_stated'}],
            'suggested_solutions': [{'problem_id': 'PROB-01', 'recommended_solution': 'Automated Calibration Alerts', 'approach_explanation': 'Schedule reminders before expiry.'}],
            'recommended_products': [{'product_id': str(prod.id), 'relevant_features': [cap.description], 'addresses_problem_id': 'PROB-01'}],
        }
        report = validate_and_ground_report(raw, self.visitor, list(self.conv.messages.all()), [], {str(prod.id): prod}, self.cfg)

        self.cfg.company_branding = 'SENTINEL_BRAND'
        self.cfg.support_contact = 'sentinel-support@example.org'
        self.cfg.logo_url = 'https://example.org/sentinel-logo.png'
        meta = {
            'visitor_name': 'Sentinel Visitor',
            'company_name': '',
            'session_date': '2026-12-09 11:00 UTC',
            'duration': '4m',
            'consultation_reference': 'CAL-SENTINEL-01',
            'event_name': 'SENTINEL_EXPO_2099',
            'booth_number': 'Z99',
        }
        html_out = build_consultation_report_html(report, meta, [], self.cfg, '')
        self.assertIn('SENTINEL_WIDGET_99', html_out)
        self.assertIn('SENTINEL_CAT_X', html_out)
        self.assertIn('SENTINEL_OVERVIEW_XYZ', html_out)
        self.assertIn('SENTINEL_EXPO_2099', html_out)
        self.assertIn('Booth No. Z99', html_out)
        self.assertIn('SENTINEL_BRAND', html_out)
        self.assertIn('sentinel-support@example.org', html_out)
        self.assertIn('https://example.org/sentinel-logo.png', html_out)
        self.assertNotIn('>Organization<', html_out)
        self.assertNotIn('Talent Acquisition &amp; Hiring Automation', html_out)

        # Rename product & disable suggested_solutions section dynamically
        prod.name = 'SENTINEL_WIDGET_RENAMED'
        prod.save(update_fields=['name'])
        self.cfg.section_visibility = {**self.cfg.section_visibility, 'suggested_solutions': False}
        report2 = validate_and_ground_report(raw, self.visitor, list(self.conv.messages.all()), [], {str(prod.id): prod}, self.cfg)
        html_out2 = build_consultation_report_html(report2, meta, [], self.cfg, '')
        self.assertIn('SENTINEL_WIDGET_RENAMED', html_out2)
        self.assertNotIn('Suggested Solution', html_out2)

    def test_custom_software_development_when_no_product_matches(self):
        # No approved catalog products cover recruitment/hiring
        u = Understanding(
            requirements=[Requirement('recruitment', 'Candidate Screening & Hiring', True)],
            integrations=['SAP SuccessFactors'],
            solution_intent=True,
        )
        plan = evaluate(u, 'We need automated hiring and integration with SAP SuccessFactors')
        self.assertEqual(plan.products, [])
        self.assertEqual(plan.solution_approach, 'custom_software_development')
        self.assertIsNotNone(plan.custom_development_proposal)
        self.assertEqual(plan.custom_development_proposal['action_label'], 'Discuss Your Requirements')
        self.assertIn('SAP SuccessFactors', plan.custom_development_proposal['potential_integrations'])

        card = custom_development_card(plan)
        self.assertTrue(card.get('is_custom_development'))
        self.assertEqual(card['product_name'], 'Custom Software Development')
        self.assertEqual(card['action_label'], 'Discuss Your Requirements')
        spoken = speech(plan)
        self.assertIn('customized software solution', spoken.lower())

    def test_custom_dev_pdf_and_email_attachment(self):
        ConversationMessage.objects.create(
            conversation=self.conv, role='user',
            content='We run a specialized bakery franchise and need recipe costing and franchise royalty tracking.',
        )
        ConversationMessage.objects.create(
            conversation=self.conv, role='assistant',
            content='A custom franchise & recipe management system can track ingredient BOM costs and monthly royalty calculations.',
            metadata={'solution_plan': {
                'requirements': [{'id': 'appointments', 'label': 'Appointment & Franchise Tracking', 'required': True}],
                'optional': [],
                'integrations': ['Tally'],
                'facts': {},
            }},
        )
        _, report, _ = generate_structured_consultation_report(self.conv, self.visitor)
        self.assertIsNotNone(report.get('custom_development_proposal'))
        meta = {
            'visitor_name': self.visitor.full_name,
            'company_name': self.visitor.company_name,
            'session_date': '2026-12-09 11:30 UTC',
            'duration': '6m',
            'consultation_reference': 'CAL-CUSTOM-01',
            'event_name': 'PSG Technology & Innovation Expo 2026',
            'booth_number': 'B45',
        }
        html_out = build_consultation_report_html(report, meta, [], self.cfg, '')
        self.assertIn('Custom Software Development', html_out)
        self.assertIn('Tally', html_out)
        pdf_bytes = render_consultation_report_pdf_bytes(report, meta, [], self.cfg, '')
        self.assertTrue(pdf_bytes.startswith(b'%PDF'))

        job = TranscriptEmailJob.objects.create(
            session=self.session,
            visitor=self.visitor,
            conversation=self.conv,
            job_type='consultation_report',
            consultation_reference='CAL-CUSTOM-01',
            recipient_email='sentinel@example.com',
            idempotency_key=f'consultation_report:{self.session.id}',
            consent_verified_at=timezone.now(),
            consent_policy_version='v1.0',
            next_attempt_at=timezone.now(),
            status='queued',
        )
        with patch('apps.notifications.transcript_service.EmailMultiAlternatives.send', return_value=1):
            ok = process_transcript_email_job(str(job.id))
        self.assertTrue(ok)
        job.refresh_from_db()
        self.assertIn(job.status, ('sent', 'accepted_by_provider'))
        self.assertTrue(bool(job.pdf_file))
