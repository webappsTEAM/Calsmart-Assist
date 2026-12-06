import json
from dataclasses import FrozenInstanceError
from unittest.mock import patch
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from apps.ai.intent_planning import IntentPlanningInput, plan_intent_changes, apply_intent_proposal
from apps.ai.service import ai_orchestrator
from apps.consultations.models import IntentClassificationRecord
from apps.conversations.models import Conversation, ConversationMessage
from apps.core.models import ActivityAuditLog
from apps.sessions_app.models import VisitorSession
from apps.visitors.models import Visitor


class IntentPlannerTests(TestCase):
    def setUp(self):
        self.visitor = Visitor.objects.create(full_name='Synthetic visitor', company_name='Example')
        self.session = VisitorSession.objects.create(visitor=self.visitor)
        self.conversation = Conversation.objects.create(visitor=self.visitor, session=self.session)
        self.message = ConversationMessage.objects.create(conversation=self.conversation, role='user', content='Earlier request')
        self.info = {'visitor_intent': 'BUSINESS_ENQUIRY', 'visitor_category_suggestion': 'business_prospect',
                     'confidence_score': 0.8, 'supporting_evidence': ['synthetic evidence']}

    def inputs(self, **changes):
        values = dict(conversation_id=str(self.conversation.id), visitor_id=str(self.visitor.id),
            originating_message_id=str(self.message.id), original_visitor_category=self.visitor.visitor_category,
            topic_intent='business_consultation', visitor_intent_info_json=json.dumps(self.info),
            audit_details_json=json.dumps({'intent': 'business_consultation', 'message_snippet': 'Earlier request'}))
        values.update(changes)
        return IntentPlanningInput(**values)

    def test_plan_is_immutable_query_free_and_preserves_attribution(self):
        later = ConversationMessage.objects.create(conversation=self.conversation, role='user', content='Later request')
        before = (self.visitor.business_intent, self.visitor.visitor_category, self.conversation.intent_summary)
        with CaptureQueriesContext(connection) as queries:
            proposal = plan_intent_changes(self.inputs())
        self.assertEqual(len(queries), 0)
        record = json.loads(proposal.record_json)
        self.assertEqual(record['message_id'], str(self.message.id))
        self.assertNotEqual(record['message_id'], str(later.id))
        self.assertEqual(proposal.visitor_category, 'business_prospect')
        self.assertEqual(json.loads(proposal.audit_details_json)['intent'], 'business_consultation')
        with self.assertRaises(FrozenInstanceError): proposal.visitor_intent = 'changed'
        self.assertFalse(IntentClassificationRecord.objects.exists())
        self.assertFalse(ActivityAuditLog.objects.filter(action='intent_classified').exists())
        self.visitor.refresh_from_db(); self.conversation.refresh_from_db()
        self.assertEqual((self.visitor.business_intent, self.visitor.visitor_category,
                          self.conversation.intent_summary), before)

    def test_explicit_application_persists_all_mutations(self):
        proposal = plan_intent_changes(self.inputs())
        record = apply_intent_proposal(proposal, self.conversation, self.visitor)
        self.visitor.refresh_from_db(); self.conversation.refresh_from_db()
        self.assertEqual(record.message_id, str(self.message.id))
        self.assertEqual(self.visitor.business_intent, 'BUSINESS_ENQUIRY')
        self.assertEqual(self.visitor.visitor_category, 'business_prospect')
        self.assertEqual(self.conversation.intent_summary, 'BUSINESS_ENQUIRY')
        self.assertTrue(ActivityAuditLog.objects.filter(action='intent_classified', resource_id=str(self.conversation.id)).exists())

    def test_category_rules_preserve_returning_and_confidence_threshold(self):
        self.assertEqual(plan_intent_changes(self.inputs(original_visitor_category='returning_business')).visitor_category, 'returning_business')
        self.info['confidence_score'] = 0.2
        self.assertEqual(plan_intent_changes(self.inputs(original_visitor_category='general_visitor')).visitor_category, 'general_visitor')

    def test_audit_failure_rolls_back_every_database_change(self):
        proposal = plan_intent_changes(self.inputs())
        old_category, old_intent = self.visitor.visitor_category, self.visitor.business_intent
        old_summary = self.conversation.intent_summary
        with patch('apps.core.models.ActivityAuditLog.objects.create', side_effect=RuntimeError('audit failed')):
            with self.assertRaisesRegex(RuntimeError, 'audit failed'):
                apply_intent_proposal(proposal, self.conversation, self.visitor)
        self.visitor.refresh_from_db(); self.conversation.refresh_from_db()
        self.assertFalse(IntentClassificationRecord.objects.exists())
        self.assertEqual((self.visitor.visitor_category, self.visitor.business_intent), (old_category, old_intent))
        self.assertEqual(self.conversation.intent_summary, old_summary)

    def test_real_orchestrator_calls_both_boundaries(self):
        import apps.ai.intent_planning as planning
        with patch.object(ai_orchestrator, 'client', None), \
             patch.object(planning, 'plan_intent_changes', wraps=plan_intent_changes) as plan, \
             patch.object(planning, 'apply_intent_proposal', wraps=apply_intent_proposal) as apply:
            ai_orchestrator.process_turn(self.conversation, 'Earlier request')
        self.assertTrue(plan.called)
        self.assertTrue(apply.called)
        self.assertEqual(IntentClassificationRecord.objects.get().message_id, str(self.message.id))

    def test_orchestrator_audit_failure_rolls_back_intent_and_business_state(self):
        from apps.consultations.models import ConsultationState
        with patch.object(ai_orchestrator, 'client', None), \
             patch('apps.core.models.ActivityAuditLog.objects.create', side_effect=RuntimeError('audit failed')):
            with self.assertRaisesRegex(RuntimeError, 'audit failed'):
                ai_orchestrator.process_turn(self.conversation, 'Earlier request')
        self.assertFalse(IntentClassificationRecord.objects.exists())
        self.assertFalse(ConsultationState.objects.filter(conversation=self.conversation).exists())
