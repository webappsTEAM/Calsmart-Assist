"""Report / email workflow acceptance (locmem email backend, no provider, no real email).

Covers multi-conversation aggregation, verified email + consent gating, logout
closure, pending turns, duplicate-dispatch prevention, durable status, retry
and failure recovery, and the company website link.
"""
import shutil
import tempfile
from datetime import timedelta
from unittest.mock import patch

from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.consultations.models import ConsultationState
from apps.conversations.models import Conversation, ConversationMessage, QueuedMessage
from apps.notifications.models import EmailDeliveryAttempt, TranscriptEmailJob
from apps.notifications.report_ai_service import generate_structured_consultation_report, report_scope
from apps.notifications.report_pdf_service import build_consultation_report_html
from apps.notifications.transcript_service import (dispatch_due_transcript_jobs, enqueue_transcript_report_job,
                                                   process_transcript_email_job, recover_stale_report_jobs)
from apps.products.models import Product, ProductCapability
from apps.recommendations.models import ProductRecommendation
from apps.sessions_app.models import VisitorSession
from apps.staff.models import SystemNotification
from apps.visitors.models import Visitor, VisitorConsent, VisitorIdentity

WEBSITE = 'https://caldimproducts.com/'


class ReportWorkflowTests(TestCase):
    def setUp(self):
        self.media = tempfile.mkdtemp(prefix='calsmart_report_wf_')
        self._ov = override_settings(MEDIA_ROOT=self.media, BACKGROUND_WORKER_MODE='external',
                                     EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
        self._ov.enable()
        from apps.ai.service import ai_orchestrator
        self._client = ai_orchestrator.client
        ai_orchestrator.client = None
        self.product = Product.objects.create(name='Synthetic Dock Suite', slug='synthetic-dock', status='approved',
                                              description='Synthetic', website_url='')
        ProductCapability.objects.create(product=self.product, name='Dock scheduling',
                                         description='Synthetic dock scheduling.', is_verified=True)
        self.visitor = Visitor.objects.create(full_name='Report Visitor', company_name='Example Co',
                                              visitor_mode='registered', email_verification_status='VERIFIED')
        VisitorIdentity.objects.create(visitor=self.visitor, identity_type='email', identity_value='visitor@example.test',
                                       is_verified=True, verified_at=timezone.now())
        VisitorConsent.objects.create(visitor=self.visitor, consent_type='email_summary', purpose='Report',
                                      is_granted=True, granted_at=timezone.now())
        self.session = VisitorSession.objects.create(visitor=self.visitor, is_active=True)
        self.first = Conversation.objects.create(visitor=self.visitor, session=self.session, title='Dispatch')
        ConsultationState.objects.create(conversation=self.first, primary_problem='Dispatch delays of two hours daily')
        self.say(self.first, 'Our dispatch is delayed by two hours every day because dock slots clash.')
        ProductRecommendation.objects.create(conversation=self.first, product=self.product,
                                             fit_classification='partial_fit', rationale='Requires review')
        self.second = Conversation.objects.create(visitor=self.visitor, session=self.session, title='Payroll')
        ConsultationState.objects.create(conversation=self.second, primary_problem='Manual overtime calculation errors')
        self.say(self.second, 'Overtime is calculated manually in spreadsheets and has frequent errors.')

    def tearDown(self):
        from apps.ai.service import ai_orchestrator
        ai_orchestrator.client = self._client
        self._ov.disable()
        shutil.rmtree(self.media, ignore_errors=True)

    def say(self, conv, text):
        ConversationMessage.objects.create(conversation=conv, role='user', content=text)
        ConversationMessage.objects.create(conversation=conv, role='assistant', content='Map the workflow first.')

    def end_session(self, send=True):
        return APIClient().post(f'/api/v1/sessions/{self.session.id}/end/', {'send_report_email': send},
                                format='json', HTTP_X_SESSION_TOKEN=str(self.session.session_token))

    # W01
    def test_w01_report_aggregates_every_conversation_of_the_session(self):
        Conversation.objects.create(visitor=self.visitor, session=self.session, title='Trivial')  # latest, empty
        latest = Conversation.objects.filter(session=self.session).order_by('-created_at').first()
        meaningful, msgs, scope = report_scope(latest)
        self.assertTrue(meaningful)
        self.assertEqual([c.pk for c in scope], [self.first.pk, self.second.pk])
        status, report, _ = generate_structured_consultation_report(latest, self.visitor)
        self.assertEqual(status, 'fallback_generated')
        titles = ' '.join(p['title'] for p in report['problem_statements']).lower()
        self.assertIn('dispatch', titles)
        self.assertIn('overtime', titles)
        self.assertEqual(len({p['problem_id'] for p in report['problem_statements']}), len(report['problem_statements']))
        for solution in report['suggested_solutions']:
            self.assertIn(solution['problem_id'], {p['problem_id'] for p in report['problem_statements']})
        self.assertEqual([p['product_name'] for p in report['recommended_products']], ['Synthetic Dock Suite'])
        self.assertEqual(report['recommended_products'][0]['website_url'], WEBSITE)
        self.assertTrue(report['limitations'])

    # W02
    def test_w02_logout_with_consent_queues_one_job_and_email_carries_website(self):
        response = self.end_session(send=True)
        self.assertEqual(response.data['report_status'], 'queued')
        again = enqueue_transcript_report_job(self.session)
        self.assertEqual(TranscriptEmailJob.objects.filter(session=self.session).count(), 1)
        self.assertEqual(again[0].pk, TranscriptEmailJob.objects.get(session=self.session).pk)
        job = TranscriptEmailJob.objects.get(session=self.session)
        self.assertTrue(process_transcript_email_job(str(job.pk), 'worker-a'))
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, ['visitor@example.test'])
        self.assertIn(WEBSITE, message.body)
        self.assertEqual(message.attachments[0][2], 'application/pdf')
        job.refresh_from_db()
        self.assertEqual(job.status, 'accepted_by_provider')
        self.assertEqual(EmailDeliveryAttempt.objects.get(notification=job.notification).status, 'success')
        html = build_consultation_report_html(job.structured_report_json, {'visitor_name': 'V'}, [], None, '')
        self.assertIn(WEBSITE, html)

    # W03
    def test_w03_no_consent_or_unverified_email_never_sends(self):
        response = self.end_session(send=False)
        self.assertEqual(response.data['report_status'], 'not_requested')
        self.assertFalse(TranscriptEmailJob.objects.exists())
        VisitorIdentity.objects.filter(visitor=self.visitor).update(is_verified=False)
        self.assertEqual(enqueue_transcript_report_job(self.session)[1], 'not_eligible_unverified_email')
        self.assertEqual(len(mail.outbox), 0)

    # W04
    def test_w04_consent_withdrawn_after_queue_cancels_before_send(self):
        job, _ = enqueue_transcript_report_job(self.session)
        VisitorConsent.objects.filter(visitor=self.visitor).update(is_granted=False)
        self.assertFalse(process_transcript_email_job(str(job.pk)))
        job.refresh_from_db()
        self.assertEqual(job.status, 'cancelled')
        self.assertEqual(len(mail.outbox), 0)

    # W05
    def test_w05_pending_turns_defer_the_report_until_complete(self):
        job, _ = enqueue_transcript_report_job(self.session)
        item = QueuedMessage.objects.create(conversation=self.second, visitor=self.visitor, content='late question', status='queued',
                                            sequence_number=99)
        self.assertFalse(process_transcript_email_job(str(job.pk)))
        job.refresh_from_db()
        self.assertEqual((job.status, job.has_pending_ai_turns), ('retry_scheduled', True))
        self.assertEqual(len(mail.outbox), 0)
        item.status = 'completed'; item.save(update_fields=['status'])
        TranscriptEmailJob.objects.filter(pk=job.pk).update(next_attempt_at=timezone.now())
        self.assertEqual(dispatch_due_transcript_jobs(worker_id='worker-b'), 1)
        self.assertEqual(len(mail.outbox), 1)

    # W06
    def test_w06_duplicate_dispatch_prevented_by_claim_and_terminal_status(self):
        job, _ = enqueue_transcript_report_job(self.session)
        TranscriptEmailJob.objects.filter(pk=job.pk).update(status='processing', worker_claimed_at=timezone.now())
        self.assertFalse(process_transcript_email_job(str(job.pk), 'worker-b'))  # held by another worker
        TranscriptEmailJob.objects.filter(pk=job.pk).update(status='queued')
        self.assertTrue(process_transcript_email_job(str(job.pk), 'worker-a'))
        self.assertTrue(process_transcript_email_job(str(job.pk), 'worker-c'))  # terminal: no resend
        self.assertEqual(len(mail.outbox), 1)

    # W07
    def test_w07_smtp_failure_retries_durably_then_fails_with_notification(self):
        job, _ = enqueue_transcript_report_job(self.session)
        with patch('django.core.mail.EmailMultiAlternatives.send', side_effect=OSError('smtp down')):
            for attempt in range(1, job.max_attempts + 1):
                TranscriptEmailJob.objects.filter(pk=job.pk).update(next_attempt_at=timezone.now())
                self.assertFalse(process_transcript_email_job(str(job.pk)))
                job.refresh_from_db()
                expected = 'failed' if attempt == job.max_attempts else 'retry_scheduled'
                self.assertEqual((job.status, job.attempt_count), (expected, attempt))
        self.assertEqual(EmailDeliveryAttempt.objects.filter(notification=job.notification, status='failed').count(),
                         job.max_attempts)
        self.assertTrue(SystemNotification.objects.filter(related_resource_id=str(job.pk)).exists())
        self.assertEqual(len(mail.outbox), 0)
        # The stored PDF/report survive for a staff-initiated retry; no regeneration is needed.
        self.assertTrue(job.structured_report_json)

    # W08
    def test_w08_crash_before_smtp_is_recovered_and_retried(self):
        job, _ = enqueue_transcript_report_job(self.session)
        TranscriptEmailJob.objects.filter(pk=job.pk).update(
            status='processing', worker_claimed_at=timezone.now() - timedelta(minutes=30))
        self.assertEqual(recover_stale_report_jobs(), 1)
        job.refresh_from_db()
        self.assertEqual(job.status, 'retry_scheduled')
        self.assertTrue(process_transcript_email_job(str(job.pk)))
        self.assertEqual(len(mail.outbox), 1)

    # W09
    def test_w09_crash_during_smtp_dispatch_is_not_resent(self):
        job, _ = enqueue_transcript_report_job(self.session)

        def crash_after_handoff(*args, **kwargs):
            raise SystemExit('worker killed during SMTP transmission')
        with patch('django.core.mail.EmailMultiAlternatives.send', side_effect=crash_after_handoff):
            with self.assertRaises(SystemExit):
                process_transcript_email_job(str(job.pk))
        job.refresh_from_db()
        self.assertEqual(job.status, 'processing')
        self.assertEqual(EmailDeliveryAttempt.objects.get(notification=job.notification).status, 'dispatching')
        TranscriptEmailJob.objects.filter(pk=job.pk).update(worker_claimed_at=timezone.now() - timedelta(minutes=30))
        self.assertEqual(recover_stale_report_jobs(), 0)
        job.refresh_from_db()
        self.assertEqual(job.status, 'failed')
        self.assertIn('outcome unknown', job.last_error)
        self.assertEqual(EmailDeliveryAttempt.objects.get(notification=job.notification).status, 'outcome_unknown')
        self.assertEqual(dispatch_due_transcript_jobs(), 0)
        self.assertEqual(len(mail.outbox), 0)
        self.assertTrue(SystemNotification.objects.filter(title__icontains='outcome unknown').exists())

    # W10
    def test_w10_pdf_generation_failure_is_retried_without_email(self):
        job, _ = enqueue_transcript_report_job(self.session)
        with patch('apps.notifications.transcript_service.render_consultation_report_pdf_bytes',
                   side_effect=RuntimeError('pdf engine fault')):
            self.assertFalse(process_transcript_email_job(str(job.pk)))
        job.refresh_from_db()
        self.assertEqual((job.status, job.report_generation_status), ('retry_scheduled', 'failed'))
        self.assertEqual(len(mail.outbox), 0)

    # W11
    def test_w11_staff_resend_of_unknown_outcome_requires_explicit_confirmation(self):
        from apps.core.models import ActivityAuditLog
        from apps.core.test_handover_gates import _make_staff
        _, _, token, _ = _make_staff('report_admin', 'admin')
        job, _ = enqueue_transcript_report_job(self.session)
        with patch('django.core.mail.EmailMultiAlternatives.send', side_effect=SystemExit('killed')):
            with self.assertRaises(SystemExit):
                process_transcript_email_job(str(job.pk))
        TranscriptEmailJob.objects.filter(pk=job.pk).update(worker_claimed_at=timezone.now() - timedelta(minutes=30))
        recover_stale_report_jobs()
        url = f'/api/v1/dashboard/transcript-jobs/{job.pk}/resend/'
        client = APIClient()
        refused = client.post(url, {}, format='json', HTTP_X_STAFF_TOKEN=token)
        self.assertEqual(refused.status_code, 409)
        self.assertEqual(refused.json()['code'], 'delivery_outcome_unknown')
        self.assertEqual(client.post(url, {'confirm_possible_duplicate': 'yes'}, format='json',
                                     HTTP_X_STAFF_TOKEN=token).status_code, 409)
        job.refresh_from_db()
        self.assertEqual(job.status, 'failed')
        self.assertEqual(len(mail.outbox), 0)
        confirmed = client.post(url, {'confirm_possible_duplicate': True}, format='json', HTTP_X_STAFF_TOKEN=token)
        self.assertEqual(confirmed.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        audit = ActivityAuditLog.objects.get(action='transcript_report_staff_resend', resource_id=str(job.pk))
        self.assertTrue(audit.details['previous_outcome_unknown'])
        self.assertTrue(audit.details['duplicate_risk_confirmed'])
