"""STG-05: pure queue-metadata / roadmap / title planning and transitional application.

`prepare_queue_metadata_input` performs the only reads. `plan_queue_metadata` is
query-free and returns an immutable proposal. `apply_queue_metadata_proposal`
writes within the caller's authorized transaction; it is not a revalidating
staged commit, lease or worker fence.
"""
import json
import math
from dataclasses import dataclass
from typing import Optional

from django.core.exceptions import PermissionDenied
from django.db import transaction

from apps.ai.turn_contracts import ImmutableContract

# Only these AI-turn keys influence metadata/roadmap/title; nothing else is copied.
_TURN_KEYS = (
    'context_state', 'product_fit', 'stage', 'roadmap', 'quick_replies', 'intent', 'visitor_intent',
    'visitor_category', 'follow_up_offer_state', 'knowledge_sources', 'visual_inspection',
    'visualization_status', 'comparison_summary', 'customer_financial_statements',
    'visual_representation', 'diagram', 'cost_comparison', 'conversation_title',
    'product_scope', 'product_switch', 'product_context', 'speech_text', 'supporting_sources',
    'solution_recommendations', 'solution_plan', 'follow_up_question',
)
_FIT_STATUSES = ('fit_found', 'partial_fit', 'fit_with_customization', 'evaluating')
_TITLE_DEFAULT_MARKERS = ('Operations Consultation',)


@dataclass(frozen=True, repr=False)
class QueueMetadataInput(ImmutableContract):
    conversation_id: str
    sequence_number_json: str
    turn_json: str
    extra_metadata_json: str
    state_exists: bool
    state_industry: str
    state_focus: str
    state_known: str
    state_to_clarify: str
    state_phase: str
    state_fit_status: str
    state_fit_title: str
    state_fit_message: str
    visitor_industry: str
    conversation_title: str
    conversation_topic_summary: str
    update_title: bool


@dataclass(frozen=True, repr=False)
class QueueMetadataProposal(ImmutableContract):
    conversation_id: str
    metadata_json: str
    roadmap_json: Optional[str]   # None: leave the stored roadmap unchanged
    title: Optional[str]          # None: leave the title unchanged
    topic_summary: Optional[str]  # None: leave the topic summary unchanged


def is_default_title(title) -> bool:
    """Shared rule: only placeholder titles may be replaced by a generated title."""
    title = title or ''
    return title.startswith('New ') or any(m in title for m in _TITLE_DEFAULT_MARKERS) or title == 'New Consultation'


def _text(value):
    return '' if value is None else str(value)


def prepare_queue_metadata_input(conversation, ai_turn, sequence_number, extra_metadata=None,
                                 update_title=False) -> QueueMetadataInput:
    """Read the consultation state and conversation fields the planner needs."""
    from apps.consultations.models import ConsultationState
    state = ConsultationState.objects.filter(conversation=conversation).first()
    exists = state is not None
    if state is None:
        state = ConsultationState(conversation=conversation)  # unsaved: model defaults only
    turn = {key: ai_turn[key] for key in _TURN_KEYS if key in (ai_turn or {})}
    return QueueMetadataInput(
        conversation_id=str(conversation.id),
        sequence_number_json=json.dumps(sequence_number),
        turn_json=json.dumps(turn, ensure_ascii=False),
        extra_metadata_json=json.dumps(extra_metadata or {}, ensure_ascii=False),
        state_exists=exists,
        state_industry=_text(state.discovered_industry), state_focus=_text(state.current_focus),
        state_known=_text(state.known_so_far), state_to_clarify=_text(state.still_to_clarify),
        state_phase=_text(state.current_phase), state_fit_status=_text(state.product_fit_status),
        state_fit_title=_text(state.product_fit_title), state_fit_message=_text(state.product_fit_message),
        visitor_industry=_text(getattr(conversation.visitor, 'industry', '')),
        conversation_title=_text(conversation.title),
        conversation_topic_summary=_text(conversation.topic_summary),
        update_title=bool(update_title),
    )


def _chart_for(cost):
    traditional, alternative = cost.get('traditional_cost'), cost.get('caldim_solution_cost')
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0
               for v in (traditional, alternative)):
        return None  # A missing figure is unavailable, not a license to invent costs.
    financial_inputs = cost.get('financial_inputs')
    currency = financial_inputs.get('traditional_currency', 'INR') if isinstance(financial_inputs, dict) else 'INR'
    basis = (cost.get('provenance') or {}).get('verification_status')
    title = ('Illustrative Annual Cost Comparison' if basis == 'illustrative' else
             'Customer-provided Annual Cost Comparison' if basis == 'customer_reported' else
             'Annual Cost Comparison')
    return {
        'title': title, 'chart_type': 'bar',
        'primary_label': 'Traditional Manual Process', 'secondary_label': 'CALDIM Automated Solution',
        'unit': '₹ INR' if currency == 'INR' else currency,
        'data': [{'label': 'Annual Operational Cost', 'value': traditional, 'secondary_value': alternative}],
    }


def plan_queue_metadata(inputs: QueueMetadataInput) -> QueueMetadataProposal:
    """Calculate canonical assistant metadata, roadmap and title changes, without I/O."""
    turn = json.loads(inputs.turn_json)
    ctx = turn.get('context_state') or {}
    fit = turn.get('product_fit') or {}
    context_state = {
        'industry': ctx.get('industry') or inputs.state_industry or inputs.visitor_industry,
        'current_focus': ctx.get('current_focus') or inputs.state_focus or 'Operational Analysis',
        'known_so_far': ctx.get('known_so_far') or inputs.state_known or 'Discussing requirements',
        'still_to_clarify': ctx.get('still_to_clarify') or inputs.state_to_clarify or 'Operational workflow',
        'stage': turn.get('stage') or inputs.state_phase,
        'product_fit_status': fit.get('status') or inputs.state_fit_status or 'pending',
        'product_fit_title': fit.get('title') or inputs.state_fit_title or 'Pending discovery',
        'product_fit_message': (fit.get('message') or inputs.state_fit_message
                                or 'No product recommendation until requirements are clear.'),
    }
    roadmap = turn.get('roadmap') or {}
    roadmap_json = (json.dumps(roadmap['phases'], ensure_ascii=False)
                    if isinstance(roadmap, dict) and roadmap.get('phases') else None)

    metadata = {
        'sequence_number': json.loads(inputs.sequence_number_json),
        'quick_replies': turn.get('quick_replies', []),
        'phase': turn.get('stage', 'discovery'),
        'context_state': context_state,
        'intent': turn.get('intent', 'business_consultation'),
        'visitor_intent': turn.get('visitor_intent'),
        'visitor_category': turn.get('visitor_category'),
        'follow_up_offer_state': turn.get('follow_up_offer_state'),
        'knowledge_sources': turn.get('knowledge_sources', []),
    }
    for key in ('visual_inspection', 'visualization_status', 'comparison_summary', 'customer_financial_statements',
                'product_scope', 'product_switch', 'product_context', 'speech_text', 'supporting_sources',
                'solution_recommendations', 'solution_plan', 'follow_up_question'):
        if turn.get(key):
            metadata[key] = turn[key]
    visual = turn.get('visual_representation')
    if visual and isinstance(visual, dict) and visual.get('should_generate') is not False:
        metadata['visual_representation'] = visual

    matched = fit.get('matched_products', [])
    if matched and fit.get('status') in _FIT_STATUSES:
        metadata['recommendations'] = [{
            'product_name': p.get('product_name'),
            'fit_classification': p.get('fit_classification', 'direct_fit'),
            'fit_label': p.get('fit_classification', '').replace('_', ' ').title(),
            'rationale': p.get('rationale', ''),
            'evidence_points': p.get('evidence_points', []),
            'gaps': p.get('gaps', []),
            'requires_staff_review': p.get('requires_staff_review', False),
        } for p in matched]

    diagram = turn.get('diagram') or {}
    if isinstance(diagram, dict) and diagram.get('should_generate'):
        metadata['diagram'] = {
            'title': diagram.get('title', 'Optimized Architecture'),
            'diagram_type': diagram.get('diagram_type', 'flowchart'),
            'summary': diagram.get('summary', ''),
            'nodes': diagram.get('nodes', []),
            'edges': diagram.get('edges', []),
        }

    cost = turn.get('cost_comparison')
    if isinstance(cost, dict):
        if cost.get('record_status') == 'unavailable_incomplete_values':
            metadata['cost_comparison'] = cost
        if cost.get('should_include'):
            metadata['cost_comparison'] = cost
            chart = _chart_for(cost)
            if chart:
                metadata['chart'] = chart

    metadata.update(json.loads(inputs.extra_metadata_json))

    title = topic = None
    if inputs.update_title:
        new_title = turn.get('conversation_title') or context_state.get('current_focus')
        current = inputs.conversation_title
        if new_title and is_default_title(current):
            title = topic = str(new_title).strip()[:60]
        elif context_state.get('current_focus') and not inputs.conversation_topic_summary:
            topic = context_state['current_focus']

    return QueueMetadataProposal(
        conversation_id=inputs.conversation_id,
        metadata_json=json.dumps(metadata, ensure_ascii=False),
        roadmap_json=roadmap_json, title=title, topic_summary=topic,
    )


def apply_queue_metadata_proposal(proposal: QueueMetadataProposal, conversation):
    """Apply roadmap/title changes within a caller-authorized transaction; returns metadata."""
    from apps.consultations.models import ConsultationState
    if str(conversation.id) != proposal.conversation_id:
        raise PermissionDenied('Queue metadata proposal does not match the authorized conversation')
    with transaction.atomic():
        if proposal.roadmap_json is not None:
            state, _ = ConsultationState.objects.get_or_create(conversation=conversation)
            state.implementation_roadmap = json.loads(proposal.roadmap_json)
            state.save(update_fields=['implementation_roadmap', 'updated_at'])
        else:
            # Preserve the legacy guarantee that a processed turn leaves a state row.
            ConsultationState.objects.get_or_create(conversation=conversation)
        fields = []
        if proposal.title is not None:
            conversation.title = proposal.title
            fields.append('title')
        if proposal.topic_summary is not None:
            conversation.topic_summary = proposal.topic_summary
            fields.append('topic_summary')
        if fields:
            conversation.save(update_fields=fields + ['updated_at'])
    return json.loads(proposal.metadata_json)
