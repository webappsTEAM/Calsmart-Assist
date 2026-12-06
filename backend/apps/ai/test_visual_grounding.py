import json
from unittest.mock import patch
from django.test import TestCase
from apps.ai.capability_validation import validate_capability_claims
from apps.ai.intent_service import IntentType
from apps.ai.recommendation_planning import load_approved_catalog
from apps.ai.service import ai_orchestrator
from apps.ai.visual_comparison_planning import VisualComparisonInput, plan_visualization_changes
from apps.conversations.models import Conversation
from apps.diagrams.models import GeneratedDiagram
from apps.knowledge.models import KnowledgeDocument
from apps.products.models import Product, ProductCapability
from apps.sessions_app.models import VisitorSession
from apps.visitors.models import Visitor


class StructuredVisualGroundingTests(TestCase):
    def setUp(self):
        self.product = Product.objects.create(name='Synthetic product', slug='synthetic-product', description='Synthetic')
        self.document = KnowledgeDocument.objects.create(product=self.product, title='Synthetic document',
            status='approved', raw_text='Synthetic documented capability.')
        self.capability = ProductCapability.objects.create(product=self.product, name='Synthetic capability',
            description='Synthetic documented capability.', source_reference=str(self.document.id))
        self.claim = {'product_name': self.product.name, 'capability_id': str(self.capability.id),
                      'description': self.capability.description, 'document_id': str(self.document.id),
                      'source_reference': self.document.title}

    def inputs(self, visual, fit=None, diagram=None):
        return VisualComparisonInput('synthetic', json.dumps(diagram or {}), json.dumps(visual), 'null', True, '', '',
                                     validated_product_fit_json=json.dumps(fit or {}))

    def test_general_visual_with_fabricated_structured_claim_is_unavailable(self):
        visual = {'type': 'chart', 'title': 'General chart', 'metadata': {'product_claims': [self.claim]}}
        proposal = plan_visualization_changes(self.inputs(visual))
        self.assertTrue(proposal.optional_invalid)
        self.assertEqual(proposal.mutations, ())

    def test_required_diagram_rejects_nested_unsupported_structured_claim(self):
        diagram = {'should_generate': True, 'title': 'General process',
                   'nodes': [{'id': 'a', 'product_claims': [self.claim]}]}
        with self.assertRaisesRegex(ValueError, 'unsupported structured'):
            plan_visualization_changes(self.inputs(None, diagram=diagram))

    def test_capability_claims_alias_cannot_bypass_the_shared_boundary(self):
        visual = {'type': 'chart', 'title': 'General chart',
                  'metadata': {'capability_claims': [self.claim]}}
        proposal = plan_visualization_changes(self.inputs(visual))
        self.assertTrue(proposal.optional_invalid)
        self.assertEqual(proposal.mutations, ())

    def test_undeclared_catalog_reference_is_not_rendered_in_visual_or_diagram(self):
        names = (self.product.name,)
        visual = {'type': 'chart', 'title': 'Synthetic product performs an unverified operation'}
        inputs = VisualComparisonInput('synthetic', '{}', json.dumps(visual), 'null', True, '', '',
                                       catalog_product_names=names)
        proposal = plan_visualization_changes(inputs)
        self.assertTrue(proposal.optional_invalid)
        self.assertEqual(proposal.mutations, ())
        diagram = {'should_generate': True, 'title': 'Process', 'nodes': [
            {'id': 'a', 'label': 'Synthetic product performs an unverified operation'}]}
        inputs = VisualComparisonInput('synthetic', json.dumps(diagram), 'null', 'null', True, '', '',
                                       catalog_product_names=names)
        proposal = plan_visualization_changes(inputs)
        self.assertTrue(proposal.diagram_rejected)
        self.assertEqual(proposal.mutations, ())

    def test_general_workflow_survives_removal_of_unverified_recommended_product(self):
        visual = {'type': 'workflow', 'title': 'General workflow', 'mermaid_code': 'flowchart LR; A-->B',
                  'recommended_approach': {'product_name': self.product.name,
                                           'description': 'Unverified capability'}}
        inputs = VisualComparisonInput('synthetic', '{}', json.dumps(visual), 'null', True, '', '',
                                       catalog_product_names=(self.product.name,))
        proposal = plan_visualization_changes(inputs)
        self.assertTrue(proposal.product_details_removed)
        self.assertFalse(proposal.optional_invalid)
        result = json.loads(proposal.mutations[0].specification_json)
        self.assertEqual(result['mermaid_code'], visual['mermaid_code'])
        self.assertNotIn('recommended_approach', result)

    def test_approved_claim_and_general_workflow_are_preserved(self):
        provider_claim = {key: value for key, value in self.claim.items() if key != 'product_name'}
        result = validate_capability_claims({'product_fit': {'matched_products': [{'product_name': self.product.name,
            'fit_classification': 'direct_fit', 'capability_claims': [provider_claim]}]}}, load_approved_catalog())
        visual = {'type': 'workflow', 'title': 'General process', 'product_claims': [self.claim]}
        proposal = plan_visualization_changes(self.inputs(visual, fit=result['product_fit']))
        self.assertFalse(proposal.optional_invalid)
        self.assertEqual(json.loads(proposal.mutations[0].specification_json), visual)
        altered = {'type': 'workflow', 'title': 'General process',
                   'product_claims': [{**self.claim, 'unverified_detail': 'invented'}]}
        self.assertTrue(plan_visualization_changes(self.inputs(altered, fit=result['product_fit'])).optional_invalid)
        altered = {'type': 'workflow', 'title': 'Unverified product functionality', 'product_claims': [self.claim]}
        self.assertTrue(plan_visualization_changes(self.inputs(altered, fit=result['product_fit'])).optional_invalid)
        general = plan_visualization_changes(self.inputs({'type': 'workflow', 'title': 'General process'}))
        self.assertEqual(len(general.mutations), 1)

    def test_general_intent_orchestrator_uses_shared_structured_boundary(self):
        visitor = Visitor.objects.create(full_name='Synthetic visitor', company_name='Example')
        session = VisitorSession.objects.create(visitor=visitor)
        conversation = Conversation.objects.create(visitor=visitor, session=session)
        response = {'reply': 'General operational advice', 'stage': 'solution', 'context_state': {},
            'product_fit': {'status': 'not_applicable'}, 'visual_representation': {'type': 'workflow',
            'title': 'General process', 'nodes': [{'product_claims': [self.claim]}]}}
        info = {'intent': IntentType.GENERAL_KNOWLEDGE, 'domain': 'warehouse'}
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', return_value=(response, None, [])), \
             patch('apps.ai.service.intent_classifier.classify', return_value=info):
            result = ai_orchestrator.process_turn(conversation, 'Visualize the workflow')
        self.assertIsNone(result['visual_representation'])
        self.assertEqual(result['visualization_status'], 'unavailable')
        self.assertFalse(GeneratedDiagram.objects.filter(conversation=conversation).exists())

    def test_general_intent_catalog_claim_is_suppressed_in_persisted_diagram(self):
        visitor = Visitor.objects.create(full_name='Synthetic visitor', company_name='Example')
        session = VisitorSession.objects.create(visitor=visitor)
        conversation = Conversation.objects.create(visitor=visitor, session=session)
        response = {'reply': 'General operational advice', 'stage': 'solution', 'context_state': {},
            'product_fit': {'status': 'not_applicable'}, 'diagram': {'should_generate': True,
            'title': 'Process', 'nodes': [{'id': 'a', 'label': 'Synthetic product does an imaginary operation'}]}}
        info = {'intent': IntentType.GENERAL_KNOWLEDGE, 'domain': 'warehouse'}
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', return_value=(response, None, [])), \
             patch('apps.ai.service.intent_classifier.classify', return_value=info):
            result = ai_orchestrator.process_turn(conversation, 'Explain the workflow')
        self.assertEqual(result['diagram'], {})
        self.assertEqual(result['visualization_status'], 'unavailable')
        self.assertFalse(GeneratedDiagram.objects.filter(conversation=conversation).exists())

    def test_conditional_capability_must_carry_its_documented_limitation(self):
        self.capability.limitations = 'Synthetic limitation'
        self.capability.save(update_fields=['limitations'])
        provider_claim = {key: value for key, value in self.claim.items() if key != 'product_name'}
        result = validate_capability_claims({'product_fit': {'matched_products': [{'product_name': self.product.name,
            'fit_classification': 'direct_fit', 'capability_claims': [provider_claim]}]}}, load_approved_catalog())
        visual = {'type': 'workflow', 'title': 'General process', 'product_claims': [self.claim]}
        self.assertTrue(plan_visualization_changes(self.inputs(visual, fit=result['product_fit'])).optional_invalid)
        visual['product_claims'] = [{**self.claim, 'status': 'conditional', 'limitations': 'Synthetic limitation'}]
        self.assertFalse(plan_visualization_changes(self.inputs(visual, fit=result['product_fit'])).optional_invalid)

    def test_unknown_product_and_indirect_claims_are_blocked_across_fields(self):
        for visual in (
            {'type': 'chart', 'title': 'UnknownWMS automates customs clearance'},
            {'type': 'workflow', 'title': 'General workflow', 'description': 'Our product guarantees zero defects'},
            {'type': 'workflow', 'title': 'General workflow', 'nodes': [{'id': 'a', 'label': 'AcmeTool integrates with SAP'}]},
            {'type': 'chart', 'title': 'Cost & ROI Comparison', 'data': [{'label': 'Savings', 'value': 230000}]},
        ):
            with self.subTest(visual=visual):
                proposal = plan_visualization_changes(self.inputs(visual))
                self.assertTrue(proposal.optional_invalid)
                self.assertEqual(proposal.mutations, ())
        diagram = {'should_generate': True, 'title': 'Process',
                   'nodes': [{'id': 'a', 'label': 'CAL-X supports automated billing'}]}
        proposal = plan_visualization_changes(self.inputs(None, diagram=diagram))
        self.assertTrue(proposal.diagram_rejected)
        self.assertEqual(proposal.mutations, ())

    def test_controlled_schema_strips_arbitrary_metadata_and_unverified_unknown_approach(self):
        visual = {
            'type': 'workflow', 'title': 'General workflow', 'mermaid_code': 'flowchart LR; A-->B',
            'metadata': {'unlisted_notes': 'Should be stripped'},
            'recommended_approach': {'product_name': 'UnknownWMS', 'description': 'Automates everything'},
        }
        diagram = {
            'should_generate': True, 'title': 'General process',
            'nodes': [{'id': 'a', 'label': 'Dock Receiving', 'unlisted_meta': 'ignored'}],
            'edges': [{'id': 'e1', 'source': 'a', 'target': 'b', 'extra': 'ignored'}],
            'summary': 'General workflow summary',
        }
        proposal = plan_visualization_changes(self.inputs(visual, diagram=diagram))
        self.assertFalse(proposal.optional_invalid)
        self.assertFalse(proposal.diagram_rejected)
        self.assertTrue(proposal.product_details_removed)
        diag_spec = json.loads(proposal.mutations[0].specification_json)
        self.assertNotIn('unlisted_meta', diag_spec['nodes'][0])
        self.assertNotIn('extra', diag_spec['edges'][0])
        vis_spec = json.loads(proposal.mutations[1].specification_json)
        self.assertNotIn('metadata', vis_spec)
        self.assertNotIn('recommended_approach', vis_spec)
        self.assertEqual(vis_spec['mermaid_code'], 'flowchart LR; A-->B')
