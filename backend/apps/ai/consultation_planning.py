"""Pure consultation-state calculation and explicit legacy-path application.

The application function relies on its caller for authorization and transaction
ownership; it is not the eventual revalidating staged-turn commit.
"""
import json
from dataclasses import dataclass
from apps.ai.intent_service import DomainType, OrchestrationIntent
from apps.ai.turn_contracts import ConsultationMutationProposal, ConsultationSnapshot, ImmutableContract, model_values


@dataclass(frozen=True, repr=False)
class ConsultationPlanningInput(ImmutableContract):
    state: ConsultationSnapshot
    validated_response_json: str
    intent_info_json: str
    orchestration_intent: str
    established_domains_json: str
    raw_facts_json: str
    explicit_visual_request: bool


def snapshot_consultation_state(state):
    """Copy an already-loaded model for the legacy adapter; performs no query."""
    return ConsultationSnapshot(
        exists=not state._state.adding,
        values=model_values(state),
        json_fields=tuple((field.name, json.dumps(field.value_from_object(state), ensure_ascii=False))
                          for field in state._meta.concrete_fields if field.get_internal_type() == 'JSONField'),
    )


def plan_consultation_changes(inputs: ConsultationPlanningInput) -> ConsultationMutationProposal:
    """Calculate the same consultation updates from immutable values, without I/O."""
    state = {
        'current_phase': 'discovery', 'discovered_industry': '', 'current_focus': '',
        'known_so_far': '', 'still_to_clarify': '', 'business_domain': '', 'primary_problem': '',
        'user_requirements': [], 'identified_constraints': [], 'proposed_solution': '',
        'functional_modules': [], 'active_roadmap_phase': None, 'unresolved_questions': [],
        'conversation_summary': '', 'facts': [], 'product_fit_status': 'pending',
        'product_fit_title': 'Pending discovery',
        'product_fit_message': 'No product recommendation until requirements are clear.',
        'implementation_roadmap': [], 'selected_visualization': '', 'generated_visualizations': [],
    }
    state.update(dict(inputs.state.values))
    state.update((key, json.loads(value)) for key, value in inputs.state.json_fields)
    response = json.loads(inputs.validated_response_json)
    intent = json.loads(inputs.intent_info_json)
    domains = json.loads(inputs.established_domains_json)
    raw_facts = json.loads(inputs.raw_facts_json)
    context = response.get('context_state', {})
    state['current_phase'] = response.get('stage', 'discovery')
    for source, target in (('industry', 'discovered_industry'), ('current_focus', 'current_focus'),
                           ('known_so_far', 'known_so_far'), ('still_to_clarify', 'still_to_clarify')):
        if context.get(source): state[target] = context[source]
    domain = context.get('business_domain') or intent.get('domain')
    problem = context.get('primary_problem') or intent.get('actual_problem')
    requirements = context.get('user_requirements') or intent.get('functional_requirements')
    constraints = context.get('identified_constraints') or intent.get('technical_requirements')
    solution = context.get('proposed_solution') or intent.get('requested_solution')
    for key, value in (('business_domain', domain), ('primary_problem', problem),
                       ('user_requirements', requirements), ('identified_constraints', constraints),
                       ('proposed_solution', solution)):
        if value: state[key] = value
    for key in ('functional_modules', 'active_roadmap_phase', 'unresolved_questions', 'conversation_summary'):
        if response.get(key): state[key] = response[key]
    if domain and domain != DomainType.GENERAL:
        domains[domain] = {
            'type': 'domain_context', 'domain': domain,
            'domain_label': intent.get('domain_label', domain.replace('_', ' ').title()),
            'primary_problem': problem or state['primary_problem'] or '',
            'proposed_solution': solution or state['proposed_solution'] or '',
            'functional_modules': list(state['functional_modules'] or [])[:8],
        }
        state['facts'] = [f for f in raw_facts if not (isinstance(f, dict) and f.get('type') == 'domain_context')] + list(domains.values())[-8:]
        if inputs.orchestration_intent == OrchestrationIntent.NEW_DOMAIN:
            state['active_roadmap_phase'] = None
    product_fit = response.get('product_fit', {})
    if response.get('stage') == 'discovery' and product_fit.get('status') in ['evaluating', None]:
        product_fit['status'] = 'pending'
        if not product_fit.get('title'): product_fit['title'] = 'Pending discovery'
        if not product_fit.get('message'): product_fit['message'] = 'No product recommendation until requirements are clear.'
    for key, target in (('status', 'product_fit_status'), ('title', 'product_fit_title'), ('message', 'product_fit_message')):
        if product_fit.get(key): state[target] = product_fit[key]
    roadmap = response.get('roadmap', {})
    if roadmap and roadmap.get('phases'): state['implementation_roadmap'] = roadmap['phases']
    visual = response.get('visual_representation') if inputs.explicit_visual_request else None
    if visual:
        visual_type = visual.get('type', 'workflow')
        state['selected_visualization'] = visual_type
        generated = list(state['generated_visualizations'] or [])
        if visual_type not in generated: generated.append(visual_type)
        state['generated_visualizations'] = generated
    encode = lambda value: json.dumps(value, ensure_ascii=False)
    return ConsultationMutationProposal(
        create=not inputs.state.exists, current_phase=state['current_phase'],
        discovered_industry=state['discovered_industry'], current_focus=state['current_focus'],
        known_so_far=state['known_so_far'], still_to_clarify=state['still_to_clarify'],
        business_domain=state['business_domain'], primary_problem=state['primary_problem'],
        user_requirements_json=encode(state['user_requirements']), identified_constraints_json=encode(state['identified_constraints']),
        proposed_solution=state['proposed_solution'], functional_modules_json=encode(state['functional_modules']),
        active_roadmap_phase=state['active_roadmap_phase'], unresolved_questions_json=encode(state['unresolved_questions']),
        conversation_summary=state['conversation_summary'], facts_json=encode(state['facts']),
        product_fit_status=state['product_fit_status'], product_fit_title=state['product_fit_title'],
        product_fit_message=state['product_fit_message'], implementation_roadmap_json=encode(state['implementation_roadmap']),
        selected_visualization=state['selected_visualization'], generated_visualizations_json=encode(state['generated_visualizations']),
        normalized_product_fit_json=encode(product_fit),
    )


def apply_consultation_proposal(proposal: ConsultationMutationProposal, state):
    """Persist proposed values using an already-authorized, caller-owned state."""
    scalar_fields = ('current_phase', 'discovered_industry', 'current_focus', 'known_so_far', 'still_to_clarify',
                     'business_domain', 'primary_problem', 'proposed_solution', 'active_roadmap_phase',
                     'conversation_summary', 'product_fit_status', 'product_fit_title', 'product_fit_message',
                     'selected_visualization')
    json_fields = ('user_requirements', 'identified_constraints', 'functional_modules', 'unresolved_questions',
                   'facts', 'implementation_roadmap', 'generated_visualizations')
    for field in scalar_fields: setattr(state, field, getattr(proposal, field))
    for field in json_fields: setattr(state, field, json.loads(getattr(proposal, field + '_json')))
    state.save()
    return state
