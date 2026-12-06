from types import SimpleNamespace
from unittest.mock import Mock, patch
from django.test import SimpleTestCase, TestCase
from apps.ai.service import ai_orchestrator


class ProviderBoundaryTests(SimpleTestCase):
    def test_context_values_are_built_without_database_access(self):
        state = SimpleNamespace(facts=[], business_domain='general', primary_problem='', proposed_solution='',
                                functional_modules=[], discovered_industry='', current_focus='', known_so_far='',
                                still_to_clarify='', implementation_roadmap=[], active_roadmap_phase=None)
        visitor = SimpleNamespace(industry='Manufacturing')
        context, domains, facts = ai_orchestrator._build_turn_context(state, visitor)
        self.assertEqual(context['industry'], 'Manufacturing')
        self.assertEqual(context['current_focus'], 'General Inquiry')
        self.assertEqual(domains, {})
        self.assertEqual(facts, [])

    def test_provider_returns_telemetry_without_database_access(self):
        response = SimpleNamespace(text='{"reply":"A useful answer"}',
                                   usage_metadata=SimpleNamespace(prompt_token_count=4, candidates_token_count=3, total_token_count=7))
        client = SimpleNamespace(models=SimpleNamespace(generate_content=Mock(return_value=response)))
        with patch.object(ai_orchestrator, 'client', client), \
             patch('apps.ai.service.ResponseQualityValidator.detect_severe_quality_issue', return_value=None):
            result, error, events = ai_orchestrator._generate_provider_response(
                ['prompt'], 'system', 'question', {}, {}, 'question', 1)
        self.assertEqual(result['reply'], 'A useful answer')
        self.assertIsNone(error)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]['tokens_consumed'], 7)
        self.assertFalse(events[0]['is_error'])

    def test_provider_errors_return_proposals_without_database_access(self):
        client = SimpleNamespace(models=SimpleNamespace(generate_content=Mock(side_effect=TimeoutError('simulated'))))
        with patch.object(ai_orchestrator, 'client', client):
            result, error, events = ai_orchestrator._generate_provider_response(
                ['prompt'], 'system', 'question', {}, {}, 'question', 1)
        self.assertIsNone(result)
        self.assertIn('simulated', error)
        self.assertTrue(events)
        self.assertTrue(all(event['is_error'] for event in events))


class ProviderTelemetryTests(TestCase):
    def test_required_intent_audit_failure_rolls_back_classification(self):
        from apps.consultations.models import ConsultationState, IntentClassificationRecord
        from apps.conversations.models import Conversation, ConversationMessage
        from apps.sessions_app.models import VisitorSession
        from apps.visitors.models import Visitor
        visitor = Visitor.objects.create(full_name='Test visitor', company_name='Example')
        session = VisitorSession.objects.create(visitor=visitor)
        conversation = Conversation.objects.create(visitor=visitor, session=session)
        message = 'We need help with factory operations'
        ConversationMessage.objects.create(conversation=conversation, role='user', content=message)
        with patch.object(ai_orchestrator, 'client', None), \
             patch('apps.core.models.ActivityAuditLog.objects.create', side_effect=RuntimeError('audit failed')):
            with self.assertRaisesRegex(RuntimeError, 'audit failed'):
                ai_orchestrator.process_turn(conversation, message)
        self.assertFalse(IntentClassificationRecord.objects.filter(conversation=conversation).exists())
        self.assertFalse(ConsultationState.objects.filter(conversation=conversation).exists())
    def test_telemetry_proposals_preserve_usage_counts(self):
        from apps.staff.models import ApiLimitConfig, ApiUsageLog
        config = ApiLimitConfig.objects.create(provider='gemini', used_requests=0)
        events = [
            {'provider': 'gemini', 'model_or_service': 'model', 'status_code': 200, 'is_error': False, 'tokens_consumed': 7},
            {'provider': 'gemini', 'model_or_service': 'model', 'status_code': 429, 'is_error': True, 'is_rate_limited': True},
        ]
        ai_orchestrator._persist_provider_telemetry(events)
        config.refresh_from_db()
        self.assertEqual(config.used_requests, 1)
        self.assertEqual(ApiUsageLog.objects.filter(provider='gemini').count(), 2)

    def test_failed_provider_does_not_create_consultation_or_intent_records(self):
        from apps.consultations.models import ConsultationState, IntentClassificationRecord
        from apps.conversations.models import Conversation, ConversationMessage
        from apps.core.models import ActivityAuditLog
        from apps.sessions_app.models import VisitorSession
        from apps.visitors.models import Visitor

        visitor = Visitor.objects.create(full_name='Test visitor', company_name='Example')
        session = VisitorSession.objects.create(visitor=visitor)
        conversation = Conversation.objects.create(visitor=visitor, session=session)
        message = 'We need help with factory operations'
        ConversationMessage.objects.create(conversation=conversation, role='user', content=message)
        original_category = visitor.visitor_category
        original_intent = visitor.business_intent
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', return_value=(None, 'offline test', [])):
            result = ai_orchestrator.process_turn(conversation, message)
        visitor.refresh_from_db()
        conversation.refresh_from_db()
        self.assertTrue(result['is_error'])
        self.assertFalse(ConsultationState.objects.filter(conversation=conversation).exists())
        self.assertFalse(IntentClassificationRecord.objects.filter(conversation=conversation).exists())
        self.assertFalse(ActivityAuditLog.objects.filter(resource_id=str(conversation.id), action='intent_classified').exists())
        self.assertEqual(visitor.visitor_category, original_category)
        self.assertEqual(visitor.business_intent, original_intent)

    def test_post_generation_failure_rolls_back_classification(self):
        from apps.consultations.models import ConsultationState, IntentClassificationRecord
        from apps.conversations.models import Conversation, ConversationMessage
        from apps.core.models import ActivityAuditLog
        from apps.sessions_app.models import VisitorSession
        from apps.visitors.models import Visitor

        visitor = Visitor.objects.create(full_name='Test visitor', company_name='Example')
        session = VisitorSession.objects.create(visitor=visitor)
        conversation = Conversation.objects.create(visitor=visitor, session=session)
        message = 'We need help with factory operations'
        ConversationMessage.objects.create(conversation=conversation, role='user', content=message)
        original_intent = visitor.business_intent
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', return_value=({'reply': 'Test reply'}, None, [])), \
             patch.object(ai_orchestrator, '_persist_generated_turn', side_effect=RuntimeError('injected failure')):
            with self.assertRaisesRegex(RuntimeError, 'injected failure'):
                ai_orchestrator.process_turn(conversation, message)
        visitor.refresh_from_db()
        self.assertEqual(visitor.business_intent, original_intent)
        self.assertFalse(ConsultationState.objects.filter(conversation=conversation).exists())
        self.assertFalse(IntentClassificationRecord.objects.filter(conversation=conversation).exists())
        self.assertFalse(ActivityAuditLog.objects.filter(resource_id=str(conversation.id), action='intent_classified').exists())

    def test_direct_caller_failure_does_not_persist_user_message(self):
        from apps.conversations.models import Conversation, ConversationMessage
        from apps.sessions_app.models import VisitorSession
        from apps.visitors.models import Visitor

        visitor = Visitor.objects.create(full_name='Test visitor', company_name='Example')
        session = VisitorSession.objects.create(visitor=visitor)
        conversation = Conversation.objects.create(visitor=visitor, session=session)
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', return_value=(None, 'offline test', [])):
            result = ai_orchestrator.process_turn(conversation, 'A direct caller question')
        self.assertTrue(result['is_error'])
        self.assertFalse(ConversationMessage.objects.filter(conversation=conversation).exists())
