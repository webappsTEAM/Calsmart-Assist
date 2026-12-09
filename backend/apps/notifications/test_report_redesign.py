from unittest.mock import patch

from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.conversations.models import Conversation, ConversationMessage
from apps.knowledge.models import KnowledgeChunk, KnowledgeDocument
from apps.notifications.models import ConsultationReportConfig, TranscriptEmailJob
from apps.notifications.report_ai_service import (
    _is_meaningful_fragment,
    generate_structured_consultation_report,
    validate_and_ground_report,
)
from apps.notifications.report_pdf_service import (
    _render_a4_pdf_via_reportlab,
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
class ConsultationReportRedesignTests(TestCase):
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
        self.prod_a = Product.objects.create(
            name='CALTIMS',
            slug='caltims',
            category='Workforce & Timesheets',
            tagline='Enterprise employee attendance, timesheet, and payroll tracking platform.',
            description='Tracks employee work hours, leave, and project timesheets.',
            website_url='https://caldimproducts.com/products/caltims',
            status='approved',
            display_order=1,
        )
        doc_a = KnowledgeDocument.objects.create(
            title='CALTIMS Overview',
            product=self.prod_a,
            status='approved',
            source_type='markdown',
            raw_text='Employees log daily task hours with manager approval.',
        )
        KnowledgeChunk.objects.create(
            document=doc_a,
            chunk_index=0,
            chunk_text='Employees log daily task hours with manager approval.',
        )
        cap_a = ProductCapability.objects.create(
            product=self.prod_a,
            name='Timesheet & Attendance Tracking',
            description='Employees log daily task hours with manager approval.',
            source_reference=str(doc_a.id),
            is_verified=True,
        )
        self.cap_a = cap_a

        self.prod_b = Product.objects.create(
            name='CALBUY',
            slug='calbuy',
            category='Procurement',
            tagline='End-to-end purchase requisition, RFQ, and vendor management.',
            description='Manages supplier quotations and PO approvals.',
            website_url='https://caldimproducts.com/products/calbuy',
            status='approved',
            display_order=2,
        )

    def _new_conv(self, name='Vignesh R.', company='Apex Manufacturing'):
        visitor = Visitor.objects.create(full_name=name, company_name=company)
        VisitorIdentity.objects.create(
            visitor=visitor, identity_type='email', identity_value='vignesh@example.com', is_verified=True,
        )
        VisitorConsent.objects.create(
            visitor=visitor, consent_type='email_summary', is_granted=True, policy_version='v1.0',
        )
        sess = VisitorSession.objects.create(
            visitor=visitor, report_consent_granted=True, report_consent_version='v1.0',
        )
        conv = Conversation.objects.create(visitor=visitor, session=sess)
        return visitor, sess, conv

    def test_fragment_and_duplicate_removal(self):
        self.assertFalse(_is_meaningful_fragment('s'))
        self.assertFalse(_is_meaningful_fragment('ok'))
        self.assertFalse(_is_meaningful_fragment('hi!'))
        self.assertTrue(_is_meaningful_fragment('Need warehouse barcode tracking'))

        visitor, _, conv = self._new_conv()
        ConversationMessage.objects.create(conversation=conv, role='user', content='s')
        ConversationMessage.objects.create(
            conversation=conv, role='user', content='We need to automate hiring and candidate screening.'
        )
        ConversationMessage.objects.create(
            conversation=conv, role='user', content='We need to automate hiring and candidate screening.'
        )
        ConversationMessage.objects.create(
            conversation=conv, role='assistant',
            content='An automated applicant tracking workflow can shortlist candidates and schedule interviews.',
        )
        _, report, _ = generate_structured_consultation_report(conv, visitor)
        reqs = report.get('business_requirements') or []
        self.assertNotIn('s', [r.lower() for r in reqs])
        self.assertEqual(len(reqs), 1)
        self.assertEqual(report['consultation_summary']['key_discussion_points'], [])

    def test_grounded_product_overview_and_subject_title(self):
        visitor, _, conv = self._new_conv()
        ConversationMessage.objects.create(
            conversation=conv, role='user', content='We need employee timesheet tracking and procurement approvals.'
        )
        raw = {
            'consultation_summary': {
                'purpose': 'Employee & Timesheet Management',
                'executive_overview': 'Streamlining workforce timesheet approvals and procurement.',
            },
            'problem_statements': [
                {'problem_id': 'PROB-01', 'title': 'Manual timesheet reconciliation', 'description': 'Need employee timesheet tracking.', 'source_type': 'visitor_stated'}
            ],
            'suggested_solutions': [
                {'problem_id': 'PROB-01', 'recommended_solution': 'Digital Timesheet Workflow', 'approach_explanation': 'Capture daily task hours with approval routing.', 'expected_benefits': ['Faster payroll preparation']}
            ],
            'recommended_products': [
                {'product_id': str(self.prod_a.id), 'relevant_features': [self.cap_a.description], 'addresses_problem_id': 'PROB-01'},
                {'product_id': str(self.prod_b.id), 'relevant_features': [], 'addresses_problem_id': 'PROB-01'},
            ],
        }
        validated = validate_and_ground_report(
            raw, visitor, list(conv.messages.all()), [],
            {str(self.prod_a.id): self.prod_a, str(self.prod_b.id): self.prod_b},
            self.cfg,
        )
        self.assertEqual(validated['report_subject_title'], 'Employee & Timesheet Management')
        self.assertNotIn('Our team can walk you through', validated['recommended_products'][0]['verified_description'])
        self.assertEqual(validated['recommended_products'][0]['product_category'], 'Workforce & Timesheets')
        self.assertIn(self.cap_a.description, validated['recommended_products'][0]['relevant_features'])

        html_out = build_consultation_report_html(
            report=validated,
            meta={
                'visitor_name': visitor.full_name,
                'company_name': visitor.company_name,
                'session_date': '2026-12-09 10:00 UTC',
                'duration': '8m',
                'consultation_reference': 'CAL-REDESIGN-01',
                'event_name': 'PSG Technology & Innovation Expo 2026',
                'booth_number': 'B45',
            },
            uploaded_docs=[],
            config=self.cfg,
            retention_notice='',
        )
        self.assertIn('<h1 class="doc-title">Employee &amp; Timesheet Management</h1>', html_out)
        self.assertIn('Recommended CALDIM Products', html_out)
        self.assertIn('Product Fit Comparison', html_out)
        self.assertIn('https://caldimproducts.com/products/caltims', html_out)

    def test_pdf_bytes_and_email_attachment_workflow(self):
        visitor, sess, conv = self._new_conv()
        ConversationMessage.objects.create(
            conversation=conv, role='user', content='We need warehouse stock tracking and barcode dispatch.'
        )
        ConversationMessage.objects.create(
            conversation=conv, role='assistant',
            content='A structured warehouse management workflow tracks bin stock, GRN, and dispatch.',
        )
        _, report, _ = generate_structured_consultation_report(conv, visitor)
        meta = {
            'visitor_name': visitor.full_name,
            'company_name': visitor.company_name,
            'session_date': '2026-12-09 10:15 UTC',
            'duration': '6m',
            'consultation_reference': 'CAL-REDESIGN-02',
            'event_name': 'PSG Technology & Innovation Expo 2026',
            'booth_number': 'B45',
        }
        pdf_bytes = render_consultation_report_pdf_bytes(report, meta, [], self.cfg, '')
        self.assertTrue(pdf_bytes.startswith(b'%PDF'))
        rl_bytes = _render_a4_pdf_via_reportlab(report, meta, [], self.cfg, '')
        self.assertTrue(rl_bytes.startswith(b'%PDF'))

        job = TranscriptEmailJob.objects.create(
            session=sess,
            visitor=visitor,
            conversation=conv,
            job_type='consultation_report',
            consultation_reference='CAL-REDESIGN-02',
            recipient_email='vignesh@example.com',
            idempotency_key=f'consultation_report:{sess.id}',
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
