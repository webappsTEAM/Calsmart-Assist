"""STG-06/07 acceptance: write-free generation and explicit persistence."""
import json
from dataclasses import FrozenInstanceError
from unittest.mock import patch

from django.core.exceptions import PermissionDenied
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from apps.ai.service import ai_orchestrator
from apps.ai.staged_generation import GeneratedTurn
from apps.ai.turn_contracts import prepare_turn_snapshot
from apps.consultations.models import ConsultationState, IntentClassificationRecord
from apps.conversations.models import Conversation, ConversationMessage
from apps.core.models import ActivityAuditLog
from apps.sessions_app.models import VisitorSession
from apps.staff.models import ApiUsageLog
from apps.visitors.models import Visitor

WRITE_PREFIXES = ('INSERT', 'UPDATE', 'DELETE', 'REPLACE')
TELEMETRY = [dict(provider='gemini', model_or_service='synthetic-model', endpoint='models.generate_content',
                  status_code=200, latency_ms=1.0, tokens_consumed=3, prompt_tokens=1, completion_tokens=2,
                  is_error=False, expo_day_number=1)]


def writes(queries):
    return [q['sql'] for q in queries.captured_queries
            if q['sql'].lstrip().upper().startswith(WRITE_PREFIXES)]


def provider_ok(*args, **kwargs):
    return ({'reply': 'A synthetic consultation answer about warehouse picking.', 'stage': 'discovery',
             'context_state': {'current_focus': 'Warehouse picking'}, 'quick_replies': ['Tell me more']},
            None, list(TELEMETRY))


def provider_fail(*args, **kwargs):
    return (None, 'synthetic provider outage', [dict(TELEMETRY[0], status_code=500, is_error=True,
                                                     error_message='synthetic provider outage')])


class StagedGenerationTests(TestCase):
    def setUp(self):
        self.visitor = Visitor.objects.create(full_name='Synthetic', company_name='Example')
        self.session = VisitorSession.objects.create(visitor=self.visitor)
        self.conversation = Conversation.objects.create(visitor=self.visitor, session=self.session)
        self.message = ConversationMessage.objects.create(
            conversation=self.conversation, role='user', content='Our warehouse picking is slow')

    def snapshot(self):
        return prepare_turn_snapshot(session_token=self.session.session_token,
                                     conversation_id=self.conversation.id, message_id=self.message.id)

    def generate(self, provider=provider_ok, **kwargs):
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', side_effect=provider):
            with CaptureQueriesContext(connection) as queries:
                generated = ai_orchestrator.generate_staged_turn(self.conversation, **kwargs)
        return generated, queries

    def test_t01_snapshot_generation_performs_no_writes(self):
        generated, queries = self.generate(user_message_text=self.message.content, turn_snapshot=self.snapshot())
        self.assertEqual(writes(queries), [])
        self.assertIsInstance(generated, GeneratedTurn)
        self.assertFalse(generated.is_error)
        self.assertFalse(ApiUsageLog.objects.exists())
        self.assertFalse(IntentClassificationRecord.objects.exists())
        self.assertFalse(ConsultationState.objects.filter(conversation=self.conversation).exists())

    def test_t02_direct_generation_performs_no_writes_and_defers_user_message(self):
        generated, queries = self.generate(user_message_text='A brand new direct question about payroll')
        self.assertEqual(writes(queries), [])
        self.assertTrue(generated.persist_user_message)
        self.assertFalse(ConversationMessage.objects.filter(content__startswith='A brand new direct').exists())
        ai_orchestrator.persist_generated_turn(generated, self.conversation)
        self.assertEqual(ConversationMessage.objects.filter(
            content='A brand new direct question about payroll', role='user').count(), 1)

    def test_t03_result_is_immutable_and_complete(self):
        generated, _ = self.generate(user_message_text=self.message.content, turn_snapshot=self.snapshot())
        with self.assertRaises(FrozenInstanceError):
            generated.response_json = '{}'
        copy = generated.response
        copy['reply'] = 'mutated'
        self.assertNotEqual(generated.response['reply'], 'mutated')
        self.assertIn('warehouse picking', generated.response['reply'])
        self.assertEqual(json.loads(generated.telemetry_json), TELEMETRY)
        self.assertEqual(generated.conversation_id, str(self.conversation.id))
        self.assertIn('visitor_intent', json.loads(generated.visitor_intent_info_json))
        with self.assertRaises(TypeError):
            GeneratedTurn(**{**generated.__dict__, 'telemetry_json': []})

    def test_t04_persistence_applies_telemetry_intent_audit_and_state(self):
        generated, _ = self.generate(user_message_text=self.message.content, turn_snapshot=self.snapshot())
        result = ai_orchestrator.persist_generated_turn(generated, self.conversation)
        self.assertEqual(ApiUsageLog.objects.filter(model_or_service='synthetic-model').count(), 1)
        record = IntentClassificationRecord.objects.get(conversation=self.conversation)
        self.assertEqual(record.message_id, str(self.message.id))
        self.assertTrue(ActivityAuditLog.objects.filter(action='intent_classified').exists())
        self.assertTrue(ConsultationState.objects.filter(conversation=self.conversation).exists())
        self.assertIn('visitor_intent', result)

    def test_t05_persistence_rejects_other_conversation(self):
        generated, _ = self.generate(user_message_text=self.message.content, turn_snapshot=self.snapshot())
        other = Conversation.objects.create(visitor=self.visitor, session=self.session)
        with self.assertRaises(PermissionDenied):
            ai_orchestrator.persist_generated_turn(generated, other)
        self.assertFalse(ApiUsageLog.objects.exists())
        self.assertFalse(IntentClassificationRecord.objects.exists())

    def test_t06_provider_failure_is_an_error_result_without_business_writes(self):
        generated, queries = self.generate(provider_fail, user_message_text=self.message.content,
                                           turn_snapshot=self.snapshot())
        self.assertEqual(writes(queries), [])
        self.assertTrue(generated.is_error)
        result = ai_orchestrator.persist_generated_turn(generated, self.conversation)
        self.assertTrue(result['is_error'])
        self.assertTrue(result['can_retry'])
        self.assertEqual(ApiUsageLog.objects.filter(is_error=True).count(), 1)
        self.assertFalse(IntentClassificationRecord.objects.exists())
        self.assertFalse(ConsultationState.objects.filter(conversation=self.conversation).exists())

    def test_t07_closed_session_before_persistence_is_rejected(self):
        from apps.sessions_app.exceptions import SessionClosed
        generated, _ = self.generate(user_message_text=self.message.content, turn_snapshot=self.snapshot())
        VisitorSession.objects.filter(id=self.session.id).update(is_active=False)
        with self.assertRaises(SessionClosed):
            ai_orchestrator.persist_generated_turn(generated, self.conversation)
        self.assertFalse(IntentClassificationRecord.objects.exists())

    def test_t08_process_turn_composes_generation_and_persistence(self):
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', side_effect=provider_ok):
            result = ai_orchestrator.process_turn(self.conversation, self.message.content,
                                                  turn_snapshot=self.snapshot())
        self.assertIn('warehouse picking', result['reply'])
        self.assertEqual(ApiUsageLog.objects.count(), 1)
        self.assertEqual(IntentClassificationRecord.objects.filter(conversation=self.conversation).count(), 1)

    def test_t09_offline_generation_is_write_free(self):
        with patch.object(ai_orchestrator, 'client', None):
            with CaptureQueriesContext(connection) as queries:
                generated = ai_orchestrator.generate_staged_turn(
                    self.conversation, self.message.content, turn_snapshot=self.snapshot())
        self.assertEqual(writes(queries), [])
        self.assertTrue(generated.response.get('reply'))


class CommitRevalidationTests(TestCase):
    """STG-08: snapshot facts are rechecked inside the commit transaction."""

    def setUp(self):
        from datetime import timedelta
        from django.utils import timezone
        from apps.uploads.models import UploadedDocument
        self.visitor = Visitor.objects.create(full_name='Synthetic', company_name='Example')
        self.session = VisitorSession.objects.create(visitor=self.visitor)
        self.conversation = Conversation.objects.create(visitor=self.visitor, session=self.session)
        self.doc = UploadedDocument.objects.create(
            visitor=self.visitor, conversation=self.conversation, original_filename='synthetic.pdf',
            file='synthetic.pdf', file_type='application/pdf', file_extension='.pdf', file_size=1,
            checksum='stg08', validation_status='valid', processing_status='ready',
            extracted_text='Synthetic document text', expires_at=timezone.now() + timedelta(days=1))
        self.message = ConversationMessage.objects.create(
            conversation=self.conversation, role='user', content='Please review the attached document')

    def snapshot(self):
        return prepare_turn_snapshot(session_token=self.session.session_token, conversation_id=self.conversation.id,
                                     message_id=self.message.id, attachment_ids=(self.doc.id,))

    def generated(self):
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', side_effect=provider_ok):
            return ai_orchestrator.generate_staged_turn(self.conversation, self.message.content,
                                                        turn_snapshot=self.snapshot())

    def expire_doc(self):
        from datetime import timedelta
        from django.utils import timezone
        self.doc.expires_at = timezone.now() - timedelta(seconds=1)
        self.doc.save(update_fields=['expires_at'])

    def test_t10_attachment_expiring_after_generation_rejects_commit(self):
        from apps.ai.staged_generation import StaleAttachment
        generated = self.generated()
        self.expire_doc()
        with self.assertRaises(StaleAttachment):
            ai_orchestrator.persist_generated_turn(generated, self.conversation)
        self.assertFalse(IntentClassificationRecord.objects.exists())
        self.assertFalse(ConsultationState.objects.filter(conversation=self.conversation).exists())

    def test_t11_deactivated_originating_message_rejects_commit(self):
        from apps.ai.staged_generation import StaleAttachment, StaleTurn
        generated = self.generated()
        ConversationMessage.objects.filter(id=self.message.id).update(is_active=False)
        with self.assertRaises(StaleTurn) as caught:
            ai_orchestrator.persist_generated_turn(generated, self.conversation)
        self.assertNotIsInstance(caught.exception, StaleAttachment)
        self.assertFalse(IntentClassificationRecord.objects.exists())

    def test_t12_valid_snapshot_commits(self):
        ai_orchestrator.persist_generated_turn(self.generated(), self.conversation)
        self.assertTrue(IntentClassificationRecord.objects.filter(conversation=self.conversation).exists())

    def test_t13_real_queue_reports_attachment_lost_during_generation(self):
        from apps.conversations.models import QueuedMessage
        from apps.conversations.queue_service import queue_service
        item = queue_service.enqueue_message(self.conversation, 'Review the attached synthetic file',
                                             attachments=[{'id': str(self.doc.id)}], trigger_worker=False)

        def provider_then_expire(*args, **kwargs):
            self.expire_doc()  # retention wins while the provider is running
            return provider_ok()
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', side_effect=provider_then_expire):
            queue_service.process_conversation_queue(str(self.conversation.id))
        item.refresh_from_db()
        self.assertEqual(item.status, 'failed')
        self.assertEqual(item.retry_count, 0)  # not retried
        self.assertIn('unavailable', item.assistant_message.content)
        self.assertFalse(IntentClassificationRecord.objects.filter(conversation=self.conversation).exists())
        self.assertFalse(ConversationMessage.objects.filter(
            conversation=self.conversation, content__contains='synthetic consultation answer').exists())


class RegenerationPathIntegrationTests(TestCase):
    """STG-10: regeneration uses the staged, snapshot-revalidated path."""

    def setUp(self):
        self.visitor = Visitor.objects.create(full_name='Synthetic', company_name='Example')
        self.session = VisitorSession.objects.create(visitor=self.visitor)
        self.conversation = Conversation.objects.create(visitor=self.visitor, session=self.session)

    def run_queue(self):
        from apps.conversations.queue_service import queue_service
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', side_effect=provider_ok):
            queue_service.process_conversation_queue(str(self.conversation.id))

    def test_t14_regenerating_older_turn_attributes_its_own_message(self):
        from apps.conversations.queue_service import queue_service
        first = queue_service.enqueue_message(self.conversation, 'First synthetic warehouse question', trigger_worker=False)
        queue_service.enqueue_message(self.conversation, 'Second synthetic payroll question', trigger_worker=False)
        self.run_queue()
        first.refresh_from_db()
        IntentClassificationRecord.objects.all().delete()
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', side_effect=provider_ok):
            message, error, status = queue_service.regenerate_assistant_message(
                self.conversation, first.assistant_message)
        self.assertEqual((error, status), (None, 200))
        record = IntentClassificationRecord.objects.get(conversation=self.conversation)
        self.assertEqual(record.message_id, str(first.user_message_id))

    def test_t15_regeneration_rejected_when_session_closed_before_commit(self):
        from apps.conversations.queue_service import queue_service
        item = queue_service.enqueue_message(self.conversation, 'Synthetic question', trigger_worker=False)
        self.run_queue()
        item.refresh_from_db()
        original = item.assistant_message.content
        IntentClassificationRecord.objects.all().delete()

        def provider_then_close(*args, **kwargs):
            VisitorSession.objects.filter(id=self.session.id).update(is_active=False)
            return provider_ok()
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', side_effect=provider_then_close):
            message, error, status = queue_service.regenerate_assistant_message(
                self.conversation, item.assistant_message)
        self.assertIsNone(message)
        self.assertEqual(status, 503)
        item.assistant_message.refresh_from_db()
        self.assertEqual(item.assistant_message.content, original)
        self.assertFalse(IntentClassificationRecord.objects.exists())


class CoordinatedRevalidationTests(TestCase):
    """STG-08: any authoritative context write after generation rejects the commit."""

    def setUp(self):
        self.visitor = Visitor.objects.create(full_name='Synthetic', company_name='Example')
        self.session = VisitorSession.objects.create(visitor=self.visitor)
        self.conversation = Conversation.objects.create(visitor=self.visitor, session=self.session)
        self.message = ConversationMessage.objects.create(
            conversation=self.conversation, role='user', content='Our warehouse picking is slow')

    def generated(self):
        snapshot = prepare_turn_snapshot(session_token=self.session.session_token,
                                         conversation_id=self.conversation.id, message_id=self.message.id)
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', side_effect=provider_ok):
            return ai_orchestrator.generate_staged_turn(self.conversation, self.message.content,
                                                        turn_snapshot=snapshot)

    def assert_rejected(self, concurrent_write):
        from apps.ai.staged_generation import StaleContext
        generated = self.generated()
        concurrent_write()
        with self.assertRaises(StaleContext):
            ai_orchestrator.persist_generated_turn(generated, self.conversation)
        self.assertFalse(IntentClassificationRecord.objects.exists())
        self.assertFalse(ActivityAuditLog.objects.filter(action='intent_classified').exists())

    def test_t16_visitor_profile_change(self):
        self.assert_rejected(lambda: Visitor.objects.filter(pk=self.visitor.pk).update(industry='Changed'))

    def test_t17_consent_change(self):
        from apps.visitors.privacy import record_consent_change
        self.assert_rejected(lambda: record_consent_change(
            visitor=self.visitor, consent_type='email_summary', is_granted=True, consent_source='test'))

    def test_t18_identity_change(self):
        from apps.visitors.models import VisitorIdentity
        self.assert_rejected(lambda: VisitorIdentity.objects.create(
            visitor=self.visitor, identity_type='email', identity_value='synthetic@example.test'))

    def test_t19_consultation_change(self):
        self.assert_rejected(lambda: ConsultationState.objects.create(
            conversation=self.conversation, current_focus='Edited by staff'))

    def test_t20_unchanged_context_commits(self):
        ai_orchestrator.persist_generated_turn(self.generated(), self.conversation)
        self.assertEqual(IntentClassificationRecord.objects.count(), 1)

    def test_t21_queue_retries_stale_context_to_a_consistent_result(self):
        from apps.conversations.queue_service import queue_service
        from apps.visitors.privacy import record_consent_change
        conversation = Conversation.objects.create(visitor=self.visitor, session=self.session)
        item = queue_service.enqueue_message(conversation, 'Synthetic queued question', trigger_worker=False)
        calls = []

        def provider(*args, **kwargs):
            calls.append(1)
            if len(calls) == 1:  # an independent writer races the first attempt
                record_consent_change(visitor=self.visitor, consent_type='email_summary',
                                      is_granted=True, consent_source='test')
            return provider_ok()
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', side_effect=provider), \
             patch('time.sleep'):
            queue_service.process_conversation_queue(str(conversation.id))
        item.refresh_from_db()
        self.assertEqual(len(calls), 2)
        self.assertEqual((item.status, item.retry_count), ('completed', 1))
        self.assertEqual(IntentClassificationRecord.objects.filter(conversation=conversation).count(), 1)
        self.assertEqual(ApiUsageLog.objects.filter(model_or_service='synthetic-model').count(), 2)
