from django.core.exceptions import PermissionDenied
from django.test import TestCase
from unittest.mock import patch
from apps.ai.financial_adapters import (prepare_authorized_application_evidence,
    prepare_customer_statement_evidence, prepare_customer_statement_facts)
from apps.ai.service import ai_orchestrator
from apps.ai.intent_service import IntentType
from apps.conversations.models import Conversation, ConversationMessage
from apps.recommendations.models import SolutionComparison
from apps.sessions_app.models import VisitorSession
from apps.visitors.models import Visitor


class ApplicationFinancialEvidenceTests(TestCase):
    def test_owned_legacy_record_is_not_eligible_and_cross_session_is_denied(self):
        visitor = Visitor.objects.create(full_name='Synthetic visitor', company_name='Example')
        session = VisitorSession.objects.create(visitor=visitor)
        conversation = Conversation.objects.create(visitor=visitor, session=session)
        record = SolutionComparison.objects.create(conversation=conversation, traditional_cost=100,
            caldim_solution_cost=50, annual_savings=50, estimated_roi_months=6)
        self.assertEqual(prepare_authorized_application_evidence(session.session_token, conversation.id, record.id), ())
        other = Visitor.objects.create(full_name='Other visitor', company_name='Other')
        other_session = VisitorSession.objects.create(visitor=other)
        with self.assertRaises(PermissionDenied):
            prepare_authorized_application_evidence(other_session.session_token, conversation.id, record.id)
        session.is_active = False; session.save(update_fields=['is_active'])
        with self.assertRaises(PermissionDenied):
            prepare_authorized_application_evidence(session.session_token, conversation.id, record.id)

    def test_provider_supplied_application_record_reference_cannot_authorize_comparison(self):
        visitor = Visitor.objects.create(full_name='Synthetic visitor', company_name='Example')
        session = VisitorSession.objects.create(visitor=visitor)
        conversation = Conversation.objects.create(visitor=visitor, session=session)
        record = SolutionComparison.objects.create(conversation=conversation, traditional_cost=1000,
            caldim_solution_cost=600, annual_savings=400, estimated_roi_months=6)
        response = {'reply': 'Synthetic answer', 'stage': 'solution', 'context_state': {},
            'product_fit': {'status': 'not_applicable'},
            'cost_comparison': {'should_include': True, 'traditional_cost': 1000, 'caldim_solution_cost': 600,
                'annual_savings': 400, 'estimated_roi_months': 6,
                'financial_source_category': 'application_record',
                'financial_source_reference': str(record.id),
                'assumptions': ['Synthetic assumption'],
                'financial_inputs': {'traditional_setup': 100, 'alternative_setup': 300,
                    'traditional_currency': 'INR', 'alternative_currency': 'INR',
                    'traditional_period': 'annual', 'alternative_period': 'annual'}}}
        info = {'intent': IntentType.GENERAL_KNOWLEDGE, 'domain': 'warehouse'}
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', return_value=(response, None, [])), \
             patch('apps.ai.service.intent_classifier.classify', return_value=info):
            result = ai_orchestrator.process_turn(conversation, 'Show cost comparison')
        self.assertEqual(result['cost_comparison']['provenance']['verification_status'], 'unsupported')
        self.assertEqual(SolutionComparison.objects.filter(conversation=conversation).count(), 1)


class CustomerStatementEvidenceTests(TestCase):
    def setUp(self):
        self.visitor = Visitor.objects.create(full_name='Synthetic visitor', company_name='Example')
        self.session = VisitorSession.objects.create(visitor=self.visitor)
        self.conversation = Conversation.objects.create(visitor=self.visitor, session=self.session)
        self.statement = ('traditional actual setup cost: INR 100\n'
            'alternative actual setup cost: INR 300\n'
            'traditional actual annual operating cost: INR 1000\n'
            'alternative actual annual operating cost: INR 600\n'
            'assumption: Synthetic customer statement')
        self.message = ConversationMessage.objects.create(conversation=self.conversation, role='user', content=self.statement)

    def prepare(self, message_id=None):
        return prepare_customer_statement_evidence(self.session.session_token, self.conversation.id,
                                                   message_id or self.message.id)

    def test_explicit_annual_actual_values_are_attributed_to_actual_message(self):
        import json
        evidence = self.prepare()
        self.assertEqual(len(evidence), 1)
        self.assertEqual(evidence[0].source_category, 'customer')
        self.assertEqual(evidence[0].source_reference, 'customer_message:' + str(self.message.id))
        facts = json.loads(evidence[0].facts_json)
        self.assertEqual((facts['traditional_cost'], facts['caldim_solution_cost']), (1000, 600))
        self.assertEqual((facts['traditional_period'], facts['alternative_period']), ('annual', 'annual'))

    def test_unrelated_or_nonuser_messages_are_rejected(self):
        other = Conversation.objects.create(visitor=self.visitor, session=self.session)
        other_message = ConversationMessage.objects.create(conversation=other, role='user', content=self.statement)
        assistant = ConversationMessage.objects.create(conversation=self.conversation, role='assistant', content=self.statement)
        for message_id in (other_message.id, assistant.id, '00000000-0000-0000-0000-000000000000'):
            with self.subTest(message_id=message_id), self.assertRaises(PermissionDenied):
                self.prepare(message_id)

    def test_monthly_budget_estimate_duplicates_and_mixed_currency_are_unavailable(self):
        variants = [self.statement.replace('annual operating cost', 'monthly operating cost', 1),
                    self.statement.replace('actual annual operating cost', 'budget annual operating cost', 1),
                    self.statement + '\nestimated savings: INR 400',
                    self.statement + '\ntraditional actual setup cost: INR 100',
                    self.statement.replace('INR 600', 'USD 600')]
        for content in variants:
            self.message.content = content; self.message.save(update_fields=['content'])
            with self.subTest(content=content): self.assertEqual(self.prepare(), ())

    def test_monthly_budget_and_estimated_or_realized_savings_remain_distinct(self):
        self.message.content = ('traditional budget monthly operating cost: INR 80\n'
            'traditional actual annual operating cost: INR 900\n'
            'alternative estimated setup cost: INR 0\n'
            'estimated annual savings: INR 100\n'
            'realized monthly savings: INR 0')
        self.message.save(update_fields=['content'])
        facts = prepare_customer_statement_facts(self.session.session_token, self.conversation.id, self.message.id)
        self.assertEqual([(f.kind, f.basis, f.period, f.value) for f in facts], [
            ('operating', 'budget', 'monthly', '80'), ('operating', 'actual', 'annual', '900'),
            ('setup', 'estimated', 'one_time', '0'), ('savings', 'estimated', 'annual', '100'),
            ('savings', 'realized', 'monthly', '0')])
        self.assertTrue(all(f.verification_status == 'customer_reported' for f in facts))
        self.assertTrue(all(f.source_reference == 'customer_message:' + str(self.message.id) for f in facts))
        self.assertEqual(self.prepare(), ())

    def test_orchestrator_preserves_reported_monthly_and_budget_without_projecting(self):
        from apps.conversations.queue_service import queue_service
        from apps.conversations.views import serialize_conversation_message
        self.message.content = ('traditional budget monthly operating cost: INR 80\n'
                                'realized monthly savings: INR 0')
        self.message.save(update_fields=['content'])
        response = {'reply': 'Synthetic advice', 'stage': 'solution', 'context_state': {},
            'product_fit': {'status': 'not_applicable'}, 'cost_comparison': {'should_include': True,
            'traditional_cost': 80, 'caldim_solution_cost': 0, 'annual_savings': 960, 'estimated_roi_months': 6}}
        info = {'intent': IntentType.GENERAL_KNOWLEDGE, 'domain': 'warehouse'}
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', return_value=(response, None, [])), \
             patch('apps.ai.service.intent_classifier.classify', return_value=info):
            result = ai_orchestrator.process_turn(self.conversation, self.message.content)
        self.assertFalse(SolutionComparison.objects.exists())
        self.assertEqual(result['cost_comparison']['provenance']['verification_status'], 'unsupported')
        facts = result['customer_financial_statements']
        self.assertEqual([(f['basis'], f['period'], f['value']) for f in facts],
                         [('budget', 'monthly', '80'), ('realized', 'monthly', '0')])
        metadata = queue_service._apply_ai_turn_state_and_metadata(self.conversation, result, 1)
        message = ConversationMessage.objects.create(conversation=self.conversation, role='assistant',
                                                     content=result['reply'], metadata=metadata)
        self.assertEqual(serialize_conversation_message(message)['customer_financial_statements'], facts)

    def test_customer_facts_are_retained_even_without_provider_comparison(self):
        self.message.content = 'traditional budget monthly operating cost: INR 80'
        self.message.save(update_fields=['content'])
        response = {'reply': 'Synthetic advice', 'stage': 'solution', 'context_state': {},
                    'customer_financial_statements': [{'value': 'forged'}],
                    'product_fit': {'status': 'not_applicable'}}
        info = {'intent': IntentType.GENERAL_KNOWLEDGE, 'domain': 'warehouse'}
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', return_value=(response, None, [])), \
             patch('apps.ai.service.intent_classifier.classify', return_value=info):
            result = ai_orchestrator.process_turn(self.conversation, self.message.content)
        self.assertEqual(result['customer_financial_statements'][0]['basis'], 'budget')
        self.assertEqual(result['customer_financial_statements'][0]['period'], 'monthly')
        self.assertNotIn('forged', str(result['customer_financial_statements']))
        self.assertFalse(SolutionComparison.objects.exists())

    def test_actual_orchestration_uses_customer_source_and_rejects_forged_value(self):
        cost = {'should_include': True, 'traditional_cost': 1000, 'caldim_solution_cost': 600,
            'annual_savings': 400, 'estimated_roi_months': 6, 'assumptions': ['Synthetic customer statement'],
            'financial_inputs': {'traditional_setup': 100, 'alternative_setup': 300,
                'traditional_currency': 'INR', 'alternative_currency': 'INR',
                'traditional_period': 'annual', 'alternative_period': 'annual'}}
        info = {'intent': IntentType.GENERAL_KNOWLEDGE, 'domain': 'warehouse'}
        def run(payload):
            result = {'reply': 'Synthetic advice', 'stage': 'solution', 'context_state': {},
                      'product_fit': {'status': 'not_applicable'}, 'cost_comparison': payload}
            with patch.object(ai_orchestrator, 'client', object()), \
                 patch.object(ai_orchestrator, '_generate_provider_response', return_value=(result, None, [])), \
                 patch('apps.ai.service.intent_classifier.classify', return_value=info):
                return ai_orchestrator.process_turn(self.conversation, self.statement)
        result = run(cost)
        self.assertEqual(result['cost_comparison']['provenance']['verification_status'], 'customer_reported')
        self.assertEqual(result['cost_comparison']['provenance']['source_reference'], 'customer_message:' + str(self.message.id))
        self.assertEqual(SolutionComparison.objects.filter(conversation=self.conversation).count(), 1)
        forged = run(dict(cost, traditional_cost=1001))
        self.assertEqual(forged['cost_comparison']['provenance']['verification_status'], 'unsupported')
        self.assertEqual(SolutionComparison.objects.filter(conversation=self.conversation).count(), 1)
        forged_reference = run(dict(cost, financial_source_reference='customer_message:forged'))
        self.assertEqual(forged_reference['cost_comparison']['provenance']['verification_status'], 'unsupported')
        self.assertEqual(SolutionComparison.objects.filter(conversation=self.conversation).count(), 1)
