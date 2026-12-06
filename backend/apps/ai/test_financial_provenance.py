import json
from unittest.mock import patch
from dataclasses import FrozenInstanceError
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from apps.ai.visual_comparison_planning import (VisualComparisonInput, prepare_financial_evidence,
                                               plan_financial_comparison)
from apps.ai.recommendation_planning import load_approved_catalog
from apps.knowledge.models import KnowledgeDocument
from apps.products.models import Product
from apps.ai.service import ai_orchestrator
from apps.ai.intent_service import IntentType
from apps.conversations.models import Conversation
from apps.recommendations.models import SolutionComparison
from apps.sessions_app.models import VisitorSession
from apps.visitors.models import Visitor


class FinancialProvenanceTests(TestCase):
    def setUp(self):
        self.product = Product.objects.create(name='Synthetic product', slug='synthetic-product', description='Synthetic')
        self.other = Product.objects.create(name='Other product', slug='other-product', description='Synthetic')
        self.facts = {'traditional_cost': 1000, 'caldim_solution_cost': 600, 'traditional_setup': 100,
            'alternative_setup': 300, 'traditional_currency': 'INR', 'alternative_currency': 'INR',
            'traditional_period': 'annual', 'alternative_period': 'annual'}
        self.assumptions = ['Synthetic, explicitly supplied annual inputs']
        self.cost = {'should_include': True, 'traditional_cost': 1000, 'caldim_solution_cost': 600,
            'annual_savings': 400, 'estimated_roi_months': 6, 'assumptions': self.assumptions,
            'financial_inputs': {key: value for key, value in self.facts.items()
                if key not in ('traditional_cost', 'caldim_solution_cost')}}

    def submission(self, mode='customer'):
        return json.dumps({'financial_evidence': {'mode': mode, 'facts': self.facts, 'assumptions': self.assumptions}})

    def inputs(self, evidence, cost=None, products=()):
        return VisualComparisonInput('synthetic-conversation', '{}', 'null', json.dumps(self.cost if cost is None else cost),
                                     False, '', '', evidence, products)

    def test_customer_provenance_is_retained_and_planning_is_query_free(self):
        evidence = prepare_financial_evidence(self.submission(), (), 'synthetic-message')
        inputs = self.inputs(evidence)
        with CaptureQueriesContext(connection) as queries:
            result = plan_financial_comparison(inputs)
        self.assertEqual(len(queries), 0)
        self.assertIsNotNone(result.mutation)
        provenance = json.loads(result.provenance_json)
        self.assertEqual(provenance['verification_status'], 'customer_reported')
        self.assertIn('not been independently verified', provenance['limitations'])
        self.assertEqual(provenance['inputs']['traditional_cost']['value'], 1000)
        self.assertEqual(provenance['inputs']['traditional_cost']['currency'], 'INR')
        self.assertEqual(json.loads(result.metrics_json)['provenance'], provenance)
        with self.assertRaises(FrozenInstanceError): evidence[0].source_category = 'approved_document'

    def test_provider_values_and_fabricated_references_are_rejected(self):
        no_evidence = plan_financial_comparison(self.inputs(()))
        self.assertIsNone(no_evidence.mutation)
        self.assertIsNone(json.loads(no_evidence.normalized_cost_json)['traditional_cost'])
        evidence = prepare_financial_evidence(self.submission(), (), 'synthetic-message')
        for cost in (dict(self.cost, financial_source_reference='forged'),
                     dict(self.cost, financial_source_reference=''),
                     dict(self.cost, financial_source_category='approved_document'),
                     dict(self.cost, financial_source_category='hypothetical'),
                     dict(self.cost, traditional_cost=1001),
                     dict(self.cost, product_id=str(self.product.id)),
                     dict(self.cost, tco_breakdown={'extra': 'Invented claim'}),
                     dict(self.cost, assumptions=['Invented assumption'])):
            with self.subTest(cost=cost):
                self.assertIsNone(plan_financial_comparison(self.inputs(evidence, cost)).mutation)
        result = plan_financial_comparison(self.inputs(evidence, dict(self.cost, invented_price=1)))
        self.assertNotIn('invented_price', json.loads(result.normalized_cost_json))

    def test_approved_document_must_match_product_reference_and_status(self):
        doc = KnowledgeDocument.objects.create(product=self.product, title='Synthetic evidence', status='approved',
            raw_text=json.dumps({'calsmart_financial_evidence': {'facts': self.facts, 'assumptions': self.assumptions}}))
        evidence = prepare_financial_evidence('', load_approved_catalog())
        cost = dict(self.cost, product_id=str(self.product.id), financial_source_reference=str(doc.id))
        self.assertIsNotNone(plan_financial_comparison(self.inputs(evidence, cost, (str(self.product.id),))).mutation)
        self.assertIsNone(plan_financial_comparison(self.inputs(evidence, cost, (str(self.other.id),))).mutation)
        self.assertIsNone(plan_financial_comparison(self.inputs(evidence, dict(cost, product_id=str(self.other.id)),
                                                               (str(self.other.id),))).mutation)
        doc.status = 'draft'; doc.save(update_fields=['status'])
        self.assertIsNone(plan_financial_comparison(self.inputs(prepare_financial_evidence('', load_approved_catalog()),
                                                               cost, (str(self.product.id),))).mutation)

    def test_hypothetical_is_illustrative_and_not_persistable(self):
        evidence = prepare_financial_evidence(self.submission('hypothetical'), (), 'synthetic-message')
        result = plan_financial_comparison(self.inputs(evidence))
        self.assertIsNone(result.mutation)
        self.assertEqual(json.loads(result.normalized_cost_json)['record_status'], 'illustrative_only')
        self.assertEqual(json.loads(result.metrics_json)['provenance']['verification_status'], 'illustrative')

    def test_hypothetical_chart_is_labeled_as_illustrative(self):
        from apps.consultations.models import ConsultationState
        from apps.conversations.queue_service import queue_service
        visitor = Visitor.objects.create(full_name='Synthetic visitor', company_name='Example')
        session = VisitorSession.objects.create(visitor=visitor)
        conversation = Conversation.objects.create(visitor=visitor, session=session)
        ConsultationState.objects.create(conversation=conversation)
        evidence = prepare_financial_evidence(self.submission('hypothetical'), (), 'synthetic-message')
        result = plan_financial_comparison(self.inputs(evidence))
        metadata = queue_service._apply_ai_turn_state_and_metadata(
            conversation, {'cost_comparison': json.loads(result.normalized_cost_json)}, 1)
        self.assertIn('Illustrative', metadata['chart']['title'])
        self.assertFalse(SolutionComparison.objects.exists())

    def test_customer_zero_stays_distinct_from_missing_value(self):
        self.facts['traditional_cost'] = 0
        self.facts['caldim_solution_cost'] = 0
        self.cost.update(traditional_cost=0, caldim_solution_cost=0, annual_savings=0)
        evidence = prepare_financial_evidence(self.submission(), (), 'synthetic-message')
        result = plan_financial_comparison(self.inputs(evidence))
        normalized = json.loads(result.normalized_cost_json)
        self.assertEqual(normalized['traditional_cost'], 0)
        self.assertIsNone(normalized['estimated_roi_months'])
        del self.cost['traditional_cost']
        self.assertNotIn('traditional_cost', json.loads(plan_financial_comparison(self.inputs(evidence)).normalized_cost_json))

    def test_real_orchestrator_rejects_provider_only_and_attributes_customer_values(self):
        visitor = Visitor.objects.create(full_name='Synthetic visitor', company_name='Example')
        session = VisitorSession.objects.create(visitor=visitor)
        conversation = Conversation.objects.create(visitor=visitor, session=session)
        info = {'intent': IntentType.GENERAL_KNOWLEDGE, 'domain': 'warehouse'}
        def turn(message):
            response = {'reply': 'Synthetic analysis', 'stage': 'solution', 'context_state': {},
                        'product_fit': {'status': 'not_applicable'}, 'cost_comparison': json.loads(json.dumps(self.cost))}
            with patch.object(ai_orchestrator, 'client', object()), \
                 patch.object(ai_orchestrator, '_generate_provider_response', return_value=(response, None, [])), \
                 patch('apps.ai.service.intent_classifier.classify', return_value=info):
                return ai_orchestrator.process_turn(conversation, message)
        unsupported = turn('Compare my operating costs')
        self.assertFalse(SolutionComparison.objects.exists())
        self.assertIsNone(unsupported['cost_comparison']['traditional_cost'])
        self.assertEqual(unsupported['cost_comparison']['provenance']['verification_status'], 'unsupported')
        supported = turn(self.submission())
        self.assertEqual(supported['cost_comparison']['provenance']['verification_status'], 'customer_reported')
        record = SolutionComparison.objects.get(conversation=conversation)
        self.assertTrue(any('customer_reported' in item for item in record.assumptions))
