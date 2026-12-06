"""Pure intent mutation planning and transitional transaction-bound application."""
import json
from dataclasses import dataclass
from django.core.exceptions import PermissionDenied
from django.db import transaction
from apps.ai.turn_contracts import ImmutableContract


@dataclass(frozen=True, repr=False)
class IntentPlanningInput(ImmutableContract):
    conversation_id: str
    visitor_id: str
    originating_message_id: str
    original_visitor_category: str
    topic_intent: str
    visitor_intent_info_json: str
    audit_details_json: str


@dataclass(frozen=True, repr=False)
class IntentMutationProposal(ImmutableContract):
    conversation_id: str
    visitor_id: str
    record_json: str
    visitor_intent: str
    visitor_category: str
    audit_details_json: str


def choose_visitor_category(existing, intent_info):
    suggestion = intent_info.get('visitor_category_suggestion', 'general_visitor')
    if existing != 'returning_business':
        if suggestion == 'student_academic' and existing != 'business_prospect':
            return 'student_academic'
        if suggestion == 'business_prospect' and intent_info.get('confidence_score', 0) >= 0.65:
            return 'business_prospect'
    return existing


def plan_intent_changes(inputs: IntentPlanningInput) -> IntentMutationProposal:
    """Calculate immutable changes from prepared classification, with no I/O."""
    info = json.loads(inputs.visitor_intent_info_json)
    record = {'message_id': inputs.originating_message_id, 'topic_intent': inputs.topic_intent,
              'visitor_intent': info['visitor_intent'], 'secondary_intent': info.get('secondary_intent', ''),
              'visitor_role_hypothesis': info.get('visitor_role_hypothesis', 'UNKNOWN'),
              'confidence_score': info.get('confidence_score', 0.0),
              'confidence_band': info.get('confidence_band', 'LOW'),
              'supporting_evidence': info.get('supporting_evidence', []),
              'business_relevance_score': info.get('business_relevance_score', 0.0),
              'recommended_next_action': info.get('recommended_next_action', 'answer_and_clarify'),
              'needs_clarification': info.get('needs_clarification', False),
              'clarification_question': info.get('clarification_question', '')}
    return IntentMutationProposal(inputs.conversation_id, inputs.visitor_id, json.dumps(record, ensure_ascii=False),
        info['visitor_intent'], choose_visitor_category(inputs.original_visitor_category, info), inputs.audit_details_json)


def apply_intent_proposal(proposal, conversation, visitor):
    """Apply within caller-authorized context; not a stale-state or lease fence."""
    from apps.consultations.models import IntentClassificationRecord
    from apps.core.models import ActivityAuditLog
    if (str(conversation.id) != proposal.conversation_id or str(visitor.id) != proposal.visitor_id
            or conversation.visitor_id != visitor.id):
        raise PermissionDenied('Intent proposal does not match the authorized context')
    with transaction.atomic():
        record = IntentClassificationRecord.objects.create(conversation=conversation, visitor=visitor,
                                                            **json.loads(proposal.record_json))
        visitor.business_intent = proposal.visitor_intent
        visitor.visitor_category = proposal.visitor_category
        visitor.save(update_fields=['business_intent', 'visitor_category', 'updated_at'])
        conversation.intent_summary = proposal.visitor_intent
        conversation.save(update_fields=['intent_summary', 'updated_at'])
        ActivityAuditLog.objects.create(actor_type='ai', actor_id='intent_classifier', action='intent_classified',
            resource_type='Conversation', resource_id=str(conversation.id), details=json.loads(proposal.audit_details_json))
    return record
