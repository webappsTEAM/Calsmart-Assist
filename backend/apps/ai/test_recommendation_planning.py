import json
from dataclasses import FrozenInstanceError
from unittest.mock import patch
from django.core.exceptions import ValidationError
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from apps.ai.intent_service import IntentType
from apps.ai.recommendation_planning import (RecommendationPlanningInput, load_approved_catalog,
    plan_recommendation_changes, apply_recommendation_proposal)
from apps.ai.service import ProductClaimValidator, ai_orchestrator
from apps.consultations.models import ConsultationState, IntentClassificationRecord
from apps.conversations.models import Conversation
from apps.conversations.queue_service import queue_service
from apps.products.models import Product
from apps.recommendations.models import ProductRecommendation
from apps.sessions_app.models import VisitorSession
from apps.visitors.models import Visitor


class RecommendationPlannerAcceptanceTests(TestCase):
    def setUp(self):
        self.visitor = Visitor.objects.create(full_name='Test visitor', company_name='Example')
        self.session = VisitorSession.objects.create(visitor=self.visitor)
        self.conversation = Conversation.objects.create(visitor=self.visitor, session=self.session)
        self.approved = Product.objects.create(name='Verified Product', slug='verified-product', description='Verified', status='approved')
        self.draft = Product.objects.create(name='Draft Product', slug='draft-product', description='Draft', status='draft')
        self.catalog = load_approved_catalog()

    def validated(self, product='Verified Product', classification='direct_fit', intent=IntentType.PRODUCT_RECOMMENDATION):
        response = {'reply':'A practical answer about warehouse operations.', 'stage':'recommendation', 'context_state':{},
                    'product_fit':{'status':'fit_found', 'title':'Fit', 'message':'Recommendation', 'matched_products':[
                        {'product_name':product, 'fit_classification':classification, 'rationale':'Documented fit',
                         'evidence_points':['Documented evidence'], 'gaps':['Specific gap'] if classification == 'partial_fit' else []}]}}
        info = {'intent':intent, 'domain':'warehouse', 'allow_product_promotion': intent == IntentType.PRODUCT_RECOMMENDATION}
        return ProductClaimValidator.validate_and_sanitize(response, '', info, tuple(p.name for p in self.catalog))

    def plan(self, response):
        return plan_recommendation_changes(RecommendationPlanningInput(str(self.conversation.id), 'test-operation',
                                           json.dumps(response['product_fit']), self.catalog))

    def run_turn(self, response):
        info = {'intent':IntentType.PRODUCT_RECOMMENDATION, 'domain':'warehouse', 'allow_product_promotion':True}
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', return_value=(response, None, [])), \
             patch('apps.ai.service.intent_classifier.classify', return_value=info):
            return ai_orchestrator.process_turn(self.conversation, 'Recommend a warehouse product')

    def test_t01_direct_fit_for_approved_product(self):
        item = self.plan(self.validated()).recommendations[0]
        self.assertEqual((item.product_id, item.fit_classification), (str(self.approved.id), 'direct_fit'))
        self.assertEqual(json.loads(item.evidence_points_json), ['Documented evidence'])

    def test_t02_partial_fit_preserves_gap(self):
        item = self.plan(self.validated(classification='partial_fit')).recommendations[0]
        self.assertEqual(item.fit_classification, 'partial_fit')
        self.assertEqual(json.loads(item.gaps_json), ['Specific gap'])

    def test_existing_provider_classifications_are_preserved(self):
        for classification in ('supporting_product', 'not_suitable', 'insufficient_documentation'):
            with self.subTest(classification=classification):
                item = self.plan(self.validated(classification=classification)).recommendations[0]
                self.assertEqual(item.fit_classification, classification)

    def test_direct_fit_with_explicit_gaps_is_downgraded_before_planning(self):
        response = self.validated()
        response['product_fit']['matched_products'][0]['gaps'] = ['Missing required capability']
        response = ProductClaimValidator.validate_and_sanitize(
            response, '', {'intent': IntentType.PRODUCT_RECOMMENDATION, 'domain': 'warehouse'},
            tuple(item.name for item in self.catalog),
        )
        item = self.plan(response).recommendations[0]
        self.assertEqual(item.fit_classification, 'partial_fit')
        self.assertTrue(item.requires_staff_review)
        response['product_fit']['matched_products'][0]['fit_classification'] = 'direct_fit'
        with self.assertRaises(ValueError): self.plan(response)

    def test_t03_unsupported_product_cannot_be_direct_fit(self):
        response = self.validated(product='Unknown Product')
        item = self.plan(response).recommendations[0]
        self.assertIsNone(item.product_id)
        self.assertEqual(item.fit_classification, 'partial_fit')
        self.assertTrue(item.requires_staff_review)
        forged = {'product_fit':{'matched_products':[{'product_name':'Unknown Product', 'fit_classification':'direct_fit'}]}}
        with self.assertRaises(ValueError): self.plan(forged)

    def test_t04_draft_is_not_in_catalog_or_linked(self):
        self.assertNotIn('Draft Product', [item.name for item in self.catalog])
        proposal = self.plan(self.validated(product='Draft Product'))
        self.assertIsNone(proposal.recommendations[0].product_id)
        apply_recommendation_proposal(proposal, self.conversation)
        self.assertIsNone(ProductRecommendation.objects.get().product_id)

    def test_t05_validator_removal_is_preserved(self):
        response = self.validated(intent=IntentType.GENERAL_KNOWLEDGE)
        self.assertEqual(self.plan(response).recommendations, ())

    def test_t06_empty_result_is_allowed(self):
        proposal = self.plan({'product_fit':{'status':'not_applicable', 'matched_products':[]}})
        self.assertEqual(proposal.recommendations, ())
        self.assertEqual(apply_recommendation_proposal(proposal, self.conversation), [])

    def test_t07_planning_has_zero_queries_and_writes(self):
        response = self.validated()
        inputs = RecommendationPlanningInput(str(self.conversation.id), 'test-operation', json.dumps(response['product_fit']), self.catalog)
        with CaptureQueriesContext(connection) as queries:
            proposal = plan_recommendation_changes(inputs)
        self.assertEqual(len(queries), 0)
        self.assertEqual(len(proposal.recommendations), 1)
        self.assertFalse(ProductRecommendation.objects.exists())

    def test_t08_proposal_and_catalog_are_immutable(self):
        proposal = self.plan(self.validated())
        with self.assertRaises(FrozenInstanceError): proposal.recommendations[0].product_name = 'Changed'
        with self.assertRaises(TypeError): proposal.recommendations[0] = None
        with self.assertRaises(TypeError): RecommendationPlanningInput(str(self.conversation.id), 'test-operation', '{}', list(self.catalog))

    def test_t09_explicit_application_and_duplicate_input(self):
        response = self.validated()
        response['product_fit']['matched_products'].append(dict(response['product_fit']['matched_products'][0]))
        proposal = self.plan(response)
        self.assertEqual(len(proposal.recommendations), 1)
        self.assertFalse(ProductRecommendation.objects.exists())
        apply_recommendation_proposal(proposal, self.conversation)
        self.assertEqual(ProductRecommendation.objects.filter(conversation=self.conversation).count(), 1)
        apply_recommendation_proposal(proposal, self.conversation)
        self.assertEqual(ProductRecommendation.objects.filter(conversation=self.conversation).count(), 1)
        self.assertEqual(len(json.loads(proposal.normalized_product_fit_json)['matched_products']), 1)

    def test_t10_product_fit_and_metadata_are_consistent(self):
        response = self.validated(classification='partial_fit')
        result = self.run_turn(response)
        record = ProductRecommendation.objects.get(conversation=self.conversation)
        state = ConsultationState.objects.get(conversation=self.conversation)
        metadata = queue_service._apply_ai_turn_state_and_metadata(self.conversation, result, 1)
        self.assertEqual(state.product_fit_status, result['product_fit']['status'])
        self.assertEqual(record.fit_classification, result['product_fit']['matched_products'][0]['fit_classification'])
        self.assertEqual(record.fit_classification, metadata['recommendations'][0]['fit_classification'])

    def test_t11_persistence_failure_rolls_back_business_state(self):
        response = self.validated()
        with patch('apps.recommendations.models.ProductRecommendation.objects.get_or_create', side_effect=RuntimeError('injected failure')):
            with self.assertRaisesRegex(RuntimeError, 'injected failure'): self.run_turn(response)
        self.assertFalse(ProductRecommendation.objects.filter(conversation=self.conversation).exists())
        self.assertFalse(ConsultationState.objects.filter(conversation=self.conversation).exists())
        self.assertFalse(IntentClassificationRecord.objects.filter(conversation=self.conversation).exists())

    def test_t12_actual_orchestrator_invokes_planner_and_application(self):
        import apps.ai.recommendation_planning as planning
        with patch.object(planning, 'plan_recommendation_changes', wraps=plan_recommendation_changes) as planner, \
             patch.object(planning, 'apply_recommendation_proposal', wraps=apply_recommendation_proposal) as applier:
            self.run_turn(self.validated())
        self.assertTrue(planner.called)
        self.assertTrue(applier.called)
        self.assertEqual(ProductRecommendation.objects.filter(conversation=self.conversation).count(), 1)

    def test_catalog_demotion_before_application_is_rejected(self):
        proposal = self.plan(self.validated())
        self.approved.status = 'draft'; self.approved.save(update_fields=['status'])
        with self.assertRaises(ValidationError): apply_recommendation_proposal(proposal, self.conversation)
        self.assertFalse(ProductRecommendation.objects.exists())

    def test_distinct_operations_preserve_existing_record_lifecycle(self):
        response = self.validated()
        first = self.plan(response)
        second = plan_recommendation_changes(RecommendationPlanningInput(
            str(self.conversation.id), 'another-operation', json.dumps(response['product_fit']), self.catalog))
        apply_recommendation_proposal(first, self.conversation)
        apply_recommendation_proposal(second, self.conversation)
        self.assertEqual(ProductRecommendation.objects.filter(conversation=self.conversation).count(), 2)

    def test_reusing_operation_for_conflicting_content_is_rejected(self):
        response = self.validated()
        apply_recommendation_proposal(self.plan(response), self.conversation)
        response['product_fit']['matched_products'][0]['rationale'] = 'Different rationale'
        with self.assertRaises(ValidationError):
            apply_recommendation_proposal(self.plan(response), self.conversation)
        self.assertEqual(ProductRecommendation.objects.filter(conversation=self.conversation).count(), 1)
