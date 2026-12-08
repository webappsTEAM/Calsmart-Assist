import threading
import time
import uuid
from datetime import timedelta
from unittest.mock import patch
from django.db import connection, close_old_connections
from django.test import TransactionTestCase, override_settings
from django.utils import timezone
from apps.visitors.models import Visitor
from apps.sessions_app.models import VisitorSession
from apps.conversations.models import Conversation, ConversationMessage
from apps.conversations.queue_service import queue_service


@override_settings(QUEUE_EXECUTION_MODE='locked')  # legacy rollback-mode coverage
class PostgreSQLQueueOwnershipTests(TransactionTestCase):
    def setUp(self):
        if connection.vendor != 'postgresql':
            self.skipTest('Requires PostgreSQL row locks')
        visitor = Visitor.objects.create(full_name='Queue test', company_name='Example')
        session = VisitorSession.objects.create(visitor=visitor, session_token=uuid.uuid4())
        self.conv = Conversation.objects.create(visitor=visitor, session=session)

    def test_competing_workers_serialize_turns_and_preserve_order(self):
        first = queue_service.enqueue_message(self.conv, 'First', trigger_worker=False)
        second = queue_service.enqueue_message(self.conv, 'Second', trigger_worker=False)
        entered, release = threading.Event(), threading.Event()
        observed, outcomes = [], []
        def provider(conv, text, **kwargs):
            observed.append(text)
            if text == 'First':
                entered.set()
                if not release.wait(10):
                    raise RuntimeError('test timed out')
            return {'reply': 'Reply ' + text, 'stage': 'discovery', 'context_state': {}, 'quick_replies': []}
        def worker():
            close_old_connections()
            try:
                outcomes.append(queue_service.claim_and_process_next_conversation('worker'))
            finally:
                close_old_connections()
        with patch('apps.conversations.queue_service.ai_orchestrator.process_turn', side_effect=provider):
            thread = threading.Thread(target=worker)
            thread.start()
            self.assertTrue(entered.wait(10))
            self.assertFalse(queue_service.claim_and_process_next_conversation('competitor'))
            release.set()
            thread.join(20)
        self.assertFalse(thread.is_alive())
        self.assertEqual(outcomes, [True])
        self.assertEqual(observed, ['First', 'Second'])
        first.refresh_from_db(); second.refresh_from_db()
        self.assertEqual((first.status, second.status), ('completed', 'completed'))
        self.assertNotEqual(first.assistant_message_id, second.assistant_message_id)
        self.assertEqual(ConversationMessage.objects.filter(conversation=self.conv, role='assistant').count(), 2)

    def test_expired_and_orphaned_processing_rows_are_recovered(self):
        item = queue_service.enqueue_message(self.conv, 'Recovered', trigger_worker=False)
        for expiry in (timezone.now() - timedelta(seconds=1), None):
            item.status = 'processing'; item.worker_id = 'dead'; item.lease_expires_at = expiry
            item.save(update_fields=['status', 'worker_id', 'lease_expires_at'])
            with patch('apps.conversations.queue_service.ai_orchestrator.process_turn', return_value={
                'reply': 'Recovered reply', 'stage': 'discovery', 'context_state': {}, 'quick_replies': []
            }):
                self.assertTrue(queue_service.claim_and_process_next_conversation('replacement'))
            item.refresh_from_db()
            self.assertEqual(item.status, 'completed')
            item.status = 'queued'; item.save(update_fields=['status'])
        self.assertEqual(ConversationMessage.objects.filter(conversation=self.conv, role='assistant').count(), 1)

    def test_crashed_worker_rolls_back_orchestrator_writes_before_recovery(self):
        item = queue_service.enqueue_message(self.conv, 'Crash', trigger_worker=False)
        def crash(conv, text, **kwargs):
            ConversationMessage.objects.create(conversation=conv, role='assistant', content='Uncommitted')
            raise SystemExit('simulated worker termination')
        with patch('apps.conversations.queue_service.ai_orchestrator.process_turn', side_effect=crash):
            with self.assertRaises(SystemExit):
                queue_service.claim_and_process_next_conversation('crashed')
        item.refresh_from_db()
        self.assertEqual(item.status, 'queued')
        self.assertFalse(ConversationMessage.objects.filter(conversation=self.conv, role='assistant').exists())
        with patch('apps.conversations.queue_service.ai_orchestrator.process_turn', return_value={
            'reply': 'Recovered', 'stage': 'discovery', 'context_state': {}, 'quick_replies': []
        }):
            self.assertTrue(queue_service.claim_and_process_next_conversation('replacement'))
        item.refresh_from_db()
        self.assertEqual(item.status, 'completed')
        self.assertEqual(ConversationMessage.objects.filter(conversation=self.conv, role='assistant').count(), 1)

    def test_stalled_transaction_loses_ownership_and_cannot_commit(self):
        item = queue_service.enqueue_message(self.conv, 'Stalled', trigger_worker=False)
        errors = []
        def stalled(conv, text, **kwargs):
            ConversationMessage.objects.create(conversation=conv, role='assistant', content='Uncommitted')
            time.sleep(2)
            ConversationMessage.objects.create(conversation=conv, role='assistant', content='Stale')
            return {'reply': 'Must not persist'}
        def worker():
            close_old_connections()
            try:
                with self.settings(QUEUE_DB_IDLE_TIMEOUT_SECONDS=1):
                    queue_service.claim_and_process_next_conversation('stalled')
            except Exception as exc:
                errors.append(exc)
            finally:
                close_old_connections()
        with patch('apps.conversations.queue_service.ai_orchestrator.process_turn', side_effect=stalled):
            thread = threading.Thread(target=worker)
            thread.start(); thread.join(15)
        self.assertFalse(thread.is_alive())
        self.assertTrue(errors)
        item.refresh_from_db()
        self.assertEqual(item.status, 'queued')
        self.assertFalse(ConversationMessage.objects.filter(conversation=self.conv, role='assistant').exists())
