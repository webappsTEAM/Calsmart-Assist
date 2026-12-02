"""Write-free planning for provenanced discovery from one consultation turn."""
import re
from dataclasses import dataclass
from typing import Optional, Tuple
from apps.ai.visitor_intent_service import VisitorIntentCategory
from apps.ai.turn_contracts import ImmutableContract


@dataclass(frozen=True, repr=False)
class CurrentField(ImmutableContract):
    name: str
    value: str
    provenance: str
    id: str


@dataclass(frozen=True, repr=False)
class DiscoveryInput(ImmutableContract):
    message: str
    message_id: str
    visitor_intent: str
    business_relevance: float
    confidence: float
    primary_problem: str
    reply: str
    is_error: bool
    visitor_name: str
    company_name: str
    industry: str
    operational_scale: str
    is_anonymized: bool
    visitor_category: str
    visitor_mode: str
    email_verification_status: str
    follow_up_state: str
    prior_assistant_count: int
    business_turn_count: int
    fields: Tuple[CurrentField, ...]


@dataclass(frozen=True, repr=False)
class FieldProposal(ImmutableContract):
    name: str
    value: str
    provenance: str
    confidence: float
    evidence: str
    message_id: str
    supersedes_id: Optional[str] = None


@dataclass(frozen=True, repr=False)
class IdentityProposal(ImmutableContract):
    kind: str
    value: str


@dataclass(frozen=True, repr=False)
class DiscoveryProposal(ImmutableContract):
    fields: Tuple[FieldProposal, ...]
    identities: Tuple[IdentityProposal, ...]
    name: Optional[str]
    company: Optional[str]
    industry: Optional[str]
    scale: Optional[str]
    follow_up_state: str
    contact_count: int
    visitor_category: Optional[str] = None
    visitor_mode: Optional[str] = None
    email_verification_status: Optional[str] = None
    consent_types: Tuple[str, ...] = ()


def discovery_input_from_snapshot(snapshot, visitor_intent_info, ai_result):
    """Build planner inputs from an already-authorized snapshot and this turn's output.

    The legacy queue writes the current intent record before discovery. Include
    the pending classification in the cumulative count to preserve that rule.
    This conversion does not revalidate snapshot freshness or grant write access.
    """
    visitor = dict(snapshot.visitor.values)
    conversation = dict(snapshot.conversation.values)
    category = visitor.get('visitor_category', 'general_visitor')
    suggestion = visitor_intent_info.get('visitor_category_suggestion', 'general_visitor')
    if category != 'returning_business':
        if suggestion == 'student_academic' and category != 'business_prospect':
            category = 'student_academic'
        elif suggestion == 'business_prospect' and visitor_intent_info.get('confidence_score', 0) >= 0.65:
            category = 'business_prospect'
    intent = visitor_intent_info.get('visitor_intent', VisitorIntentCategory.UNCLEAR_INTENT)
    count = sum(dict(record).get('visitor_intent') in VisitorIntentCategory.BUSINESS_CATEGORIES
                for record in snapshot.intent_records)
    count += int(intent in VisitorIntentCategory.BUSINESS_CATEGORIES)
    ctx = ai_result.get('context_state', {}) or {}
    return DiscoveryInput(
        message=snapshot.current_message.content, message_id=snapshot.current_message.id,
        visitor_intent=intent, business_relevance=float(visitor_intent_info.get('business_relevance_score', 0.0)),
        confidence=float(visitor_intent_info.get('confidence_score', 0.75)),
        primary_problem=str(ctx.get('primary_problem') or ctx.get('known_so_far') or ''),
        reply=ai_result.get('reply') or '', is_error=bool(ai_result.get('is_error')),
        visitor_name=visitor.get('full_name', ''), company_name=visitor.get('company_name', ''),
        industry=visitor.get('industry', ''), operational_scale=visitor.get('operational_scale', ''),
        is_anonymized=visitor.get('is_anonymized', False), visitor_category=category,
        visitor_mode=visitor.get('visitor_mode', 'registered'),
        email_verification_status=visitor.get('email_verification_status', 'NOT_PROVIDED'),
        follow_up_state=conversation.get('follow_up_offer_state', 'not_offered'),
        prior_assistant_count=sum(m.role == 'assistant' for m in snapshot.history), business_turn_count=count,
        fields=tuple(CurrentField(dict(f)['field_name'], dict(f)['field_value'],
                                  dict(f)['provenance'], dict(f)['id']) for f in snapshot.discovery_fields),
    )


def calculate_discovery(data: DiscoveryInput) -> DiscoveryProposal:
    """Calculate a turn without accessing the database or mutating its input."""
    # Importing constants here avoids a second copy of the legacy extraction rules.
    from apps.consultations.services import BusinessDiscoveryExtractor as rules
    msg = (data.message or '').strip()
    lower = msg.lower()
    current = {f.name: f for f in data.fields}
    proposals, identities = [], []
    name = company = industry = scale = None
    follow_up = data.follow_up_state
    category = data.visitor_category
    def add(field_name, value, provenance, confidence):
        old = current.get(field_name)
        value = (value or '').strip()
        # Keep even no-op/blocked proposals: application preserves upsert return behavior.
        proposals.append(FieldProposal(field_name, value, provenance, confidence, msg[:400], data.message_id,
                                       old.id if old and not (old.provenance in ('CONFIRMED', 'DECLINED') and provenance == 'INFERRED') and not (old.value.strip().lower() == value.lower() and old.provenance == provenance) else None))
        if old and (old.provenance in ('CONFIRMED', 'DECLINED') and provenance == 'INFERRED'):
            return
        current[field_name] = CurrentField(field_name, value, provenance, old.id if old else '')

    if any(re.search(p, lower) for p in rules.DECLINE_PATTERNS):
        add('contact_follow_up_preference', 'Visitor declined sharing contact or follow-up details', 'DECLINED', 0.98)
        follow_up = 'declined'
    email = re.search(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b', msg)
    if email:
        value = email.group(0).lower().strip()
        add('contact_email', value, 'CONFIRMED', 0.98)
        identities.append(IdentityProposal('email', value))
        category = 'business_prospect'; follow_up = 'accepted'
    mobile = re.search(r'\b(?:\+?91[\s-]?)?([6-9]\d{9})\b', msg)
    if mobile:
        value = mobile.group(0).strip()
        add('contact_mobile', value, 'CONFIRMED', 0.96)
        identities.append(IdentityProposal('mobile', re.sub(r'[^\d+]', '', value)))
        category = 'business_prospect'; follow_up = 'accepted'
    match = re.search(r"\b(?:my name is|i am|i'm|this is|myself|name\s*[:\-])\s+([A-Z][a-zA-Z\s]{1,30})\b", msg)
    if match:
        candidate = match.group(1).strip()
        non_names = {'looking', 'trying', 'interested', 'working', 'searching', 'exploring', 'a student', 'student', 'from', 'at'}
        if not any(candidate.lower().startswith(n) for n in non_names) and len(candidate.split()) <= 4:
            add('contact_name', candidate, 'CONFIRMED', 0.90)
            if not data.visitor_name or data.visitor_name in ('Expo Visitor', 'Pending Registration'):
                name = candidate
    match = re.search(r'\b(?:company is|from|at|we are|work at|run)\s+([A-Z][A-Za-z0-9&\-\s]{2,45}?(?:Pvt\.?\s*Ltd\.?|Ltd\.?|Industries|Motors|Textiles|Mills|Logistics|Engineering|Pumps|Solutions|Tech|Software|Systems))\b', msg)
    if not match:
        match = re.search(r'\b(?:my company|our company|my firm|our firm)\s+(?:is\s+)?([A-Z][A-Za-z0-9&\-\s]{2,40})\b', msg)
    if match:
        value = match.group(1).strip(' .,')
        add('company_name', value, 'CONFIRMED', 0.92)
        if data.is_anonymized is False and not data.company_name: company = value
    match = re.search(r'\b(\d{1,5}\s*(?:\+\s*)?(?:employees|workers|staff|machines|looms|vehicles|trucks|warehouses|plants|factories|units|shifts))\b', lower)
    if match:
        value = match.group(1).strip(); add('operational_scale', value, 'CONFIRMED', 0.93)
        if not data.operational_scale: scale = value
    for label, patterns in rules.DOMAIN_MAP:
        if any(re.search(p, lower) for p in patterns):
            prov = 'CONFIRMED' if any(t in lower for t in ['our ', 'we ', 'my ', 'company', 'factory', 'plant', 'shop']) else 'INFERRED'
            add('industry_domain', label, prov, 0.88 if prov == 'CONFIRMED' else 0.72)
            if prov == 'CONFIRMED' and not data.industry: industry = label
            break
    tools = [t.upper() if t in ('sap', 'erpnext') else t.title() for t in rules.EXISTING_TOOLS_PATTERNS if re.search(rf'\b{re.escape(t)}\b', lower)]
    if tools: add('current_systems', ', '.join(sorted(set(tools))), 'CONFIRMED', 0.90)
    for pattern, label in rules.TIMELINE_PATTERNS:
        if re.search(pattern, lower):
            add('timeline_urgency', label, 'CONFIRMED', 0.86); break
    if data.visitor_intent in VisitorIntentCategory.BUSINESS_CATEGORIES and data.primary_problem and len(msg.split()) >= 5:
        add('primary_challenge', str(data.primary_problem)[:280], 'CONFIRMED' if data.business_relevance >= 0.7 else 'INFERRED', round(float(data.confidence), 2))
    if follow_up not in ('accepted', 'declined'):
        if data.email_verification_status == 'VERIFIED':
            follow_up = 'accepted'
        elif (data.visitor_intent not in VisitorIntentCategory.NON_COMMERCIAL_CATEGORIES
              and category != 'student_academic'
              and (data.visitor_intent in VisitorIntentCategory.BUSINESS_CATEGORIES or data.business_relevance >= 0.60)
              and not data.is_error):
            value_delivered = data.prior_assistant_count >= 1 or bool((data.reply or '').strip())
            explicit = data.visitor_intent in (VisitorIntentCategory.DEMO_REQUEST, VisitorIntentCategory.PRICING_OR_PROPOSAL_ENQUIRY, VisitorIntentCategory.PARTNERSHIP_ENQUIRY)
            genuine = explicit or any(f.provenance == 'CONFIRMED' for f in current.values()) or data.business_relevance >= 0.60 or data.business_turn_count >= 1 or data.visitor_intent == VisitorIntentCategory.BUSINESS_ENQUIRY
            if value_delivered and genuine and follow_up == 'not_offered': follow_up = 'offered'
    return DiscoveryProposal(
        tuple(proposals), tuple(identities), name, company, industry, scale, follow_up, len(identities),
        visitor_category='business_prospect' if identities else None,
        visitor_mode='registered' if identities and data.visitor_mode == 'anonymous' else None,
        email_verification_status='PENDING_VERIFICATION' if email and data.email_verification_status == 'NOT_PROVIDED' else None,
        consent_types=('followup_contact', 'data_storage') if identities else (),
    )
