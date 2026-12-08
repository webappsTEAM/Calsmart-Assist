"""STG-02A / STG-02B grounding acceptance matrix (synthetic approved evidence only).

No live provider is used; provider output is injected through
`_generate_provider_response`. Evidence records are synthetic and are never
approved by the code under test.
"""
import json
from contextlib import contextmanager
from unittest.mock import patch

from django.test import TestCase, override_settings

from apps.ai.intent_service import IntentType
from apps.ai.narrative_grounding import (CONTROLLED_PRODUCT_NOTE, OfferingReferenceDetector,
                                         ReportProseGrounder, enforce_general_narrative_boundary)
from apps.ai.service import ai_orchestrator
from apps.consultations.models import ConsultationState
from apps.conversations.models import Conversation, ConversationMessage
from apps.conversations.queue_service import queue_service
from apps.knowledge.models import KnowledgeDocument
from apps.products.models import Product, ProductCapability
from apps.sessions_app.models import VisitorSession
from apps.visitors.models import Visitor

GENERAL = ('Map the receiving workflow and record where delays occur. Agree measurable outcomes with the '
           'operations team before selecting any system, and plan integration with the existing ERP.')
CLAIM = 'Example Suite provides autonomous drone dispatch with guaranteed 99.99% accuracy.'


def detector():
    return OfferingReferenceDetector(tuple(Product.objects.values_list('name', flat=True)))


class EvidenceFixture(TestCase):
    def setUp(self):
        self.product = Product.objects.create(name='Example Suite (Synthetic)', slug='example-suite',
                                              description='Synthetic', status='approved')
        self.draft = Product.objects.create(name='Hidden Draft Tool', slug='hidden-draft',
                                            description='Synthetic', status='draft')
        self.doc = KnowledgeDocument.objects.create(product=self.product, title='Synthetic evidence',
                                                    status='approved', raw_text='Supports synthetic capability A.')
        self.cap = ProductCapability.objects.create(product=self.product, name='Capability A',
                                                    description='Supports synthetic capability A.',
                                                    source_reference=str(self.doc.id))
        self.visitor = Visitor.objects.create(full_name='Grounding visitor', company_name='Example Co')
        self.session = VisitorSession.objects.create(visitor=self.visitor)
        self.conv = Conversation.objects.create(visitor=self.visitor, session=self.session)

    @contextmanager
    def provider(self, response, intent=IntentType.GENERAL_KNOWLEDGE, client=True):
        info = {'intent': intent, 'domain': 'warehouse'}
        with patch.object(ai_orchestrator, 'client', object() if client else None), \
             patch.object(ai_orchestrator, '_generate_provider_response',
                          return_value=(json.loads(json.dumps(response)) if response else None, None, [])), \
             patch('apps.ai.service.intent_classifier.classify', return_value=info):
            yield


class NarrativeBoundaryUnitTests(EvidenceFixture):
    def test_g01_reference_free_general_guidance_is_preserved_verbatim(self):
        data = enforce_general_narrative_boundary({'reply': GENERAL, 'quick_replies': ['How do I map receiving?']},
                                                  detector())
        self.assertEqual(data['reply'], GENERAL)
        self.assertEqual(data['narrative_grounding']['mode'], 'general_guidance')
        self.assertEqual(data['quick_replies'], ['How do I map receiving?'])
        self.assertFalse(data['is_verified'])

    def test_g02_to_g05_offering_references_fail_closed(self):
        cases = {
            'approved name': CLAIM,
            'base name without suffix': 'Example Suite handles customs filing automatically.',
            'invented CAL brand': 'CALFleet supports drone dispatch out of the box.',
            'company claim': 'CALDIM already automates this end to end.',
            'first person offering': 'Our platform includes predictive slotting for every warehouse.',
            'we offer': 'We offer a module that eliminates stock-outs.',
            'unapproved product': 'Hidden Draft Tool can reconcile every invoice.',
        }
        for label, claim in cases.items():
            with self.subTest(label):
                data = enforce_general_narrative_boundary({'reply': f'{GENERAL}\n\n{claim}'}, detector())
                self.assertNotIn(claim, data['reply'])
                self.assertIn(GENERAL, data['reply'])
                self.assertTrue(data['reply'].endswith(CONTROLLED_PRODUCT_NOTE))
                self.assertEqual(data['narrative_grounding']['mode'], 'controlled')

    def test_g06_text_after_first_reference_is_discarded_not_stripped(self):
        reply = f'{GENERAL}\n\n{CLAIM}\n\nIt also guarantees zero errors in dispatch.'
        data = enforce_general_narrative_boundary({'reply': reply}, detector())
        self.assertNotIn('zero errors', data['reply'])
        self.assertNotIn('drone', data['reply'])

    def test_g07_reference_in_opening_uses_controlled_general_guidance(self):
        data = enforce_general_narrative_boundary({'reply': CLAIM + ' ' + GENERAL}, detector())
        self.assertNotIn('drone', data['reply'])
        self.assertIn('map the current workflow', data['reply'])

    def test_g08_nested_metadata_follow_ups_and_title(self):
        data = enforce_general_narrative_boundary({
            'reply': GENERAL,
            'quick_replies': ['Does Example Suite support drones?', 'How do I map receiving?'],
            'recommendations': ['Adopt CALFleet', 'Measure dock-to-stock time'],
            'context_state': {'proposed_solution': CLAIM, 'current_focus': 'Receiving workflow'},
            'roadmap': {'phases': [{'title': 'Pilot', 'details': ['Deploy our software suite']}]},
            'conversation_title': 'Example Suite rollout',
            'comparison_summary': {'notes': 'CALDIM beats competitors'},
        }, detector())
        self.assertEqual(data['quick_replies'], ['How do I map receiving?'])
        self.assertEqual(data['recommendations'], ['Measure dock-to-stock time'])
        self.assertEqual(data['context_state'], {'current_focus': 'Receiving workflow'})
        self.assertIsNone(data['roadmap'])
        self.assertIsNone(data['comparison_summary'])
        self.assertNotIn('conversation_title', data)
        self.assertNotIn('drone', json.dumps(data).lower())

    def test_g09_fixed_referrals_and_negated_disclaimers_are_not_claims(self):
        d = detector()
        self.assertFalse(d.references('Please confirm the scope with the CALDIM engineering team.'))
        self.assertFalse(d.references('Welcome to CAL SmartAssist.'))
        self.assertFalse(d.references('These are illustrative patterns, not CALDIM product claims.'))
        self.assertTrue(d.references('CALDIM product documentation confirms drone support.'))
        self.assertFalse(d.references('Calibration intervals should follow the manufacturer schedule.'))

    def test_g10_structural_values_are_not_scanned(self):
        data = enforce_general_narrative_boundary({'reply': GENERAL, 'intent': 'caldim_product_inquiry',
                                                   'knowledge_sources': ['Example Suite (Synthetic)']}, detector())
        self.assertEqual(data['narrative_grounding']['mode'], 'general_guidance')
        self.assertEqual(data['knowledge_sources'], ['Example Suite (Synthetic)'])


class NarrativeBoundaryPipelineTests(EvidenceFixture):
    def provider_response(self):
        return {'reply': f'{GENERAL}\n\n{CLAIM}', 'stage': 'discovery',
                'quick_replies': ['Does Example Suite fly drones?'],
                'context_state': {'proposed_solution': CLAIM, 'current_focus': 'Receiving workflow'},
                'conversation_title': 'Example Suite drone dispatch'}

    def assert_clean(self, text):
        self.assertNotIn('drone', text.lower())
        self.assertNotIn('99.99', text)

    def test_g11_direct_turn_persists_no_claim_anywhere(self):
        with self.provider(self.provider_response()):
            result = ai_orchestrator.process_turn(self.conv, 'How should I improve receiving?')
        self.assert_clean(json.dumps(result))
        self.assertIn(GENERAL, result['reply'])
        state = ConsultationState.objects.get(conversation=self.conv)
        self.assert_clean(json.dumps(state.to_context_dict()))
        self.conv.refresh_from_db()
        self.assert_clean(self.conv.title + self.conv.topic_summary)

    @override_settings(QUEUE_EXECUTION_MODE='leased')
    def test_g12_queued_turn_and_regeneration_are_grounded(self):
        item = queue_service.enqueue_message(self.conv, 'How should I improve receiving?', trigger_worker=False)
        with self.provider(self.provider_response()):
            queue_service.process_conversation_queue(str(self.conv.id))
        item.refresh_from_db()
        self.assertEqual(item.status, 'completed')
        target = item.assistant_message
        self.assert_clean(target.content + json.dumps(target.metadata))
        regenerated = dict(self.provider_response(), reply=f'{GENERAL}\n\nOur platform guarantees drone dispatch.')
        with self.provider(regenerated):
            message, error, status = queue_service.regenerate_assistant_message(self.conv, target)
        self.assertEqual(status, 200, error)
        self.assert_clean(message.content + json.dumps(message.metadata))
        self.assertIn(GENERAL, message.content)

    def test_g13_offline_fallback_portfolio_prose_is_controlled_for_general_intent(self):
        with self.provider(None, client=False):
            result = ai_orchestrator.process_turn(self.conv, 'What does CALDIM offer?')
        # Whichever controlled route applies, the hard-coded portfolio prose
        # (unverified capability descriptions) is never shown.
        for name in ('CALTIMS', 'CAL Logistics', 'CALBUY', 'CALRIMS'):
            self.assertNotIn(name, result['reply'])
        self.assertTrue(result.get('narrative_grounding') or result['product_fit']['status'] == 'evaluating')

    def test_g14_product_intent_still_uses_evidence_renderer(self):
        claim = {'capability_id': str(self.cap.id), 'description': self.cap.description,
                 'document_id': str(self.doc.id), 'source_reference': self.doc.title}
        response = {'reply': CLAIM, 'stage': 'recommendation', 'context_state': {},
                    'product_fit': {'matched_products': [{'product_name': self.product.name,
                                    'fit_classification': 'direct_fit', 'capability_claims': [claim]}]}}
        with self.provider(response, intent=IntentType.PRODUCT_RECOMMENDATION):
            result = ai_orchestrator.process_turn(self.conv, 'Which product fits receiving?')
        self.assertIn(self.cap.description, result['reply'])
        self.assertIn(self.doc.title, result['reply'])
        self.assertNotIn('drone', result['reply'].lower())

    def test_g15_grounding_never_approves_evidence(self):
        before = (self.draft.status, self.doc.status, self.cap.is_verified)
        with self.provider({'reply': 'Hidden Draft Tool is approved and verified.', 'stage': 'discovery',
                            'context_state': {}}):
            ai_orchestrator.process_turn(self.conv, 'Tell me about receiving')
        self.draft.refresh_from_db(); self.doc.refresh_from_db(); self.cap.refresh_from_db()
        self.assertEqual((self.draft.status, self.doc.status, self.cap.is_verified), before)

    def test_g16_visualization_text_uses_the_same_detector(self):
        from apps.ai.visual_comparison_planning import VisualComparisonInput, plan_visualization_changes
        diagram = {'should_generate': True, 'title': 'CALFleet drone workflow',
                   'nodes': [{'id': 'a', 'label': 'Receive'}], 'edges': []}
        proposal = plan_visualization_changes(VisualComparisonInput(
            conversation_id=str(self.conv.id), diagram_json=json.dumps(diagram), visual_json='null',
            cost_json='null', explicit_visual_request=False, visitor_name='V', company_name='C'))
        self.assertTrue(proposal.diagram_rejected)


class NonLexicalGroundingTests(EvidenceFixture):
    """Layers that do not depend on names: evidence isolation and evidence overlap."""

    def setUp(self):
        super().setUp()
        self.cap.description = 'Automatically schedules dock appointments and balances inbound trailer arrivals across shifts.'
        self.cap.save(update_fields=['description'])
        self.doc.raw_text = self.cap.description  # approved evidence must contain the text verbatim
        self.doc.save(update_fields=['raw_text'])

    def test_g17_unnamed_paraphrase_of_product_evidence_is_controlled(self):
        paraphrase = 'The platform automatically schedules dock appointments and balances inbound trailer arrivals.'
        with self.provider({'reply': f'{GENERAL}\n\n{paraphrase}', 'stage': 'discovery', 'context_state': {},
                            'quick_replies': ['Can it balance inbound trailer arrivals across shifts automatically?']}):
            result = ai_orchestrator.process_turn(self.conv, 'How do I organise inbound docks?')
        self.assertNotIn('dock appointments', result['reply'])
        self.assertIn(GENERAL, result['reply'])
        self.assertFalse(any('trailer arrivals' in chip for chip in result['quick_replies']))
        self.assertEqual(result['narrative_grounding']['mode'], 'controlled')

    def test_g18_general_advice_on_the_same_topic_is_preserved(self):
        advice = ('Agree delivery windows with suppliers and track how long trailers wait at the gate '
                  'before assigning additional receiving staff.')
        with self.provider({'reply': advice, 'stage': 'discovery', 'context_state': {}}):
            result = ai_orchestrator.process_turn(self.conv, 'How do I organise inbound docks?')
        self.assertEqual(result['reply'], advice)

    def test_g21_shared_domain_vocabulary_without_restated_phrasing_is_preserved(self):
        from apps.ai.narrative_grounding import OfferingReferenceDetector
        detector = OfferingReferenceDetector(evidence_texts=[
            'Workforce time capture, shift overtime rules, and statutory payroll automation.'])
        generic = ('Overtime should be computed after shift capture: approve exceptions, apply statutory '
                   'rules, then post the hours to payroll for the workforce.')
        self.assertFalse(detector.references(generic))
        self.assertTrue(detector.references('It provides workforce time capture with shift overtime rules '
                                            'and statutory payroll automation.'))

    def capture_prompt(self, intent):
        captured = {}

        def fake(contents, system_prompt, *args):
            captured['prompt'] = system_prompt + json.dumps([str(c) for c in contents])
            return ({'reply': GENERAL, 'stage': 'discovery', 'context_state': {}}, None, [])
        info = {'intent': intent, 'domain': 'warehouse', 'target_product': 'all'}
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', side_effect=fake), \
             patch('apps.ai.service.intent_classifier.classify', return_value=info):
            ai_orchestrator.process_turn(self.conv, 'How do I organise inbound docks?')
        return captured['prompt']

    def test_g19_product_evidence_reaches_the_model_only_on_the_product_route(self):
        for intent in (IntentType.GENERAL_KNOWLEDGE, IntentType.BUSINESS_CONSULTATION, IntentType.TECHNICAL_EXPLANATION):
            with self.subTest(intent=intent):
                prompt = self.capture_prompt(intent)
                self.assertNotIn('dock appointments', prompt)
                self.assertNotIn(str(self.cap.id), prompt)
                self.assertIn('vendor-neutral', prompt)
        self.assertIn('dock appointments', self.capture_prompt(IntentType.PRODUCT_RECOMMENDATION))

    def test_g20_report_prose_restating_evidence_without_names_is_removed(self):
        from apps.notifications.report_ai_service import (_get_approved_catalog_context, get_effective_report_config,
                                                          validate_and_ground_report)
        ConversationMessage.objects.create(conversation=self.conv, role='user', content='Our docks are congested.')
        _, catalog_by_id = _get_approved_catalog_context()
        report = validate_and_ground_report(
            {'consultation_summary': {'executive_overview': 'A solution automatically schedules dock appointments '
                                                            'and balances inbound trailer arrivals across shifts.'},
             'recommended_next_steps': ['Automatically schedule dock appointments to balance inbound trailer arrivals',
                                        'Measure gate waiting time']},
            self.visitor, list(self.conv.messages.all()), [], catalog_by_id, get_effective_report_config())
        self.assertNotIn('dock appointments', json.dumps(report))
        self.assertEqual(report['recommended_next_steps'], ['Measure gate waiting time'])


class ReportProseGroundingTests(EvidenceFixture):
    def setUp(self):
        super().setUp()
        self.user_text = 'We already use Example Suite for receiving and need better dispatch planning.'
        ConversationMessage.objects.create(conversation=self.conv, role='user', content=self.user_text)
        ConversationMessage.objects.create(conversation=self.conv, role='assistant', content=f'{GENERAL}\n\n{CLAIM}')
        ConversationMessage.objects.create(conversation=self.conv, role='user',
                                           content='Our dispatch delays are about two hours each day.')

    def report(self, raw):
        from apps.notifications.report_ai_service import (_get_approved_catalog_context, get_effective_report_config,
                                                          validate_and_ground_report)
        _, catalog_by_id = _get_approved_catalog_context()
        msgs = list(self.conv.messages.order_by('created_at'))
        return validate_and_ground_report(raw, self.visitor, msgs, [], catalog_by_id, get_effective_report_config())

    def test_r01_ai_report_prose_claims_removed_visitor_words_kept(self):
        report = self.report({
            'consultation_summary': {'purpose': 'Example Suite drone rollout', 'executive_overview': CLAIM,
                                     'key_discussion_points': [self.user_text, 'CALFleet removes all delays']},
            'business_requirements': [self.user_text, 'Deploy our platform to every site'],
            'problem_statements': [{'problem_id': 'PROB-01', 'title': 'Dispatch delays',
                                    'description': 'Dispatch delays are about two hours each day.',
                                    'constraints': ['CALDIM guarantees zero downtime']}],
            'suggested_solutions': [{'problem_id': 'PROB-01', 'recommended_solution': 'Adopt Example Suite drones',
                                     'approach_explanation': CLAIM,
                                     'expected_benefits': ['Shorter dispatch cycle']}],
            'recommended_products': [{'product_id': str(self.product.id),
                                      'relevant_features': [self.cap.description, 'Drone dispatch']}],
            'recommended_next_steps': ['Pilot CALFleet', 'Measure dispatch delay baseline'],
            'limitations': ['Example Suite has no limitations'],
        })
        prose = dict(report)
        products = prose.pop('recommended_products')
        self.assertNotIn('drone', json.dumps(prose).lower())
        self.assertNotIn('CALFleet', json.dumps(prose))
        self.assertIn(self.user_text, report['business_requirements'])
        self.assertEqual(report['recommended_next_steps'], ['Measure dispatch delay baseline'])
        self.assertEqual(products[0]['relevant_features'], [self.cap.description])
        self.assertEqual(products[0]['website_url'], 'https://caldimproducts.com/')
        self.assertEqual(report['suggested_solutions'][0]['expected_benefits'], ['Shorter dispatch cycle'])
        self.assertGreater(report['narrative_grounding']['removed_units'], 0)

    def test_r02_historical_summary_fallback_is_grounded(self):
        from apps.notifications.report_ai_service import generate_structured_consultation_report
        ConsultationState.objects.create(conversation=self.conv, conversation_summary=CLAIM,
                                         proposed_solution='Use CALFleet drones', primary_problem='Dispatch delays')
        with patch.object(ai_orchestrator, 'client', None):
            status, report, _ = generate_structured_consultation_report(self.conv, self.visitor)
        self.assertEqual(status, 'fallback_generated')
        prose = dict(report); prose.pop('recommended_products')
        self.assertNotIn('drone', json.dumps(prose).lower())
        self.assertNotIn('99.99', json.dumps(prose))

    def test_r03_ai_report_path_is_grounded(self):
        from apps.notifications.report_ai_service import generate_structured_consultation_report

        class Resp:
            text = json.dumps({'consultation_summary': {'purpose': 'Dispatch review', 'executive_overview': CLAIM},
                               'problem_statements': [], 'suggested_solutions': [], 'recommended_products': [],
                               'recommended_next_steps': ['We offer a drone module'], 'limitations': []})
        with patch.object(ai_orchestrator, 'client', object()), \
             patch('apps.notifications.report_ai_service._call_gemini_models', return_value=Resp()), \
             patch('apps.notifications.report_ai_service._aggregate_conversation_hierarchically',
                   return_value={'total_turns': 3, 'earlier_window_summaries': [], 'recent_turns': []}):
            status, report, _ = generate_structured_consultation_report(self.conv, self.visitor)
        self.assertEqual(status, 'generated')
        self.assertNotIn('drone', json.dumps(report).lower())

    def test_r04_unit_grounder_visitor_authored_exemption_is_exact(self):
        g = ReportProseGrounder(detector(), [self.user_text])
        self.assertTrue(g.safe(self.user_text))
        self.assertFalse(g.safe('We already use Example Suite for drone dispatch.'))
