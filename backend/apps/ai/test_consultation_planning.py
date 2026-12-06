import json
from dataclasses import FrozenInstanceError
from unittest.mock import patch
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from apps.ai.consultation_planning import (ConsultationPlanningInput, snapshot_consultation_state,
    plan_consultation_changes, apply_consultation_proposal)
from apps.ai.intent_service import OrchestrationIntent
from apps.ai.service import ai_orchestrator
from apps.ai.turn_contracts import StagedTurnResult
from apps.consultations.models import ConsultationState
from apps.conversations.models import Conversation
from apps.sessions_app.models import VisitorSession
from apps.visitors.models import Visitor


class ConsultationPlannerTests(TestCase):
    def setUp(self):
        self.visitor = Visitor.objects.create(full_name='Example', company_name='Example')
        self.session = VisitorSession.objects.create(visitor=self.visitor)
        self.conversation = Conversation.objects.create(visitor=self.visitor, session=self.session)

    def inputs(self, state, response=None, intent=None, domains=None, facts=None, visual=False, orchestration='FOLLOW_UP'):
        return ConsultationPlanningInput(
            state=snapshot_consultation_state(state),
            validated_response_json=json.dumps(response or {}), intent_info_json=json.dumps(intent or {}),
            orchestration_intent=orchestration, established_domains_json=json.dumps(domains or {}),
            raw_facts_json=json.dumps(facts or []), explicit_visual_request=visual,
        )

    def test_existing_state_update_is_pure_and_not_applied_until_explicit_application(self):
        state = ConsultationState.objects.create(conversation=self.conversation, current_focus='Old', core_pain_point='Keep me')
        inputs = self.inputs(state, {'stage':'diagnosis', 'context_state': {'current_focus':'New', 'industry':'Manufacturing'}})
        with CaptureQueriesContext(connection) as queries:
            proposal = plan_consultation_changes(inputs)
        self.assertEqual(len(queries), 0)
        self.assertFalse(proposal.create)
        self.assertEqual(proposal.current_focus, 'New')
        state.refresh_from_db(); self.assertEqual(state.current_focus, 'Old')
        with self.assertRaises(FrozenInstanceError): proposal.current_focus = 'Changed'
        self.assertIs(StagedTurnResult('fingerprint', 'reply', consultation=proposal).consultation, proposal)
        apply_consultation_proposal(proposal, state)
        state.refresh_from_db()
        self.assertEqual((state.current_focus, state.discovered_industry, state.current_phase), ('New', 'Manufacturing', 'diagnosis'))
        self.assertEqual(state.core_pain_point, 'Keep me')

    def test_missing_state_proposes_creation_without_creating_it(self):
        state = ConsultationState(conversation=self.conversation)
        proposal = plan_consultation_changes(self.inputs(state, {'stage':'discovery', 'context_state':{}}))
        self.assertTrue(proposal.create)
        self.assertFalse(ConsultationState.objects.filter(conversation=self.conversation).exists())
        apply_consultation_proposal(proposal, state)
        self.assertTrue(ConsultationState.objects.filter(conversation=self.conversation).exists())

    def test_empty_fields_preserve_existing_values_and_zero_phase(self):
        state = ConsultationState.objects.create(conversation=self.conversation, current_focus='Existing',
                                                  primary_problem='Existing problem', active_roadmap_phase=2,
                                                  functional_modules=['Existing module'])
        proposal = plan_consultation_changes(self.inputs(state, {'context_state': {'current_focus':'', 'primary_problem':''},
                                                                  'active_roadmap_phase':0, 'functional_modules':[]}))
        self.assertEqual(proposal.current_focus, 'Existing')
        self.assertEqual(proposal.primary_problem, 'Existing problem')
        self.assertEqual(proposal.active_roadmap_phase, 2)
        self.assertEqual(json.loads(proposal.functional_modules_json), ['Existing module'])

    def test_domain_ledger_product_fit_roadmap_and_visual_rules(self):
        old_domain = {'type':'domain_context', 'domain':'workforce', 'primary_problem':'Shift delays'}
        other = {'type':'note', 'value':'Retain'}
        state = ConsultationState.objects.create(conversation=self.conversation, active_roadmap_phase=3,
                                                 facts=[other, old_domain], generated_visualizations=['workflow'])
        response = {'stage':'discovery', 'context_state':{'primary_problem':'Stock variance'},
                    'product_fit':{'status':'evaluating'}, 'roadmap':{'phases':[{'name':'Phase 1'}]},
                    'visual_representation':{'type':'architecture'}}
        intent = {'domain':'warehouse', 'domain_label':'Warehouse'}
        proposal = plan_consultation_changes(self.inputs(state, response, intent, {'workforce':old_domain},
                                                         [other, old_domain], True, OrchestrationIntent.NEW_DOMAIN))
        self.assertIsNone(proposal.active_roadmap_phase)
        self.assertEqual(proposal.product_fit_status, 'pending')
        self.assertEqual(json.loads(proposal.normalized_product_fit_json)['status'], 'pending')
        self.assertEqual(json.loads(proposal.implementation_roadmap_json), [{'name':'Phase 1'}])
        self.assertEqual(json.loads(proposal.generated_visualizations_json), ['workflow', 'architecture'])
        self.assertEqual([f.get('domain') for f in json.loads(proposal.facts_json)[1:]], ['workforce', 'warehouse'])
        hidden = plan_consultation_changes(self.inputs(state, response, intent, {'workforce':old_domain},
                                                       [other, old_domain], False, OrchestrationIntent.NEW_DOMAIN))
        self.assertEqual(json.loads(hidden.generated_visualizations_json), ['workflow'])

    def test_real_orchestrator_invokes_planner_and_applier(self):
        import apps.ai.consultation_planning as planning
        with patch.object(ai_orchestrator, 'client', None), \
             patch.object(planning, 'plan_consultation_changes', wraps=plan_consultation_changes) as plan, \
             patch.object(planning, 'apply_consultation_proposal', wraps=apply_consultation_proposal) as apply:
            result = ai_orchestrator.process_turn(self.conversation, 'Our factory needs help improving warehouse tracking.')
        self.assertTrue(plan.called)
        self.assertTrue(apply.called)
        state = ConsultationState.objects.get(conversation=self.conversation)
        self.assertEqual(state.current_phase, result.get('stage', 'discovery'))
