from dataclasses import FrozenInstanceError
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from unittest.mock import patch

from apps.ai.capability_validation import validate_capability_claims, render_product_consultation
from apps.ai.recommendation_planning import load_approved_catalog
from apps.knowledge.models import KnowledgeDocument
from apps.products.models import Product, ProductCapability
from apps.ai.intent_service import IntentType
from apps.ai.service import ai_orchestrator
from apps.conversations.models import Conversation
from apps.recommendations.models import ProductRecommendation
from apps.sessions_app.models import VisitorSession
from apps.visitors.models import Visitor


class CapabilityEvidenceTests(TestCase):
    def setUp(self):
        self.product = Product.objects.create(name='Example product', slug='example-product', description='Example')
        self.other = Product.objects.create(name='Other product', slug='other-product', description='Example')
        self.doc = KnowledgeDocument.objects.create(product=self.product, title='Example documentation',
            status='approved', raw_text='The product provides synthetic capability A.')
        self.cap = ProductCapability.objects.create(product=self.product, name='Capability A',
            description='The product provides synthetic capability A.', source_reference=str(self.doc.id))

    def claim(self):
        return {'capability_id': str(self.cap.id), 'description': self.cap.description,
                'document_id': str(self.doc.id), 'source_reference': self.doc.title}

    def response(self, claims):
        return {'product_fit': {'matched_products': [{'product_name': self.product.name,
            'fit_classification': 'direct_fit', 'rationale': 'Unverified assertion',
            'evidence_points': ['Unverified assertion'], 'capability_claims': claims}]}}

    def test_approved_document_and_exact_claim(self):
        result = validate_capability_claims(self.response([self.claim()]), load_approved_catalog())
        item = result['product_fit']['matched_products'][0]
        self.assertEqual(item['capability_claims'][0]['status'], 'supported')
        self.assertEqual(item['evidence_points'], [self.cap.description])
        self.assertEqual(item['fit_classification'], 'partial_fit')

    def test_missing_or_fabricated_evidence_fails_closed(self):
        for claim in ({}, {**self.claim(), 'description': 'Invented feature'},
                      {**self.claim(), 'document_id': 'invented'},
                      {**self.claim(), 'source_reference': 'invented'}):
            with self.subTest(claim=claim):
                item = validate_capability_claims(self.response([claim]), load_approved_catalog())['product_fit']['matched_products'][0]
                self.assertEqual(item['fit_classification'], 'insufficient_documentation')
                self.assertEqual(item['evidence_points'], [])

    def test_other_product_or_unapproved_document_cannot_support_claim(self):
        for status, product in [('draft', self.product), ('approved', self.other)]:
            self.doc.status, self.doc.product = status, product
            self.doc.save(update_fields=['status', 'product'])
            item = validate_capability_claims(self.response([self.claim()]), load_approved_catalog())['product_fit']['matched_products'][0]
            self.assertEqual(item['fit_classification'], 'insufficient_documentation')

    def test_limitations_and_mixed_claims_are_not_direct_fit(self):
        self.cap.limitations = 'Synthetic limitation'; self.cap.save(update_fields=['limitations'])
        item = validate_capability_claims(self.response([self.claim(), {}]), load_approved_catalog())['product_fit']['matched_products'][0]
        self.assertEqual(item['fit_classification'], 'partial_fit')
        self.assertEqual(item['capability_claims'][0]['status'], 'conditional')
        self.assertIn('Synthetic limitation', item['gaps'])
        self.assertTrue(item['requires_staff_review'])

    def test_validation_is_query_free_and_catalog_is_immutable(self):
        catalog = load_approved_catalog()
        with CaptureQueriesContext(connection) as queries:
            validate_capability_claims(self.response([self.claim()]), catalog)
        self.assertEqual(len(queries), 0)
        with self.assertRaises(FrozenInstanceError):
            catalog[0].name = 'changed'

    def test_no_products_leaves_consultation_unchanged(self):
        response = {'reply': 'General advice', 'product_fit': {'matched_products': []}}
        self.assertEqual(validate_capability_claims(response, load_approved_catalog())['reply'], 'General advice')

    def test_real_orchestrator_does_not_persist_fabricated_evidence(self):
        visitor = Visitor.objects.create(full_name='Synthetic visitor', company_name='Example')
        session = VisitorSession.objects.create(visitor=visitor)
        conversation = Conversation.objects.create(visitor=visitor, session=session)
        response = self.response([{**self.claim(), 'description': 'Invented feature'}])
        response.update(reply='An invented feature is available.', stage='recommendation', context_state={})
        info = {'intent': IntentType.PRODUCT_RECOMMENDATION, 'domain': 'warehouse', 'allow_product_promotion': True}
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', return_value=(response, None, [])), \
             patch('apps.ai.service.intent_classifier.classify', return_value=info):
            result = ai_orchestrator.process_turn(conversation, 'Which product is suitable?')
        record = ProductRecommendation.objects.get(conversation=conversation)
        self.assertEqual(record.evidence_points, [])
        self.assertEqual(record.fit_classification, 'insufficient_documentation')
        self.assertEqual(result['product_fit']['status'], 'evaluating')
        self.assertNotIn('invented feature', str(result).lower())

    def test_rejected_prose_and_secondary_outputs_are_not_rendered(self):
        response = self.response([{**self.claim(), 'description': 'Imaginary feature'}])
        response.update(reply='It does the impossible.', roadmap={'phases': [{'title': 'Imaginary feature'}]},
                        diagram={'title': 'Imaginary feature'}, context_state={'proposed_solution': 'Imaginary feature'},
                        cost_comparison={'assumptions': ['Imaginary feature']})
        catalog = load_approved_catalog()
        result = render_product_consultation(validate_capability_claims(response, catalog), catalog)
        self.assertNotIn('imaginary feature', str(result).lower())
        self.assertNotIn('does the impossible', result['reply'])
        self.assertIn('proposed approach', result['reply'].lower())

    def test_documented_evidence_is_rendered_with_source_and_limitations(self):
        self.cap.limitations = 'Synthetic limitation'; self.cap.save(update_fields=['limitations'])
        catalog = load_approved_catalog()
        result = render_product_consultation(validate_capability_claims(self.response([self.claim()]), catalog), catalog)
        self.assertIn(self.cap.description, result['reply'])
        self.assertIn(self.doc.title, result['reply'])
        self.assertIn('Synthetic limitation', result['reply'])

    def test_requested_unknown_product_keeps_identity_with_review_warning(self):
        response = self.response([])
        response['product_fit']['matched_products'][0]['product_name'] = 'Requested Product (Invented Feature)'
        response['domain'] = 'warehouse'
        result = render_product_consultation(validate_capability_claims(response, ()), (),
                                             'Please assess Requested Product')
        self.assertIn('Requested Product: product suitability requires staff review', result['reply'])
        self.assertNotIn('Invented Feature', str(result))
        self.assertEqual(result['context_state']['current_focus'], 'Warehouse operations')

    def test_comparison_retains_requested_names_and_marks_costs_unavailable(self):
        response = self.response([self.claim()])
        response['intent'] = 'product_comparison'
        catalog = load_approved_catalog()
        result = render_product_consultation(validate_capability_claims(response, catalog), catalog,
                                             'Compare Example product with Other product')
        self.assertIn('Example product', result['reply'])
        self.assertIn('Other product', result['reply'])
        self.assertIn('TCO', result['reply'])
        self.assertEqual(result['comparison_summary']['financial_information'], 'unavailable')
        self.assertIn('documented capabilities', result['comparison_summary']['capabilities'])
        self.assertIn('review', result['comparison_summary']['integration'])
        self.assertIn('proposal', result['reply'].lower())
        self.assertEqual(result['product_fit']['matched_products'][0]['evidence_points'], [self.cap.description])
        self.assertNotIn('traditional_cost', str(result))

    def test_comparison_orchestrator_metadata_and_recommendation_agree(self):
        from apps.conversations.queue_service import queue_service
        from apps.conversations.models import ConversationMessage
        visitor = Visitor.objects.create(full_name='Synthetic visitor', company_name='Example')
        session = VisitorSession.objects.create(visitor=visitor)
        conversation = Conversation.objects.create(visitor=visitor, session=session)
        response = self.response([self.claim()])
        response.update(reply='Provider narrative', stage='recommendation', context_state={})
        info = {'intent': IntentType.PRODUCT_COMPARISON, 'domain': 'warehouse', 'allow_product_promotion': True}
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', return_value=(response, None, [])), \
             patch('apps.ai.service.intent_classifier.classify', return_value=info):
            result = ai_orchestrator.process_turn(conversation, 'Compare Example product with Other product')
        metadata = queue_service._apply_ai_turn_state_and_metadata(conversation, result, 1)
        message = ConversationMessage.objects.create(conversation=conversation, role='assistant',
                                                     content=result['reply'], metadata=metadata)
        message.refresh_from_db()
        from apps.conversations.views import serialize_conversation_message
        record = ProductRecommendation.objects.get(conversation=conversation)
        self.assertEqual(record.evidence_points, metadata['recommendations'][0]['evidence_points'])
        self.assertTrue(record.requires_staff_review)
        self.assertTrue(metadata['recommendations'][0]['requires_staff_review'])
        self.assertEqual(metadata['comparison_summary'], result['comparison_summary'])
        self.assertEqual(message.metadata['comparison_summary'], result['comparison_summary'])
        self.assertEqual(serialize_conversation_message(message)['comparison_summary'], result['comparison_summary'])
        self.assertEqual(metadata['comparison_summary']['financial_information'], 'unavailable')
