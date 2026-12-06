"""Immutable, read-only contracts for a future staged AI turn.

Snapshots are evidence, not locks or authorization to persist.  A future commit
service must re-authorize and rebuild/compare the fingerprint while holding its
ownership fence.  Never log these values: they contain visitor information.
"""
from dataclasses import dataclass, fields, is_dataclass
from datetime import date, datetime
from hashlib import sha256
import json
from typing import Optional, Tuple, Union, TYPE_CHECKING
from uuid import UUID

from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

if TYPE_CHECKING:
    from apps.consultations.discovery_planning import DiscoveryProposal

Scalar = Union[str, int, float, bool, None]
FrozenValue = Union[Scalar, Tuple['FrozenValue', ...]]
FrozenFields = Tuple[Tuple[str, FrozenValue], ...]


def freeze(value):
    """Copy JSON-compatible values into recursively immutable primitives."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, (UUID, date, datetime)):
        return str(value)
    if isinstance(value, dict):
        return tuple((str(k), freeze(v)) for k, v in sorted(value.items(), key=lambda x: str(x[0])))
    if isinstance(value, (list, tuple)):
        return tuple(freeze(v) for v in value)
    raise TypeError('Unsupported snapshot value: ' + type(value).__name__)


def model_values(instance, excluded=()):
    from django.db.models.fields.files import FieldFile
    result = []
    for f in instance._meta.concrete_fields:
        if f.name not in excluded:
            value = f.value_from_object(instance)
            result.append((f.name, freeze(value.name if isinstance(value, FieldFile) else value)))
    return tuple(result)


class ImmutableContract:
    def __post_init__(self):
        def check(value):
            if value is None or isinstance(value, (str, int, float, bool)):
                return
            if isinstance(value, tuple):
                for item in value:
                    check(item)
                return
            if isinstance(value, ImmutableContract):
                return
            raise TypeError('Contract values must be immutable primitives, tuples or contracts')
        for field in fields(self):
            check(getattr(self, field.name))


@dataclass(frozen=True, repr=False)
class SessionSnapshot(ImmutableContract):
    id: str
    visitor_id: str
    is_active: bool
    ended_at: Optional[str]
    is_kiosk_cleared: bool


@dataclass(frozen=True, repr=False)
class ConversationSnapshot(ImmutableContract):
    id: str
    visitor_id: str
    session_id: str
    status: str
    values: FrozenFields


@dataclass(frozen=True, repr=False)
class VisitorSnapshot(ImmutableContract):
    id: str
    values: FrozenFields


@dataclass(frozen=True, repr=False)
class ConsultationSnapshot(ImmutableContract):
    exists: bool
    values: FrozenFields
    json_fields: Tuple[Tuple[str, str], ...] = ()


@dataclass(frozen=True, repr=False)
class MessageSnapshot(ImmutableContract):
    id: str
    role: str
    content: str
    metadata: FrozenValue
    created_at: str
    updated_at: str


@dataclass(frozen=True, repr=False)
class AttachmentSnapshot(ImmutableContract):
    id: str
    values: FrozenFields


@dataclass(frozen=True, repr=False)
class TurnContextSnapshot(ImmutableContract):
    session: SessionSnapshot
    conversation: ConversationSnapshot
    visitor: VisitorSnapshot
    consultation: ConsultationSnapshot
    current_message: MessageSnapshot
    history: Tuple[MessageSnapshot, ...]
    attachments: Tuple[AttachmentSnapshot, ...]
    implicit_attachments: Tuple[AttachmentSnapshot, ...]
    discovery_fields: Tuple[FrozenFields, ...]
    intent_records: Tuple[FrozenFields, ...]
    visitor_identities: Tuple[FrozenFields, ...]
    visitor_consents: Tuple[FrozenFields, ...]
    regeneration_target: Optional[MessageSnapshot]
    fingerprint: str


@dataclass(frozen=True)
class ProposedIntentChanges(ImmutableContract):
    topic_intent: str
    visitor_intent: str
    confidence: float
    category: Optional[str] = None
    evidence: Tuple[str, ...] = ()


@dataclass(frozen=True)
class ProposedConsultationChanges(ImmutableContract):
    phase: str
    current_focus: Optional[str] = None
    primary_problem: Optional[str] = None
    requirements: Tuple[str, ...] = ()
    constraints: Tuple[str, ...] = ()
    proposed_solution: Optional[str] = None


@dataclass(frozen=True, repr=False)
class ConsultationMutationProposal(ImmutableContract):
    """Resulting values for the consultation fields touched by one turn.

    JSON strings preserve nested JSON types without exposing mutable objects.
    `create` records whether the planning input had an existing state.
    """
    create: bool
    current_phase: str
    discovered_industry: str
    current_focus: str
    known_so_far: str
    still_to_clarify: str
    business_domain: str
    primary_problem: str
    user_requirements_json: str
    identified_constraints_json: str
    proposed_solution: str
    functional_modules_json: str
    active_roadmap_phase: Optional[int]
    unresolved_questions_json: str
    conversation_summary: str
    facts_json: str
    product_fit_status: str
    product_fit_title: str
    product_fit_message: str
    implementation_roadmap_json: str
    selected_visualization: str
    generated_visualizations_json: str
    normalized_product_fit_json: str


@dataclass(frozen=True)
class ProposedDiscoveryField(ImmutableContract):
    name: str
    value: str
    provenance: str
    confidence: float
    source_message_id: str
    supersedes_id: Optional[str] = None


@dataclass(frozen=True)
class ProposedDiscoveryChanges(ImmutableContract):
    fields: Tuple[ProposedDiscoveryField, ...] = ()
    email: Optional[str] = None
    mobile: Optional[str] = None
    visitor_name: Optional[str] = None
    company_name: Optional[str] = None
    industry: Optional[str] = None
    operational_scale: Optional[str] = None
    consent_types: Tuple[str, ...] = ()


@dataclass(frozen=True)
class ProposedConversationChanges(ImmutableContract):
    title: Optional[str] = None
    topic_summary: Optional[str] = None
    intent_summary: Optional[str] = None
    follow_up_offer_state: Optional[str] = None


@dataclass(frozen=True)
class ProposedRecommendationChanges(ImmutableContract):
    product_name: str
    fit_classification: str
    rationale: str
    evidence: Tuple[str, ...] = ()
    gaps: Tuple[str, ...] = ()
    requires_staff_review: bool = False


@dataclass(frozen=True, repr=False)
class ApprovedCapability(ImmutableContract):
    id: str
    description: str
    limitations: str
    document_id: str
    document_title: str
    document_version: int


@dataclass(frozen=True, repr=False)
class ApprovedProduct(ImmutableContract):
    id: str
    name: str
    capabilities: Tuple[ApprovedCapability, ...] = ()


@dataclass(frozen=True, repr=False)
class RecommendationMutation(ImmutableContract):
    record_id: str
    product_id: Optional[str]
    product_name: str
    fit_classification: str
    rationale: str
    evidence_points_json: str
    gaps_json: str
    requires_staff_review: bool


@dataclass(frozen=True, repr=False)
class RecommendationMutationProposal(ImmutableContract):
    conversation_id: str
    recommendations: Tuple[RecommendationMutation, ...]
    normalized_product_fit_json: str


@dataclass(frozen=True)
class ProposedVisualizationChanges(ImmutableContract):
    diagram_type: str
    title: str
    specification: FrozenValue


@dataclass(frozen=True)
class ProposedComparison(ImmutableContract):
    traditional_cost: float
    caldim_solution_cost: float
    annual_savings: float
    estimated_roi_months: int
    tco_breakdown: FrozenValue = ()
    assumptions: Tuple[str, ...] = ()


@dataclass(frozen=True)
class ProposedTelemetryEvent(ImmutableContract):
    provider: str
    model: str
    status_code: int
    latency_ms: float
    tokens: int = 0
    is_error: bool = False


@dataclass(frozen=True)
class StagedTurnResult(ImmutableContract):
    snapshot_fingerprint: str
    assistant_reply: str
    intent: Optional[ProposedIntentChanges] = None
    consultation: Optional[Union[ProposedConsultationChanges, ConsultationMutationProposal]] = None
    discovery: Optional[Union[ProposedDiscoveryChanges, 'DiscoveryProposal']] = None
    conversation: Optional[ProposedConversationChanges] = None
    recommendations: Tuple[Union[ProposedRecommendationChanges, RecommendationMutation], ...] = ()
    visualizations: Tuple[ProposedVisualizationChanges, ...] = ()
    comparison: Optional[ProposedComparison] = None
    telemetry: Tuple[ProposedTelemetryEvent, ...] = ()
    deferred_effects: Tuple[str, ...] = ()


def _message(m):
    return MessageSnapshot(str(m.id), m.role, m.content, freeze(m.metadata),
                           m.created_at.isoformat(), m.updated_at.isoformat())


def _plain(value):
    if is_dataclass(value):
        return {f.name: _plain(getattr(value, f.name)) for f in fields(value) if f.name != 'fingerprint'}
    if isinstance(value, tuple):
        return [_plain(x) for x in value]
    return value


def prepare_turn_snapshot(*, session_token, conversation_id, message_id, attachment_ids=(), regeneration_target_id=None):
    """Prepare an authorized value-only snapshot. Caller must hold a trusted token.

    Queued turns use logical FIFO relationships; legacy turns use timestamps.
    Fingerprints are not stale-state enforcement.
    """
    from apps.sessions_app.models import VisitorSession
    from apps.conversations.models import Conversation, ConversationMessage
    from apps.consultations.models import ConsultationState, ExtractedBusinessField, IntentClassificationRecord
    from apps.uploads.models import UploadedDocument
    from apps.visitors.models import VisitorIdentity, VisitorConsent
    from apps.ai.attachment_selection import eligible_conversation_documents
    from apps.conversations.turn_history import turn_history

    try:
        token = UUID(str(session_token))
        conversation_id = UUID(str(conversation_id))
        message_id = UUID(str(message_id))
        ids = tuple(UUID(str(i)) for i in attachment_ids)
    except (ValueError, TypeError, AttributeError):
        raise PermissionDenied('Invalid turn identity')
    session = VisitorSession.objects.filter(session_token=token, is_active=True, ended_at__isnull=True, is_kiosk_cleared=False).first()
    if not session:
        raise PermissionDenied('Session unavailable')
    conv = Conversation.objects.select_related('visitor').filter(id=conversation_id, session=session, visitor_id=session.visitor_id).first()
    if not conv or conv.status != 'active' or not conv.is_active:
        raise PermissionDenied('Conversation unavailable')
    msg = ConversationMessage.objects.filter(id=message_id, conversation=conv, role='user', is_active=True).first()
    if not msg:
        raise PermissionDenied('Message unavailable')
    target = None
    if regeneration_target_id:
        try:
            target = ConversationMessage.objects.filter(id=UUID(str(regeneration_target_id)), conversation=conv, role='assistant', is_active=True).first()
        except (TypeError, ValueError, AttributeError):
            raise PermissionDenied('Regeneration target unavailable')
        if not target:
            raise PermissionDenied('Regeneration target unavailable')
        linked_id = (target.metadata or {}).get('user_message_id')
        linked_message = None
        if linked_id:
            try:
                linked_message = ConversationMessage.objects.filter(
                    id=UUID(str(linked_id)), conversation=conv, role='user', is_active=True,
                ).first()
            except (TypeError, ValueError, AttributeError):
                pass
        if linked_message is None:
            linked_message = ConversationMessage.objects.filter(
                conversation=conv, role='user', is_active=True,
                created_at__lte=target.created_at,
            ).order_by('-created_at', '-id').first()
        if linked_message is None or linked_message.id != msg.id:
            raise PermissionDenied('Regeneration target does not belong to this turn')
    if len(set(ids)) != len(ids):
        raise ValidationError('Duplicate attachments')
    docs = list(UploadedDocument.objects.filter(id__in=ids, conversation=conv, visitor_id=session.visitor_id).order_by('id'))
    if len(docs) != len(ids) or any(d.is_expired or d.status != 'active' or d.validation_status != 'valid' or d.processing_status != 'ready' for d in docs):
        raise PermissionDenied('Attachment unavailable')
    history = tuple(_message(m) for m in turn_history(conv, msg))
    state = ConsultationState.objects.filter(conversation=conv).first()
    snapshot = TurnContextSnapshot(
        session=SessionSnapshot(str(session.id), str(session.visitor_id), session.is_active, str(session.ended_at) if session.ended_at else None, session.is_kiosk_cleared),
        conversation=ConversationSnapshot(str(conv.id), str(conv.visitor_id), str(conv.session_id), conv.status,
            model_values(conv, ('current_sequence_counter', 'is_processing_turn', 'updated_at'))),
        visitor=VisitorSnapshot(str(conv.visitor_id), model_values(conv.visitor)),
        consultation=ConsultationSnapshot(
            bool(state), model_values(state) if state else (),
            tuple((field.name, json.dumps(field.value_from_object(state), sort_keys=True, ensure_ascii=False))
                  for field in state._meta.concrete_fields if field.get_internal_type() == 'JSONField') if state else (),
        ),
        current_message=_message(msg), history=history,
        attachments=tuple(AttachmentSnapshot(str(d.id), model_values(d)) for d in docs),
        implicit_attachments=tuple(AttachmentSnapshot(str(d.id), model_values(d))
                                   for d in eligible_conversation_documents(conv)),
        discovery_fields=tuple(model_values(d) for d in ExtractedBusinessField.objects.filter(conversation=conv, is_current=True).order_by('field_name', 'id')),
        intent_records=tuple(model_values(i) for i in IntentClassificationRecord.objects.filter(conversation=conv).order_by('created_at', 'id')),
        visitor_identities=tuple(model_values(i, ('otp_code', 'otp_expires_at', 'otp_attempts', 'last_otp_sent_at'))
                                 for i in VisitorIdentity.objects.filter(visitor_id=conv.visitor_id).order_by('identity_type', 'id')),
        visitor_consents=tuple(model_values(c) for c in VisitorConsent.objects.filter(visitor_id=conv.visitor_id).order_by('consent_type', 'id')),
        regeneration_target=_message(target) if target else None, fingerprint='',
    )
    digest = sha256(json.dumps(_plain(snapshot), sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()
    from dataclasses import replace
    return replace(snapshot, fingerprint=digest)
