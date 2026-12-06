import json
from dataclasses import FrozenInstanceError
from unittest.mock import patch
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from apps.ai.visual_comparison_planning import (FinancialEvidence, VisualComparisonInput, plan_visualization_changes,
    plan_financial_comparison, apply_visualization_proposal, apply_financial_proposal)
from apps.ai.service import ai_orchestrator
from apps.ai.intent_service import IntentType
from apps.consultations.models import ConsultationState, IntentClassificationRecord
from apps.conversations.models import Conversation
from apps.conversations.queue_service import queue_service
from apps.diagrams.models import GeneratedDiagram
from apps.recommendations.models import SolutionComparison
from apps.sessions_app.models import VisitorSession
from apps.visitors.models import Visitor


class VisualComparisonPlannerTests(TestCase):
    def setUp(self):
        visitor = Visitor.objects.create(full_name='Synthetic visitor', company_name='Example')
        session = VisitorSession.objects.create(visitor=visitor)
        self.conversation = Conversation.objects.create(visitor=visitor, session=session)
        self.diagram = {'should_generate': True, 'diagram_type': 'process', 'title': 'Synthetic process',
                        'nodes': [{'id': 'a'}], 'edges': [], 'summary': 'Synthetic process'}
        self.visual = {'type': 'workflow', 'title': 'Synthetic workflow', 'mermaid_code': 'flowchart LR; A-->B'}
        self.cost = {'should_include': True, 'traditional_cost': 1000, 'caldim_solution_cost': 600,
            'annual_savings': 400, 'estimated_roi_months': 6, 'assumptions': ['Synthetic annual inputs'],
            'tco_breakdown': {'setup': 'Synthetic annual inputs'}, 'financial_inputs': {'traditional_setup': 100,
            'alternative_setup': 300, 'traditional_currency': 'INR', 'alternative_currency': 'INR',
            'traditional_period': 'annual', 'alternative_period': 'annual'}}
        self.evidence = self.customer_evidence(self.cost)

    def customer_evidence(self, cost, category='customer'):
        facts = {'traditional_cost': cost['traditional_cost'], 'caldim_solution_cost': cost['caldim_solution_cost'],
                 **cost['financial_inputs']}
        return FinancialEvidence(category, 'customer_message:synthetic', '', json.dumps(facts), json.dumps(cost['assumptions']))

    def inputs(self, diagram=None, visual=None, cost=None, explicit=True, evidence=None):
        return VisualComparisonInput(str(self.conversation.id), json.dumps(self.diagram if diagram is None else diagram),
            json.dumps(self.visual if visual is None else visual), json.dumps(self.cost if cost is None else cost),
            explicit, 'Synthetic visitor', 'Example', (self.evidence,) if evidence is None else evidence)

    def test_t01_t02_t04_t05_t06_immutable_zero_query_planning(self):
        inputs = self.inputs()
        with CaptureQueriesContext(connection) as queries:
            visual = plan_visualization_changes(inputs)
            financial = plan_financial_comparison(inputs)
        self.assertEqual(len(queries), 0)
        self.assertEqual(len(visual.mutations), 2)
        self.assertEqual(json.loads(visual.mutations[0].specification_json)['nodes'], [{'id': 'a'}])
        self.assertEqual(json.loads(visual.mutations[1].specification_json), self.visual)
        self.assertIsNotNone(financial.mutation)
        self.assertFalse(GeneratedDiagram.objects.exists())
        self.assertFalse(SolutionComparison.objects.exists())
        with self.assertRaises(FrozenInstanceError): visual.mutations[0].title = 'changed'
        with self.assertRaises(TypeError): visual.mutations[0] = None
        with self.assertRaises(TypeError): VisualComparisonInput(str(self.conversation.id), {}, '{}', '{}', True, '', '')

    def test_t07_decimal_financial_calculation(self):
        proposal = plan_financial_comparison(self.inputs())
        metrics = json.loads(proposal.metrics_json)
        self.assertEqual({k: metrics[k] for k in ('annual_savings', 'incremental_setup_cost', 'payback_months',
                         'first_year_roi_percent', 'currency')}, {'annual_savings': '400', 'incremental_setup_cost': '200',
                                    'payback_months': 6, 'first_year_roi_percent': '100.00', 'currency': 'INR'})
        self.assertEqual(metrics['provenance']['verification_status'], 'customer_reported')

    def test_t08_t09_missing_values_differ_from_genuine_zero(self):
        missing = dict(self.cost); missing.pop('traditional_cost')
        result = plan_financial_comparison(self.inputs(cost=missing))
        self.assertIsNone(result.mutation)
        self.assertNotIn('traditional_cost', json.loads(result.normalized_cost_json))
        zero = dict(self.cost, traditional_cost=0, caldim_solution_cost=0, annual_savings=0)
        result = plan_financial_comparison(self.inputs(cost=zero, evidence=(self.customer_evidence(zero),)))
        self.assertIsNone(result.mutation)  # no positive saving means payback is unknown
        self.assertEqual(json.loads(result.normalized_cost_json)['traditional_cost'], 0)

    def test_t10_invalid_and_incompatible_financial_inputs(self):
        variants = [dict(self.cost, traditional_cost=value) for value in (float('nan'), float('inf'), '1000', True, -1)]
        variants += [dict(self.cost, should_include='yes'), dict(self.cost, annual_savings=399), dict(self.cost, estimated_roi_months=5),
                     dict(self.cost, assumptions=[]), dict(self.cost, estimated_roi_months=None),
                     dict(self.cost, roi_percent=99), dict(self.cost, currency='USD'),
                     dict(self.cost, tco_breakdown={'alternative_setup': 299}),
                     dict(self.cost, tco_breakdown={'unexplained_cost': 1})]
        for field, value in [('alternative_currency', 'USD'), ('alternative_period', 'monthly'),
                             ('alternative_setup', 100), ('traditional_setup', -1)]:
            inputs = dict(self.cost['financial_inputs']); inputs[field] = value
            variants.append(dict(self.cost, financial_inputs=inputs))
        variants.append(dict(self.cost, financial_inputs=dict(self.cost['financial_inputs'], unsupported_rate=0.2)))
        for cost in variants:
            with self.subTest(cost=cost):
                result = plan_financial_comparison(self.inputs(cost=cost))
                self.assertIsNone(result.mutation)
                normalized = json.loads(result.normalized_cost_json)
                self.assertFalse(normalized['should_include'])
                self.assertIsNone(normalized.get('annual_savings'))
                self.assertIsNone(normalized.get('estimated_roi_months'))
                if cost.get('traditional_cost') in (-1, '1000', True):
                    self.assertIsNone(normalized['traditional_cost'])

    def test_t10_malformed_financial_object_is_unavailable(self):
        result = plan_financial_comparison(self.inputs(cost=['invalid']))
        self.assertIsNone(result.mutation)
        self.assertEqual(json.loads(result.normalized_cost_json)['record_status'], 'unavailable_incomplete_values')

    def test_t13_explicit_application(self):
        inputs = self.inputs()
        visuals = plan_visualization_changes(inputs)
        financial = plan_financial_comparison(inputs)
        records, optional_failed = apply_visualization_proposal(visuals, self.conversation)
        comparison = apply_financial_proposal(financial, self.conversation)
        self.assertFalse(optional_failed)
        self.assertEqual(len(records), 2)
        self.assertEqual(comparison.annual_savings, 400)
        self.assertEqual(comparison.conversation_id, self.conversation.id)

    def test_t15_optional_visual_failure_uses_savepoint(self):
        proposal = plan_visualization_changes(self.inputs(diagram={}))
        with patch('apps.core.models.ActivityAuditLog.objects.create', side_effect=RuntimeError('visual audit failure')):
            records, failed = apply_visualization_proposal(proposal, self.conversation)
        self.assertTrue(failed)
        self.assertEqual(records, [])
        self.assertFalse(GeneratedDiagram.objects.exists())

    def test_t15_invalid_optional_visual_does_not_poison_planning(self):
        proposal = plan_visualization_changes(self.inputs(diagram={}, visual={'title': 'Optional', 'type': 'workflow',
                                                                               'metric': float('nan')}))
        self.assertTrue(proposal.optional_invalid)
        records, failed = apply_visualization_proposal(proposal, self.conversation)
        self.assertTrue(failed)
        self.assertEqual(records, [])

    def test_t14_required_failure_rolls_back_orchestrator(self):
        response = {'reply': 'Synthetic answer', 'stage': 'solution', 'context_state': {},
                    'product_fit': {'status': 'not_applicable'}, 'diagram': self.diagram}
        info = {'intent': IntentType.GENERAL_KNOWLEDGE, 'domain': 'warehouse'}
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', return_value=(response, None, [])), \
             patch('apps.ai.service.intent_classifier.classify', return_value=info), \
             patch('apps.diagrams.models.GeneratedDiagram.objects.create', side_effect=RuntimeError('required failure')):
            with self.assertRaisesRegex(RuntimeError, 'required failure'):
                ai_orchestrator.process_turn(self.conversation, 'Explain the workflow')
        self.assertFalse(IntentClassificationRecord.objects.exists())
        self.assertFalse(ConsultationState.objects.exists())
        self.assertFalse(GeneratedDiagram.objects.exists())

    def test_t14_financial_failure_rolls_back_preceding_visualization(self):
        response = {'reply': 'Synthetic answer', 'stage': 'solution', 'context_state': {},
                    'product_fit': {'status': 'not_applicable'}, 'diagram': self.diagram, 'cost_comparison': self.cost}
        info = {'intent': IntentType.GENERAL_KNOWLEDGE, 'domain': 'warehouse'}
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', return_value=(response, None, [])), \
             patch('apps.ai.service.intent_classifier.classify', return_value=info), \
             patch('apps.ai.visual_comparison_planning.prepare_financial_evidence', return_value=(self.evidence,)), \
             patch('apps.recommendations.models.SolutionComparison.objects.create', side_effect=RuntimeError('financial failure')):
            with self.assertRaisesRegex(RuntimeError, 'financial failure'):
                ai_orchestrator.process_turn(self.conversation, 'Explain the workflow')
        self.assertFalse(GeneratedDiagram.objects.exists())
        self.assertFalse(IntentClassificationRecord.objects.exists())
        self.assertFalse(ConsultationState.objects.exists())

    def test_t15_optional_failure_does_not_leave_selected_or_visible_visual(self):
        response = {'reply': 'Synthetic answer', 'stage': 'solution', 'context_state': {},
                    'product_fit': {'status': 'not_applicable'}, 'visual_representation': self.visual}
        info = {'intent': IntentType.GENERAL_KNOWLEDGE, 'domain': 'warehouse'}
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', return_value=(response, None, [])), \
             patch('apps.ai.service.intent_classifier.classify', return_value=info), \
             patch('apps.diagrams.models.GeneratedDiagram.objects.create', side_effect=RuntimeError('optional failure')):
            result = ai_orchestrator.process_turn(self.conversation, 'Visualize the workflow')
        state = ConsultationState.objects.get(conversation=self.conversation)
        self.assertFalse(state.selected_visualization)
        self.assertIsNone(result['visual_representation'])
        self.assertEqual(result['visualization_status'], 'unavailable')
        metadata = queue_service._apply_ai_turn_state_and_metadata(self.conversation, result, 1)
        self.assertEqual(metadata['visualization_status'], 'unavailable')
        from apps.conversations.models import ConversationMessage
        from apps.conversations.views import serialize_conversation_message
        message = ConversationMessage.objects.create(conversation=self.conversation, role='assistant',
                                                     content=result['reply'], metadata=metadata)
        self.assertEqual(serialize_conversation_message(message)['visualization_status'], 'unavailable')
        self.assertFalse(GeneratedDiagram.objects.exists())

    def test_t12_product_turn_does_not_persist_unverified_visual_claim(self):
        response = {'reply': 'Imaginary product claim', 'stage': 'recommendation', 'context_state': {},
            'product_fit': {'status': 'fit_found', 'matched_products': [{'product_name': 'Unknown product',
                'fit_classification': 'direct_fit', 'capability_claims': [{'description': 'Imaginary capability'}]}]},
            'visual_representation': {'type': 'workflow', 'title': 'Imaginary capability'}}
        info = {'intent': IntentType.PRODUCT_RECOMMENDATION, 'domain': 'warehouse', 'allow_product_promotion': True}
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', return_value=(response, None, [])), \
             patch('apps.ai.service.intent_classifier.classify', return_value=info):
            result = ai_orchestrator.process_turn(self.conversation, 'Visualize a product recommendation')
        self.assertNotIn('Imaginary capability', str(result))
        self.assertFalse(GeneratedDiagram.objects.exists())
        self.assertNotEqual(result['product_fit']['matched_products'][0]['fit_classification'], 'direct_fit')

    def test_t03_t16_t17_orchestrator_visual_and_financial_consistency(self):
        response = {'reply': 'Synthetic answer', 'stage': 'solution', 'context_state': {},
            'product_fit': {'status': 'not_applicable'}, 'visual_representation': self.visual,
            'diagram': self.diagram, 'cost_comparison': self.cost}
        info = {'intent': IntentType.GENERAL_KNOWLEDGE, 'domain': 'warehouse'}
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', return_value=(response, None, [])), \
             patch('apps.ai.service.intent_classifier.classify', return_value=info), \
             patch('apps.ai.visual_comparison_planning.prepare_financial_evidence', return_value=(self.evidence,)):
            result = ai_orchestrator.process_turn(self.conversation, 'Visualize the warehouse workflow')
        state = ConsultationState.objects.get(conversation=self.conversation)
        metadata = queue_service._apply_ai_turn_state_and_metadata(self.conversation, result, 1)
        visual = GeneratedDiagram.objects.get(conversation=self.conversation, title='Synthetic workflow')
        self.assertEqual(visual.specification, result['visual_representation'])
        self.assertEqual(metadata['visual_representation'], visual.specification)
        self.assertEqual(state.selected_visualization, 'workflow')
        self.assertEqual(metadata['chart']['data'][0]['value'], 1000)
        self.assertEqual(SolutionComparison.objects.get(conversation=self.conversation).annual_savings, 400)
