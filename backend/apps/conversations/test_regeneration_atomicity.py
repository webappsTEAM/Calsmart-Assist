from unittest.mock import patch
from django.test import TestCase
from apps.ai.service import ai_orchestrator
from apps.consultations.models import ConsultationState, IntentClassificationRecord, ExtractedBusinessField
from apps.conversations.models import Conversation, ConversationMessage
from apps.conversations.queue_service import queue_service
from apps.sessions_app.models import VisitorSession
from apps.visitors.models import Visitor, VisitorIdentity


class RegenerationAtomicityTests(TestCase):
    def test_failure_after_orchestration_rolls_back_business_state(self):
        visitor = Visitor.objects.create(full_name='Example', company_name='Example')
        session = VisitorSession.objects.create(visitor=visitor)
        conversation = Conversation.objects.create(visitor=visitor, session=session)
        question = ConversationMessage.objects.create(conversation=conversation, role='user',
                     content='Our factory has 150 employees using Excel contact test@example.org')
        target = ConversationMessage.objects.create(conversation=conversation, role='assistant',
                     content='Original answer', metadata={'user_message_id': str(question.id), 'feedback': 'positive'})
        with patch.object(ai_orchestrator, 'client', None), \
             patch.object(queue_service, '_apply_ai_turn_state_and_metadata', side_effect=RuntimeError('injected metadata failure')):
            _, _, status = queue_service.regenerate_assistant_message(conversation, target)
        self.assertEqual(status, 503)
        target.refresh_from_db()
        self.assertEqual(target.content, 'Original answer')
        self.assertEqual(target.metadata['feedback'], 'positive')
        self.assertFalse(ConsultationState.objects.filter(conversation=conversation).exists())
        self.assertFalse(IntentClassificationRecord.objects.filter(conversation=conversation).exists())
        self.assertFalse(ExtractedBusinessField.objects.filter(conversation=conversation).exists())
        self.assertFalse(VisitorIdentity.objects.filter(visitor=visitor).exists())

    def test_failure_after_target_save_restores_response_and_business_state(self):
        visitor = Visitor.objects.create(full_name='Example', company_name='Example')
        session = VisitorSession.objects.create(visitor=visitor)
        conversation = Conversation.objects.create(visitor=visitor, session=session)
        question = ConversationMessage.objects.create(conversation=conversation, role='user', content='Our factory needs a workflow')
        target = ConversationMessage.objects.create(conversation=conversation, role='assistant', content='Original',
                                                    metadata={'user_message_id': str(question.id)})
        original_save = ConversationMessage.save
        def fail_after_save(message, *args, **kwargs):
            result = original_save(message, *args, **kwargs)
            if message.pk == target.pk:
                raise RuntimeError('injected target-save failure')
            return result
        with patch.object(ai_orchestrator, 'client', None), patch.object(ConversationMessage, 'save', new=fail_after_save):
            _, _, status = queue_service.regenerate_assistant_message(conversation, target)
        self.assertEqual(status, 503)
        target.refresh_from_db()
        self.assertEqual(target.content, 'Original')
        self.assertEqual(target.metadata, {'user_message_id': str(question.id)})
        self.assertFalse(ConsultationState.objects.filter(conversation=conversation).exists())
        self.assertFalse(IntentClassificationRecord.objects.filter(conversation=conversation).exists())

    def test_foreign_target_is_rejected_under_conversation_lock(self):
        visitor = Visitor.objects.create(full_name='Example')
        session = VisitorSession.objects.create(visitor=visitor)
        first = Conversation.objects.create(visitor=visitor, session=session)
        second = Conversation.objects.create(visitor=visitor, session=session)
        target = ConversationMessage.objects.create(conversation=second, role='assistant', content='Other')
        _, _, status = queue_service.regenerate_assistant_message(first, target)
        self.assertEqual(status, 404)
        target.refresh_from_db()
        self.assertEqual(target.content, 'Other')
