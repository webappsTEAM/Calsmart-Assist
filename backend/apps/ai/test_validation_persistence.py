from unittest.mock import patch
from django.test import TestCase, SimpleTestCase
from apps.ai.service import ai_orchestrator, ProductClaimValidator
from apps.ai.intent_service import IntentType
from apps.consultations.models import ConsultationState
from apps.conversations.models import Conversation
from apps.conversations.queue_service import queue_service
from apps.products.models import Product
from apps.recommendations.models import ProductRecommendation
from apps.sessions_app.models import VisitorSession
from apps.visitors.models import Visitor


class ProductValidationPureTests(SimpleTestCase):
    def test_uses_prepared_catalog_without_database_access(self):
        data = {'reply': 'Pharmacy requirements', 'product_fit': {'matched_products': [
            {'product_name': 'CAL Logistics', 'fit_classification': 'direct_fit'}]}}
        result = ProductClaimValidator.validate_and_sanitize(data, '',
            {'intent': IntentType.PRODUCT_RECOMMENDATION, 'domain': 'pharmacy'}, ('CAL Logistics',))
        self.assertEqual(result['product_fit']['matched_products'][0]['fit_classification'], 'partial_fit')


class ProductPersistenceValidationTests(TestCase):
    def setUp(self):
        visitor = Visitor.objects.create(full_name='Example', company_name='Example')
        session = VisitorSession.objects.create(visitor=visitor)
        self.conv = Conversation.objects.create(visitor=visitor, session=session)
        Product.objects.create(name='CAL Logistics', slug='cal-logistics', description='Approved', status='approved')
        Product.objects.create(name='Draft Tool', slug='draft-tool', description='Draft', status='draft')

    def run_turn(self, intent, product, cost=None):
        result = {'reply': 'A detailed and practical answer about pharmacy and operations.', 'stage': 'recommendation',
                  'context_state': {}, 'quick_replies': [], 'product_fit': {'status': 'fit_found', 'title': 'Fit',
                  'message': 'Suggested product', 'matched_products': [{'product_name': product,
                  'fit_classification': 'direct_fit', 'rationale': 'Suggested'}]}}
        if cost is not None:
            result['cost_comparison'] = cost
        info = {'intent': intent, 'domain': 'pharmacy', 'allow_product_promotion': intent == IntentType.PRODUCT_RECOMMENDATION}
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', return_value=(result, None, [])), \
             patch('apps.ai.service.intent_classifier.classify', return_value=info):
            return ai_orchestrator.process_turn(self.conv, 'What can help my pharmacy?')

    def test_unverified_recommendation_is_never_persisted_as_direct_fit(self):
        result = self.run_turn(IntentType.PRODUCT_RECOMMENDATION, 'Draft Tool')
        rec = ProductRecommendation.objects.get(conversation=self.conv)
        self.assertIsNone(rec.product)
        self.assertTrue(rec.requires_staff_review)
        self.assertEqual(rec.fit_classification, 'insufficient_documentation')
        self.assertEqual(result['product_fit']['matched_products'][0]['fit_classification'], rec.fit_classification)
        metadata = queue_service._apply_ai_turn_state_and_metadata(self.conv, result, 1)
        self.assertEqual(metadata['recommendations'][0]['fit_classification'], rec.fit_classification)

    def test_no_promotion_means_no_persisted_recommendation(self):
        result = self.run_turn(IntentType.GENERAL_KNOWLEDGE, 'CAL Logistics')
        self.assertFalse(ProductRecommendation.objects.filter(conversation=self.conv).exists())
        self.assertEqual(result['product_fit']['matched_products'], [])
        self.assertEqual(ConsultationState.objects.get(conversation=self.conv).product_fit_status, result['product_fit']['status'])

    def test_approved_pharmacy_recommendation_is_persisted_as_partial(self):
        result = self.run_turn(IntentType.PRODUCT_RECOMMENDATION, 'CAL Logistics')
        rec = ProductRecommendation.objects.get(conversation=self.conv)
        self.assertIsNotNone(rec.product)
        self.assertEqual(rec.fit_classification, 'insufficient_documentation')
        self.assertEqual(result['product_fit']['matched_products'][0]['fit_classification'], rec.fit_classification)

    def test_cost_chart_uses_only_supplied_finite_costs(self):
        ConsultationState.objects.create(conversation=self.conv)
        incomplete = queue_service._apply_ai_turn_state_and_metadata(
            self.conv, {'cost_comparison': {'should_include': True}}, 1)
        self.assertNotIn('chart', incomplete)
        self.assertTrue(incomplete['cost_comparison']['should_include'])
        valid = queue_service._apply_ai_turn_state_and_metadata(
            self.conv, {'cost_comparison': {'should_include': True, 'traditional_cost': 120,
                                            'caldim_solution_cost': 60}}, 1)
        self.assertEqual(valid['chart']['data'], [
            {'label': 'Annual Operational Cost', 'value': 120, 'secondary_value': 60},
        ])
        invalid = queue_service._apply_ai_turn_state_and_metadata(
            self.conv, {'cost_comparison': {'should_include': True, 'traditional_cost': float('nan'),
                                            'caldim_solution_cost': 60}}, 1)
        self.assertNotIn('chart', invalid)

    def test_incomplete_cost_comparison_does_not_persist_invented_values(self):
        from apps.recommendations.models import SolutionComparison
        result = self.run_turn(IntentType.PRODUCT_RECOMMENDATION, 'CAL Logistics', {'should_include': True})
        self.assertFalse(SolutionComparison.objects.filter(conversation=self.conv).exists())
        self.assertEqual(result['cost_comparison']['record_status'], 'unavailable_incomplete_values')
