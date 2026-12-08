"""STG-11/12/13 acceptance: renewable database-time leases and fenced commits."""
import threading
import time
import uuid
from datetime import timedelta
from unittest.mock import patch

from django.db import close_old_connections, connection, connections
from django.db.models.functions import Now
from django.test import TestCase, TransactionTestCase, override_settings

from apps.ai.service import ai_orchestrator
from apps.conversations.models import Conversation, ConversationMessage, QueuedMessage
from apps.conversations.queue_service import LeaseLost, queue_service
from apps.conversations.test_support import mocked_turns
from apps.sessions_app.models import VisitorSession
from apps.staff.models import ApiUsageLog
from apps.visitors.models import Visitor

USAGE = dict(provider='gemini', model_or_service='synthetic-model', endpoint='models.generate_content',
             status_code=200, latency_ms=1.0, tokens_consumed=3, prompt_tokens=1, completion_tokens=2,
             is_error=False, expo_day_number=1)


def expire(item_id):
    QueuedMessage.objects.filter(pk=item_id).update(lease_expires_at=Now() - timedelta(seconds=1))


@override_settings(QUEUE_EXECUTION_MODE='leased')
class LeasedQueueTests(TestCase):
    def setUp(self):
        visitor = Visitor.objects.create(full_name='Lease test', company_name='Example')
        session = VisitorSession.objects.create(visitor=visitor)
        self.conv = Conversation.objects.create(visitor=visitor, session=session)

    def enqueue(self, text):
        return queue_service.enqueue_message(self.conv, text, trigger_worker=False)

    def test_l01_fifo_order_and_completion(self):
        items = [self.enqueue(f'Msg {i}') for i in (1, 2, 3)]
        with mocked_turns() as calls:
            self.assertTrue(queue_service.process_conversation_queue(str(self.conv.id)))
        self.assertEqual(calls, ['Msg 1', 'Msg 2', 'Msg 3'])
        for index, item in enumerate(items, 1):
            item.refresh_from_db()
            self.assertEqual(item.status, 'completed')
            self.assertIsNone(item.lease_expires_at)
            self.assertEqual(item.assistant_message.metadata['sequence_number'], index)
            self.assertEqual(item.fencing_generation, 1)

    def test_l02_claim_issues_durable_token_and_generation(self):
        item = self.enqueue('Claim me')
        first = queue_service.claim_head(str(self.conv.id), 'worker-a')
        item.refresh_from_db()
        self.assertEqual((item.status, item.lease_token, item.fencing_generation), ('processing', first.token, 1))
        self.assertIsNotNone(item.lease_expires_at)
        self.assertIsNone(queue_service.claim_head(str(self.conv.id), 'worker-b'))  # unexpired lease
        expire(item.pk)
        second = queue_service.claim_head(str(self.conv.id), 'worker-b')
        self.assertEqual(second.generation, 2)
        self.assertNotEqual(second.token, first.token)

    def test_l03_fence_rejects_expired_stolen_and_completed_claims(self):
        item = self.enqueue('Fence me')
        claim = queue_service.claim_head(str(self.conv.id), 'worker-a')
        self.assertEqual(queue_service.fence(claim).pk, item.pk)
        expire(item.pk)
        with self.assertRaises(LeaseLost):  # expired by database time
            queue_service.fence(claim)
        stolen = queue_service.claim_head(str(self.conv.id), 'worker-b')
        with self.assertRaises(LeaseLost):  # superseded generation/token
            queue_service.fence(claim)
        self.assertEqual(queue_service.fence(stolen).pk, item.pk)

    def test_l04_stale_worker_cannot_overwrite_newer_result(self):
        item = self.enqueue('Contested')
        stale = queue_service.claim_head(str(self.conv.id), 'worker-a')
        with mocked_turns({'reply': 'Stale reply', 'stage': 'discovery', 'context_state': {}}):
            generated = ai_orchestrator.generate_staged_turn(self.conv, item.content)
        expire(item.pk)
        with mocked_turns({'reply': 'Fresh reply', 'stage': 'discovery', 'context_state': {}}):
            self.assertTrue(queue_service.process_conversation_queue(str(self.conv.id)))
            with self.assertRaises(LeaseLost):
                queue_service._commit_generated(str(self.conv.id), stale, generated)
        item.refresh_from_db()
        self.assertEqual(item.status, 'completed')
        replies = list(ConversationMessage.objects.filter(conversation=self.conv, role='assistant')
                       .values_list('content', flat=True))
        self.assertEqual(replies, ['Fresh reply'])

    def test_l05_provider_usage_survives_failed_business_persistence(self):
        item = self.enqueue('Account for me')
        item.max_retries = 2
        item.save(update_fields=['max_retries'])

        def fail(conv, text):
            ConversationMessage.objects.create(conversation=conv, role='assistant', content='Uncommitted')
            raise RuntimeError('injected business failure')
        with mocked_turns(on_persist=fail, telemetry=[USAGE]), patch('time.sleep'):
            queue_service.process_conversation_queue(str(self.conv.id))
        item.refresh_from_db()
        self.assertEqual(item.status, 'failed')
        self.assertEqual(item.retry_count, 2)
        self.assertEqual(ApiUsageLog.objects.filter(model_or_service='synthetic-model').count(), 2)
        self.assertFalse(ConversationMessage.objects.filter(content='Uncommitted').exists())

    def test_l06_renewal_uses_database_time_and_requires_ownership(self):
        item = self.enqueue('Renew me')
        claim = queue_service.claim_head(str(self.conv.id), 'worker-a')
        QueuedMessage.objects.filter(pk=item.pk).update(lease_expires_at=Now() + timedelta(seconds=5))
        before = QueuedMessage.objects.get(pk=item.pk).lease_expires_at
        self.assertTrue(queue_service.renew_lease(claim))
        after = QueuedMessage.objects.get(pk=item.pk)
        self.assertGreater(after.lease_expires_at, before)
        self.assertIsNotNone(after.heartbeat_at)
        forged = type(claim)(claim.item_id, uuid.uuid4().hex, claim.generation)
        self.assertFalse(queue_service.renew_lease(forged))
        expire(item.pk)
        self.assertFalse(queue_service.renew_lease(claim))  # an expired lease cannot be revived

    def test_l07_expired_worker_recovery(self):
        item = self.enqueue('Recover me')
        queue_service.claim_head(str(self.conv.id), 'crashed')
        expire(item.pk)
        self.assertEqual(queue_service.recover_stale_leases(), 1)
        item.refresh_from_db()
        self.assertEqual((item.status, item.lease_token), ('queued', ''))
        with mocked_turns():
            self.assertTrue(queue_service.claim_and_process_next_conversation('replacement'))
        item.refresh_from_db()
        self.assertEqual((item.status, item.fencing_generation), ('completed', 2))

    def test_l08_lease_lost_during_generation_writes_nothing(self):
        item = self.enqueue('Lose lease')

        def steal(conv, text, **kwargs):
            expire(item.pk)
            queue_service.claim_head(str(self.conv.id), 'thief')
        with mocked_turns(on_generate=steal):
            queue_service.process_conversation_queue(str(self.conv.id))
        item.refresh_from_db()
        self.assertEqual((item.status, item.fencing_generation), ('processing', 2))
        self.assertFalse(ConversationMessage.objects.filter(conversation=self.conv, role='assistant').exists())

    def test_l09_leased_regeneration_refuses_to_overwrite_newer_target(self):
        item = self.enqueue('Original question')
        with mocked_turns({'reply': 'First answer', 'stage': 'discovery', 'context_state': {}}):
            queue_service.process_conversation_queue(str(self.conv.id))
        item.refresh_from_db()
        target = item.assistant_message

        def concurrent_edit(conv, text, **kwargs):
            ConversationMessage.objects.filter(pk=target.pk).update(content='Newer answer', updated_at=Now())
        with mocked_turns({'reply': 'Stale regeneration', 'stage': 'discovery', 'context_state': {}},
                          on_generate=concurrent_edit):
            message, error, status = queue_service.regenerate_assistant_message(self.conv, target)
        self.assertEqual((message, status), (None, 409))
        target.refresh_from_db()
        self.assertEqual(target.content, 'Newer answer')


@override_settings(QUEUE_EXECUTION_MODE='leased')
class PostgreSQLLeasedQueueTests(TransactionTestCase):
    def setUp(self):
        if connection.vendor != 'postgresql':
            self.skipTest('Requires PostgreSQL row locks and independent connections')
        visitor = Visitor.objects.create(full_name='Lease PG', company_name='Example')
        session = VisitorSession.objects.create(visitor=visitor, session_token=uuid.uuid4())
        self.conv = Conversation.objects.create(visitor=visitor, session=session)

    def run_worker(self, outcomes, errors, name='worker'):
        close_old_connections()
        try:
            outcomes.append(queue_service.claim_and_process_next_conversation(name))
        except BaseException as exc:  # noqa: B902 - record crashes for assertions
            errors.append(exc)
        finally:
            connections.close_all()

    def conversation_row_is_unlocked(self):
        """True when another connection can lock the conversation row immediately."""
        result = []

        def probe():
            close_old_connections()
            try:
                from django.db import transaction
                with transaction.atomic():
                    with connection.cursor() as cursor:
                        cursor.execute('SELECT id FROM conversations_conversation WHERE id = %s FOR UPDATE NOWAIT',
                                       [str(self.conv.id)])
                result.append(True)
            except Exception:
                result.append(False)
            finally:
                connections.close_all()
        thread = threading.Thread(target=probe)
        thread.start(); thread.join(10)
        return result == [True]

    def test_p01_generation_runs_outside_any_transaction(self):
        queue_service.enqueue_message(self.conv, 'Outside', trigger_worker=False)
        seen = {}

        def observe(conv, text, **kwargs):
            seen['in_atomic'] = connection.in_atomic_block
            seen['row_unlocked'] = self.conversation_row_is_unlocked()
        with mocked_turns(on_generate=observe):
            self.assertTrue(queue_service.claim_and_process_next_conversation('w'))
        self.assertEqual(seen, {'in_atomic': False, 'row_unlocked': True})

    def test_p02_later_enqueue_completes_while_slow_provider_blocked(self):
        first = queue_service.enqueue_message(self.conv, 'First', trigger_worker=False)
        entered, release = threading.Event(), threading.Event()
        outcomes, errors = [], []

        def slow(conv, text, **kwargs):
            if text == 'First':
                entered.set()
                if not release.wait(20):
                    raise RuntimeError('test timed out')
        with mocked_turns(on_generate=slow) as calls:
            thread = threading.Thread(target=self.run_worker, args=(outcomes, errors))
            thread.start()
            self.assertTrue(entered.wait(10))
            started = time.monotonic()
            second = queue_service.enqueue_message(self.conv, 'Second', trigger_worker=False)
            enqueue_latency = time.monotonic() - started
            self.assertFalse(queue_service.claim_and_process_next_conversation('competitor'))
            release.set()
            thread.join(30)
        self.assertFalse(thread.is_alive())
        self.assertEqual(errors, [])
        self.assertLess(enqueue_latency, 0.5, f'enqueue blocked for {enqueue_latency:.3f}s')
        print(f'\n[STG-13] same-conversation enqueue latency during blocked provider: {enqueue_latency * 1000:.1f} ms')
        self.assertEqual(calls, ['First', 'Second'])
        first.refresh_from_db(); second.refresh_from_db()
        self.assertEqual((first.status, second.status), ('completed', 'completed'))
        self.assertEqual((first.sequence_number, second.sequence_number), (1, 2))
        self.assertLess(first.assistant_message.created_at, second.assistant_message.created_at)

    @override_settings(QUEUE_LEASE_SECONDS=2, QUEUE_HEARTBEAT_SECONDS=0.3)
    def test_p03_heartbeat_renewal_is_independently_visible(self):
        item = queue_service.enqueue_message(self.conv, 'Heartbeat', trigger_worker=False)
        entered, release = threading.Event(), threading.Event()
        outcomes, errors = [], []

        def slow(conv, text, **kwargs):
            entered.set()
            release.wait(20)
        with mocked_turns(on_generate=slow):
            thread = threading.Thread(target=self.run_worker, args=(outcomes, errors))
            thread.start()
            self.assertTrue(entered.wait(10))
            first_seen = QueuedMessage.objects.get(pk=item.pk)
            time.sleep(3.0)  # longer than the 2 s lease: survives only through renewal
            later = QueuedMessage.objects.get(pk=item.pk)
            self.assertFalse(queue_service.claim_and_process_next_conversation('competitor'))
            release.set()
            thread.join(30)
        self.assertEqual(errors, [])
        self.assertGreater(later.lease_expires_at, first_seen.lease_expires_at)
        self.assertGreater(later.heartbeat_at, first_seen.heartbeat_at)
        item.refresh_from_db()
        self.assertEqual((item.status, item.fencing_generation), ('completed', 1))

    def test_p04_crashed_worker_leaves_no_writes_and_is_recovered(self):
        item = queue_service.enqueue_message(self.conv, 'Crash', trigger_worker=False)

        def crash(conv, text, **kwargs):
            raise SystemExit('simulated worker termination')
        with mocked_turns(on_generate=crash):
            with self.assertRaises(SystemExit):
                queue_service.claim_and_process_next_conversation('crashed')
        item.refresh_from_db()
        self.assertEqual(item.status, 'processing')  # lease still owned by the dead worker
        self.assertFalse(ConversationMessage.objects.filter(conversation=self.conv, role='assistant').exists())
        self.assertFalse(queue_service.claim_and_process_next_conversation('too-early'))
        expire(item.pk)
        with mocked_turns({'reply': 'Recovered', 'stage': 'discovery', 'context_state': {}}):
            self.assertTrue(queue_service.claim_and_process_next_conversation('replacement'))
        item.refresh_from_db()
        self.assertEqual((item.status, item.fencing_generation), ('completed', 2))
        self.assertEqual(ConversationMessage.objects.filter(conversation=self.conv, role='assistant').count(), 1)

    @override_settings(QUEUE_LEASE_SECONDS=1, QUEUE_HEARTBEAT_SECONDS=0)
    def test_p05_stalled_worker_loses_lease_and_cannot_commit(self):
        item = queue_service.enqueue_message(self.conv, 'Stalled', trigger_worker=False)
        entered, release = threading.Event(), threading.Event()
        outcomes, errors = [], []

        def stall(conv, text, **kwargs):
            if threading.current_thread().name == 'stalled-worker':
                entered.set()
                release.wait(20)

        def reply(conv, text, **kwargs):
            name = threading.current_thread().name
            return {'reply': f'Reply from {name}', 'stage': 'discovery', 'context_state': {}}
        with mocked_turns(reply, on_generate=stall, telemetry=[USAGE]):
            thread = threading.Thread(target=self.run_worker, args=(outcomes, errors, 'stalled'),
                                      name='stalled-worker')
            thread.start()
            self.assertTrue(entered.wait(10))
            time.sleep(1.5)  # lease expires (no heartbeat)
            self.assertTrue(queue_service.claim_and_process_next_conversation('replacement'))
            release.set()
            thread.join(30)
        self.assertEqual(errors, [])
        item.refresh_from_db()
        self.assertEqual((item.status, item.fencing_generation), ('completed', 2))
        replies = list(ConversationMessage.objects.filter(conversation=self.conv, role='assistant')
                       .values_list('content', flat=True))
        self.assertEqual(replies, ['Reply from MainThread'])
        # Both executions consumed provider work; both are accounted for.
        self.assertEqual(ApiUsageLog.objects.filter(model_or_service='synthetic-model').count(), 2)

    def _close_session_during_generation(self, on_persist=None, result=None, fail_generation=False):
        item = queue_service.enqueue_message(self.conv, 'Close during generation', trigger_worker=False)
        item.max_retries = 2
        item.save(update_fields=['max_retries'])
        entered, release = threading.Event(), threading.Event()
        outcomes, errors = [], []

        def slow(conv, text, **kwargs):
            if not entered.is_set():
                entered.set()
                release.wait(20)
            if fail_generation:
                raise RuntimeError('synthetic provider failure')
        with mocked_turns(result, on_generate=slow, on_persist=on_persist), patch('time.sleep'):
            thread = threading.Thread(target=self.run_worker, args=(outcomes, errors))
            thread.start()
            self.assertTrue(entered.wait(10))
            VisitorSession.objects.filter(pk=self.conv.session_id).update(
                is_active=False, is_kiosk_cleared=True, ended_at=Now())
            release.set()
            thread.join(30)
        self.assertFalse(thread.is_alive())
        self.assertEqual(errors, [])
        item.refresh_from_db()
        return item

    def test_p06_session_closed_during_generation_commits_nothing(self):
        from apps.consultations.models import ConsultationState

        def business_write(conv, text):
            ConsultationState.objects.create(conversation=conv, current_focus='stale')
        item = self._close_session_during_generation(on_persist=business_write)
        self.assertEqual(item.status, 'cancelled')
        self.assertFalse(ConsultationState.objects.filter(conversation=self.conv).exists())
        self.assertFalse(ConversationMessage.objects.filter(conversation=self.conv, role='assistant').exists())

    def test_p07_failed_provider_after_closure_writes_no_fallback(self):
        item = self._close_session_during_generation(fail_generation=True)
        self.assertEqual(item.status, 'cancelled')
        self.assertFalse(ConversationMessage.objects.filter(conversation=self.conv, role='assistant').exists())


class PostgreSQLCoordinationLockTests(TransactionTestCase):
    """STG-08: independent visitor-context writers wait for the commit's lock."""

    def test_consent_writer_blocks_on_commit_coordination_lock(self):
        if connection.vendor != 'postgresql':
            self.skipTest('Requires PostgreSQL row locks')
        from django.db import transaction
        from apps.visitors.coordination import lock_visitor_context
        from apps.visitors.models import VisitorConsent
        from apps.visitors.privacy import record_consent_change
        visitor = Visitor.objects.create(full_name='Coordination', company_name='Example')
        done = threading.Event()

        def writer():
            close_old_connections()
            try:
                record_consent_change(visitor=visitor, consent_type='email_summary', is_granted=True,
                                      consent_source='test')
                done.set()
            finally:
                connections.close_all()
        with transaction.atomic():
            lock_visitor_context(visitor.pk)  # what a turn commit holds from re-snapshot to commit
            thread = threading.Thread(target=writer)
            thread.start()
            self.assertFalse(done.wait(1.0))  # the writer is waiting on the protocol lock
            self.assertFalse(VisitorConsent.objects.filter(visitor=visitor).exists())
        thread.join(10)
        self.assertTrue(done.is_set())
        self.assertTrue(VisitorConsent.objects.filter(visitor=visitor).exists())


@override_settings(QUEUE_EXECUTION_MODE='leased')
class LeasedModeEquivalenceTests(TestCase):
    """Leased-mode coverage for guarantees whose legacy tests are pinned to 'locked'."""

    def setUp(self):
        from rest_framework.test import APIClient
        self.api = APIClient()
        self.visitor = Visitor.objects.create(full_name='Equivalence', company_name='Example')
        self.session = VisitorSession.objects.create(visitor=self.visitor)
        self.conv = Conversation.objects.create(visitor=self.visitor, session=self.session)

    def test_e01_independent_conversations(self):
        conv2 = Conversation.objects.create(visitor=self.visitor, session=self.session)
        first = queue_service.enqueue_message(self.conv, 'Conv 1 Turn', trigger_worker=False)
        second = queue_service.enqueue_message(conv2, 'Conv 2 Turn', trigger_worker=False)
        with mocked_turns(lambda conv, text, **kw: {'reply': f'Processed {conv.id}: {text}', 'stage': 'solution'}):
            queue_service.process_conversation_queue(str(self.conv.id))
            queue_service.process_conversation_queue(str(conv2.id))
        first.refresh_from_db(); second.refresh_from_db()
        self.assertEqual(first.assistant_message.content, f'Processed {self.conv.id}: Conv 1 Turn')
        self.assertEqual(second.assistant_message.content, f'Processed {conv2.id}: Conv 2 Turn')

    def test_e02_background_worker_recovers_stale_lease(self):
        from django.core.management import call_command
        from apps.staff.models import QueueWorkerHeartbeat
        item = QueuedMessage.objects.create(
            conversation=self.conv, visitor=self.visitor, content='Hello worker', sequence_number=1,
            status='processing', worker_id='crashed-worker-1', lease_token='dead', fencing_generation=4)
        expire(item.pk)
        with mocked_turns({'reply': 'Processed by worker', 'stage': 'discovery', 'context_state': {}}) as calls:
            call_command('run_background_worker', '--once')
        self.assertEqual(calls, ['Hello worker'])
        item.refresh_from_db()
        self.assertEqual((item.status, item.fencing_generation), ('completed', 5))
        self.assertEqual(item.assistant_message.content, 'Processed by worker')
        self.assertGreaterEqual(QueueWorkerHeartbeat.objects.count(), 1)

    def test_e03_regeneration_in_place_and_guards_via_api(self):
        greeting = ConversationMessage.objects.create(conversation=self.conv, role='assistant',
                                                      content='Welcome.', metadata={'sequence_number': 1})
        user_msg = ConversationMessage.objects.create(conversation=self.conv, role='user',
                                                      content='How can we automate dispatch?',
                                                      metadata={'sequence_number': 2})
        answer = ConversationMessage.objects.create(conversation=self.conv, role='assistant', content='Original',
            metadata={'sequence_number': 2, 'user_message_id': str(user_msg.id), 'feedback': 'not_helpful'})
        url = f'/api/v1/conversations/{self.conv.id}/messages/{{}}/regenerate/'
        token = {'HTTP_X_SESSION_TOKEN': str(self.session.session_token)}
        self.assertEqual(self.api.post(url.format(greeting.id), format='json', **token).status_code, 400)
        self.assertEqual(self.api.post(url.format(answer.id), format='json').status_code, 403)
        busy = queue_service.enqueue_message(self.conv, 'In flight', trigger_worker=False)
        self.assertEqual(self.api.post(url.format(answer.id), format='json', **token).status_code, 409)
        busy.status = 'completed'; busy.save(update_fields=['status'])
        with mocked_turns({'reply': 'Regenerated answer', 'stage': 'recommendation', 'context_state': {}}) as calls:
            response = self.api.post(url.format(answer.id), format='json', **token)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(calls, ['How can we automate dispatch?'])
        data = response.json()
        self.assertEqual((data['id'], data['content'], data['regenerate_count']),
                         (str(answer.id), 'Regenerated answer', 1))
        self.assertIsNone(data['feedback'])
        self.assertEqual(self.conv.messages.filter(role='user').count(), 2)  # incl. the in-flight one

    def _real_provider(self, outcome):
        return patch.object(ai_orchestrator, '_generate_provider_response', side_effect=outcome), \
            patch.object(ai_orchestrator, 'client', object())

    def test_e04_provider_failure_records_error_turn_and_usage_without_business_writes(self):
        from apps.consultations.models import IntentClassificationRecord
        item = queue_service.enqueue_message(self.conv, 'Provider will fail', trigger_worker=False)
        failure = (None, 'synthetic outage', [dict(USAGE, status_code=500, is_error=True, error_message='x')])
        a, b = self._real_provider(lambda *args, **kw: failure)
        with a, b:
            queue_service.process_conversation_queue(str(self.conv.id))
        item.refresh_from_db()
        self.assertEqual(item.status, 'failed')
        self.assertTrue(item.assistant_message.metadata['can_retry'])
        self.assertFalse(IntentClassificationRecord.objects.filter(conversation=self.conv).exists())
        self.assertEqual(ApiUsageLog.objects.filter(is_error=True).count(), 1)

    def test_e05_required_audit_failure_rolls_back_turn_and_falls_back(self):
        from apps.consultations.models import ConsultationState, IntentClassificationRecord
        from apps.core.models import ActivityAuditLog
        item = queue_service.enqueue_message(self.conv, 'Audit will fail', trigger_worker=False)
        item.max_retries = 2; item.save(update_fields=['max_retries'])
        ok = ({'reply': 'A synthetic answer.', 'stage': 'discovery', 'context_state': {}, 'quick_replies': []},
              None, [USAGE])
        a, b = self._real_provider(lambda *args, **kw: ok)
        with a, b, patch.object(ActivityAuditLog.objects, 'create', side_effect=RuntimeError('audit down')), \
                patch('time.sleep'):
            queue_service.process_conversation_queue(str(self.conv.id))
        item.refresh_from_db()
        self.assertEqual((item.status, item.retry_count), ('failed', 2))
        self.assertTrue(item.assistant_message.metadata['is_fallback'])
        self.assertFalse(IntentClassificationRecord.objects.filter(conversation=self.conv).exists())
        self.assertFalse(ConsultationState.objects.filter(conversation=self.conv).exists())
        self.assertEqual(ApiUsageLog.objects.filter(model_or_service='synthetic-model').count(), 2)

    def test_e06_message_withdrawn_during_generation_is_cancelled(self):
        item = queue_service.enqueue_message(self.conv, 'Withdrawn', trigger_worker=False)

        def withdraw(*args, **kw):
            ConversationMessage.objects.filter(pk=item.user_message_id).update(is_active=False)
            return ({'reply': 'Late answer', 'stage': 'discovery', 'context_state': {}}, None, [USAGE])
        a, b = self._real_provider(withdraw)
        with a, b:
            queue_service.process_conversation_queue(str(self.conv.id))
        item.refresh_from_db()
        self.assertEqual(item.status, 'cancelled')
        self.assertFalse(ConversationMessage.objects.filter(conversation=self.conv, role='assistant').exists())
        self.assertEqual(ApiUsageLog.objects.count(), 1)  # the provider work is still accounted for

    def test_e07_consultation_recommendation_audit_and_assistant_commit_together(self):
        from apps.consultations.models import ConsultationState, IntentClassificationRecord
        from apps.core.models import ActivityAuditLog
        item = queue_service.enqueue_message(self.conv, 'Our warehouse picking is slow', trigger_worker=False)
        ok = ({'reply': 'A practical warehouse answer.', 'stage': 'discovery',
               'context_state': {'current_focus': 'Picking'}, 'quick_replies': ['More'],
               'roadmap': {'phases': [{'name': 'Assess'}]}}, None, [USAGE])
        a, b = self._real_provider(lambda *args, **kw: ok)
        with a, b:
            queue_service.process_conversation_queue(str(self.conv.id))
        item.refresh_from_db()
        self.assertEqual(item.status, 'completed')
        self.assertEqual(item.assistant_message.metadata['context_state']['current_focus'], 'Picking')
        state = ConsultationState.objects.get(conversation=self.conv)
        self.assertEqual(state.implementation_roadmap, [{'name': 'Assess'}])
        self.assertEqual(IntentClassificationRecord.objects.get(conversation=self.conv).message_id,
                         str(item.user_message_id))
        self.assertTrue(ActivityAuditLog.objects.filter(action='intent_classified').exists())
