import threading
from unittest.mock import patch
from django.db import connection, close_old_connections
from django.test import TransactionTestCase, override_settings
from django.utils import timezone
from apps.consultations.models import ConsultationState
from apps.conversations.models import Conversation, ConversationMessage
from apps.conversations.queue_service import queue_service
from apps.sessions_app.models import VisitorSession
from apps.visitors.models import Visitor


class SessionClosureRaceTests(TransactionTestCase):
    @override_settings(QUEUE_EXECUTION_MODE='locked')  # legacy rollback-mode coverage
    def test_closed_session_cannot_commit_generated_business_state(self):
        if connection.vendor != 'postgresql':
            self.skipTest('Requires PostgreSQL independent row locks')
        visitor = Visitor.objects.create(full_name='Example')
        session = VisitorSession.objects.create(visitor=visitor)
        conversation = Conversation.objects.create(visitor=visitor, session=session)
        item = queue_service.enqueue_message(conversation, 'Question', trigger_worker=False)
        entered, release = threading.Event(), threading.Event()
        errors = []
        def provider(conv, text, **kwargs):
            entered.set()
            if not release.wait(10):
                raise RuntimeError('test timeout')
            ConsultationState.objects.create(conversation=conv, current_focus='stale')
            return {'reply': 'Stale answer', 'stage': 'discovery', 'context_state': {}, 'quick_replies': []}
        def worker():
            close_old_connections()
            try:
                queue_service.process_conversation_queue(str(conversation.id))
            except Exception as exc:
                errors.append(exc)
            finally:
                close_old_connections()
        with patch('apps.conversations.queue_service.ai_orchestrator.process_turn', side_effect=provider):
            thread = threading.Thread(target=worker)
            thread.start()
            try:
                self.assertTrue(entered.wait(10))
                VisitorSession.objects.filter(pk=session.pk).update(is_active=False, is_kiosk_cleared=True, ended_at=timezone.now())
            finally:
                release.set(); thread.join(20)
        self.assertFalse(thread.is_alive())
        self.assertEqual(errors, [])
        item.refresh_from_db()
        self.assertEqual(item.status, 'cancelled')
        self.assertFalse(ConsultationState.objects.filter(conversation=conversation).exists())
        self.assertFalse(ConversationMessage.objects.filter(conversation=conversation, role='assistant').exists())

    def test_real_orchestrator_does_not_commit_after_session_closes(self):
        if connection.vendor != 'postgresql':
            self.skipTest('Requires PostgreSQL independent row locks')
        from apps.ai.service import ai_orchestrator
        from apps.consultations.models import IntentClassificationRecord, ExtractedBusinessField
        from apps.visitors.models import VisitorIdentity, VisitorConsent
        visitor = Visitor.objects.create(full_name='Example')
        session = VisitorSession.objects.create(visitor=visitor)
        conversation = Conversation.objects.create(visitor=visitor, session=session)
        item = queue_service.enqueue_message(conversation, 'Our factory has 150 employees using Excel. Contact test@example.org', trigger_worker=False)
        entered, release = threading.Event(), threading.Event()
        errors = []
        def provider(*args):
            entered.set()
            if not release.wait(10):
                raise RuntimeError('test timeout')
            return ({'reply': 'A useful practical answer for factory operations.', 'stage': 'discovery',
                     'context_state': {}, 'quick_replies': []}, None, [])
        def worker():
            close_old_connections()
            try:
                queue_service.process_conversation_queue(str(conversation.id))
            except Exception as exc:
                errors.append(exc)
            finally:
                close_old_connections()
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', side_effect=provider):
            thread = threading.Thread(target=worker); thread.start()
            try:
                self.assertTrue(entered.wait(10))
                VisitorSession.objects.filter(pk=session.pk).update(is_active=False, is_kiosk_cleared=True, ended_at=timezone.now())
            finally:
                release.set(); thread.join(20)
        self.assertFalse(thread.is_alive())
        self.assertEqual(errors, [])
        item.refresh_from_db()
        self.assertEqual(item.status, 'cancelled')
        self.assertFalse(ConsultationState.objects.filter(conversation=conversation).exists())
        self.assertFalse(IntentClassificationRecord.objects.filter(conversation=conversation).exists())
        self.assertFalse(ExtractedBusinessField.objects.filter(conversation=conversation).exists())
        self.assertFalse(VisitorIdentity.objects.filter(visitor=visitor).exists())
        self.assertFalse(VisitorConsent.objects.filter(visitor=visitor).exists())
        self.assertFalse(ConversationMessage.objects.filter(conversation=conversation, role='assistant').exists())

    @override_settings(QUEUE_EXECUTION_MODE='locked')  # legacy rollback-mode coverage
    def test_failed_provider_does_not_write_fallback_after_closure(self):
        if connection.vendor != 'postgresql':
            self.skipTest('Requires PostgreSQL independent row locks')
        visitor = Visitor.objects.create(full_name='Example')
        session = VisitorSession.objects.create(visitor=visitor)
        conversation = Conversation.objects.create(visitor=visitor, session=session)
        item = queue_service.enqueue_message(conversation, 'Question', trigger_worker=False)
        item.max_retries = 1; item.save(update_fields=['max_retries'])
        entered, release = threading.Event(), threading.Event()
        errors = []
        def provider(conv, text, **kwargs):
            entered.set()
            if not release.wait(10):
                raise RuntimeError('test timeout')
            raise RuntimeError('simulated provider failure')
        def worker():
            close_old_connections()
            try:
                queue_service.process_conversation_queue(str(conversation.id))
            except Exception as exc:
                errors.append(exc)
            finally:
                close_old_connections()
        with patch('apps.conversations.queue_service.ai_orchestrator.process_turn', side_effect=provider):
            thread = threading.Thread(target=worker); thread.start()
            try:
                self.assertTrue(entered.wait(10))
                VisitorSession.objects.filter(pk=session.pk).update(is_active=False, is_kiosk_cleared=True, ended_at=timezone.now())
            finally:
                release.set(); thread.join(20)
        self.assertFalse(thread.is_alive())
        self.assertEqual(errors, [])
        item.refresh_from_db()
        self.assertEqual(item.status, 'cancelled')
        self.assertFalse(ConversationMessage.objects.filter(conversation=conversation, role='assistant').exists())
