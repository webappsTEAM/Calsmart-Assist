from unittest.mock import patch
from django.test import TestCase
from apps.consultations.models import ConsultationState
from apps.conversations.models import Conversation, ConversationMessage, QueuedMessage
from apps.conversations.queue_service import queue_service
from apps.sessions_app.models import VisitorSession
from apps.visitors.models import Visitor


class QueueAtomicAttemptAcceptanceTests(TestCase):
    def setUp(self):
        visitor = Visitor.objects.create(full_name='Example', company_name='Example')
        session = VisitorSession.objects.create(visitor=visitor)
        self.conversation = Conversation.objects.create(visitor=visitor, session=session)
        self.item = queue_service.enqueue_message(self.conversation, 'A business question', trigger_worker=False)
        self.item.max_retries = 1
        self.item.save(update_fields=['max_retries'])

    def _orchestrator(self, conversation, text, **kwargs):
        ConsultationState.objects.create(conversation=conversation, current_focus='uncommitted')
        return {'reply': 'Generated response', 'stage': 'discovery', 'context_state': {}, 'quick_replies': []}

    def test_failure_after_business_writes_rolls_them_back(self):
        with patch('apps.conversations.queue_service.ai_orchestrator.process_turn', side_effect=self._orchestrator), \
             patch.object(queue_service, '_apply_ai_turn_state_and_metadata', side_effect=RuntimeError('injected metadata failure')):
            queue_service.process_conversation_queue(str(self.conversation.id))
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, 'failed')
        self.assertFalse(ConsultationState.objects.filter(conversation=self.conversation).exists())
        self.assertFalse(ConversationMessage.objects.filter(conversation=self.conversation, content='Generated response').exists())

    def test_failure_after_assistant_creation_rolls_back_complete_attempt(self):
        original_save = QueuedMessage.save
        def fail_completion(item, *args, **kwargs):
            if item.pk == self.item.pk and item.status == 'completed':
                raise RuntimeError('injected completion failure')
            return original_save(item, *args, **kwargs)
        with patch('apps.conversations.queue_service.ai_orchestrator.process_turn', side_effect=self._orchestrator), \
             patch.object(QueuedMessage, 'save', new=fail_completion):
            queue_service.process_conversation_queue(str(self.conversation.id))
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, 'failed')
        self.assertFalse(ConsultationState.objects.filter(conversation=self.conversation).exists())
        self.assertFalse(ConversationMessage.objects.filter(conversation=self.conversation, content='Generated response').exists())

    def test_real_orchestrator_changes_roll_back_when_completion_fails(self):
        from apps.ai.service import ai_orchestrator
        from apps.consultations.models import ExtractedBusinessField, IntentClassificationRecord
        from apps.core.models import ActivityAuditLog
        from apps.visitors.models import VisitorConsent, VisitorIdentity
        text = 'Our factory has 150 employees using Excel contact test@example.org'
        self.item.content = text; self.item.save(update_fields=['content'])
        self.item.user_message.content = text; self.item.user_message.save(update_fields=['content'])
        original_save = QueuedMessage.save
        def fail_completion(item, *args, **kwargs):
            if item.pk == self.item.pk and item.status == 'completed':
                raise RuntimeError('injected completion failure')
            return original_save(item, *args, **kwargs)
        with patch.object(ai_orchestrator, 'client', None), patch.object(QueuedMessage, 'save', new=fail_completion):
            queue_service.process_conversation_queue(str(self.conversation.id))
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, 'failed')
        self.assertFalse(ConsultationState.objects.filter(conversation=self.conversation).exists())
        self.assertFalse(IntentClassificationRecord.objects.filter(conversation=self.conversation).exists())
        self.assertFalse(ExtractedBusinessField.objects.filter(conversation=self.conversation).exists())
        self.assertFalse(VisitorIdentity.objects.filter(visitor=self.conversation.visitor).exists())
        self.assertFalse(VisitorConsent.objects.filter(visitor=self.conversation.visitor).exists())
        self.assertFalse(ActivityAuditLog.objects.filter(resource_id=str(self.conversation.id)).exists())
        self.assertEqual(ConversationMessage.objects.filter(conversation=self.conversation, role='assistant').count(), 1)
        self.assertTrue(self.item.assistant_message.metadata.get('is_fallback'))
