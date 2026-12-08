"""STG-06/07: immutable generated-turn result.

`AIOrchestrator.generate_staged_turn` produces a `GeneratedTurn` without any
database writes (reads only). `AIOrchestrator.persist_generated_turn` applies it
inside the caller's transaction. Persistence still relies on the existing outer
queue transaction/lock; it is not a lease or worker fence.
"""
import json
from dataclasses import dataclass
from typing import Optional, Tuple

from apps.ai.turn_contracts import ApprovedProduct, ImmutableContract, TurnContextSnapshot


@dataclass(frozen=True, repr=False)
class GeneratedTurn(ImmutableContract):
    conversation_id: str
    visitor_id: str
    user_message_text: str
    is_error: bool
    response_json: str             # validated response, or the explicit error payload
    telemetry_json: str            # provider usage events to record at persistence time
    intent: str
    orchestration_intent: str
    target_product: Optional[str]
    intent_info_json: str
    visitor_intent_info_json: str
    original_visitor_category: str
    previous_context_json: str
    established_domains_json: str
    raw_facts_json: str
    retrieved_knowledge: str
    knowledge_sources_json: str
    persist_user_message: bool     # direct callers whose user message is not yet stored
    approved_catalog: Tuple[ApprovedProduct, ...] = ()
    turn_snapshot: Optional[TurnContextSnapshot] = None
    product_id: Optional[str] = None    # product-specific chat scope used for generation

    @property
    def response(self):
        """A fresh mutable copy; the carrier itself never changes."""
        return json.loads(self.response_json)


class StaleTurn(Exception):
    """The snapshot a turn was generated from is no longer valid at commit time."""


class StaleAttachment(StaleTurn):
    """A snapshot attachment became unavailable between generation and commit."""


class StaleContext(Exception):
    """Authoritative context changed after the snapshot. Deliberately NOT a
    StaleTurn: the queue retries the turn from a fresh snapshot (bounded)."""


def revalidate_snapshot_for_commit(turn_snapshot, conversation):
    """STG-08: recheck snapshot facts inside the commit transaction.

    Locks the snapshot's eligible document rows (PostgreSQL) so retention or
    deletion writers wait for this commit. The caller must already hold the
    session row lock. This is commit-time validation, not a worker fence.
    """
    from apps.ai.attachment_selection import eligible_conversation_documents
    from apps.conversations.models import ConversationMessage
    if (turn_snapshot.conversation.id != str(conversation.id)
            or turn_snapshot.visitor.id != str(conversation.visitor_id)):
        raise StaleTurn('Snapshot does not match the conversation')
    if not ConversationMessage.objects.filter(
            id=turn_snapshot.current_message.id, conversation_id=conversation.id,
            role='user', is_active=True).exists():
        raise StaleTurn('The originating message is no longer active')
    document_ids = {d.id for d in (*turn_snapshot.attachments, *turn_snapshot.implicit_attachments)}
    if document_ids:
        locked = {str(pk) for pk in eligible_conversation_documents(conversation)
                  .filter(id__in=document_ids).select_for_update().values_list('id', flat=True)}
        if locked != document_ids:
            raise StaleAttachment('A snapshot attachment became unavailable before commit')
    # Coordinated full-context check: take the shared visitor coordination lock
    # and lock the consultation row, then re-prepare the snapshot from current
    # state. Any write by an independent writer since generation (visitor,
    # identity, consent, consultation, discovery, intent, conversation, history,
    # document or regeneration target) changes the fingerprint.
    from django.core.exceptions import PermissionDenied
    from apps.consultations.models import ConsultationState
    from apps.visitors.coordination import lock_visitor_context
    from apps.ai.turn_contracts import prepare_turn_snapshot
    lock_visitor_context(conversation.visitor_id)
    list(ConsultationState.objects.select_for_update().filter(conversation_id=conversation.id))
    try:
        fresh = prepare_turn_snapshot(
            session_token=conversation.session.session_token, conversation_id=conversation.id,
            message_id=turn_snapshot.current_message.id,
            attachment_ids=tuple(a.id for a in turn_snapshot.attachments),
            regeneration_target_id=(turn_snapshot.regeneration_target.id
                                    if turn_snapshot.regeneration_target else None))
    except PermissionDenied as exc:
        raise StaleTurn(f'Snapshot no longer authorized: {exc}')
    if fresh.fingerprint != turn_snapshot.fingerprint:
        raise StaleContext('Turn context changed between generation and commit')
