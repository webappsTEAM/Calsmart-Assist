import re
from typing import Dict, Any, List, Optional, Tuple
from django.db import transaction
from django.utils import timezone
from apps.consultations.models import ExtractedBusinessField, IntentClassificationRecord, ConsultationState
from apps.ai.visitor_intent_service import VisitorIntentCategory
from apps.visitors.models import VisitorIdentity
from apps.visitors.privacy import record_consent_change


class BusinessDiscoveryExtractor:
    """
    Progressively extracts provenanced business context without guesswork.
    Preserves full extraction & correction history (Safeguard #2) using versioned rows.
    """

    DECLINE_PATTERNS = [
        r'\bprefer not to share\b',
        r'\brather not share\b',
        r'\bdon\'t want to share\b',
        r'\bdo not want to share\b',
        r'\bno follow[ -]?up\b',
        r'\bskip contact\b',
        r'\bcontinue without sharing\b',
        r'\bkeep (this )?anonymous\b',
        r'\bdecline\b',
    ]

    DOMAIN_MAP = [
        ('Manufacturing', [r'\bmanufacturing\b', r'\bfactory\b', r'\bplant\b', r'\bshop[- ]?floor\b', r'\boee\b', r'\bbom\b', r'\bcnc\b', r'\bfoundry\b']),
        ('Textiles & Apparel', [r'\btextile\b', r'\bfabric\b', r'\blooking for defect\b', r'\bweaving\b', r'\bspinning\b', r'\bgarment\b']),
        ('Logistics & Supply Chain', [r'\bwarehouse\b', r'\blogistics\b', r'\bfleet\b', r'\btms\b', r'\bwms\b', r'\bdispatch\b', r'\bsupply chain\b']),
        ('Workforce & HR Operations', [r'\battendance\b', r'\bpayroll\b', r'\bshift\b', r'\bcontractor\b', r'\bovertime\b', r'\bworkforce\b']),
        ('Procurement & Sourcing', [r'\bprocurement\b', r'\brfq\b', r'\bsupplier\b', r'\bvendor\b', r'\bsourcing\b', r'\bpurchase order\b']),
        ('Healthcare & Retail Pharmacy', [r'\bmedical shop\b', r'\bpharmacy\b', r'\bclinic\b', r'\bhospital\b']),
    ]

    EXISTING_TOOLS_PATTERNS = [
        'sap', 'tally', 'excel', 'spreadsheets', 'manual paper', 'paper register',
        'zoho', 'dynamics', 'oracle', 'erpnext', 'biometric', 'manual',
    ]

    TIMELINE_PATTERNS = [
        (r'\bimmediate(ly)?\b|\bthis month\b|\burgent\b|\basap\b', 'Immediate (0-1 month)'),
        (r'\bnext quarter\b|\bq[1-4]\b|\b1-3 months\b|\bwithin 3 months\b', 'Near-term (1-3 months)'),
        (r'\b6 months\b|\bhalf year\b|\bthis year\b', 'Mid-term (3-6 months)'),
        (r'\bnext year\b|\bjust evaluating\b|\bexploring for future\b', 'Exploratory / Future'),
    ]

    @classmethod
    def upsert_extracted_field(
        cls,
        conversation,
        visitor,
        field_name: str,
        field_value: str,
        provenance: str,
        confidence: float = 0.85,
        evidence_excerpt: str = '',
        source_message_id: str = '',
        verified_status: str = 'unverified',
    ) -> Optional[ExtractedBusinessField]:
        """
        Records or updates a provenanced extracted field WITHOUT erasing prior versions.
        Prevents weak INFERRED guesses from overriding stronger CONFIRMED or DECLINED states.
        """
        cleaned_val = (field_value or '').strip()
        if not cleaned_val and provenance != 'DECLINED':
            return None

        with transaction.atomic():
            current = (
                ExtractedBusinessField.objects.select_for_update()
                .filter(conversation=conversation, field_name=field_name, is_current=True)
                .first()
            )
            if current:
                # Never overwrite a visitor-declined or visitor-confirmed fact with a lower-priority AI guess
                if current.provenance == 'DECLINED' and provenance == 'INFERRED':
                    return current
                if current.provenance == 'CONFIRMED' and provenance == 'INFERRED':
                    return current
                if (
                    current.field_value.strip().lower() == cleaned_val.lower()
                    and current.provenance == provenance
                ):
                    return current

                new_record = ExtractedBusinessField.objects.create(
                    conversation=conversation,
                    visitor=visitor,
                    field_name=field_name,
                    field_value=cleaned_val,
                    provenance=provenance,
                    confidence=confidence,
                    verified_status=verified_status,
                    evidence_excerpt=evidence_excerpt[:400],
                    source_message_id=source_message_id,
                    version=current.version + 1,
                    is_current=True,
                )
                current.is_current = False
                current.superseded_by = new_record
                current.save(update_fields=['is_current', 'superseded_by', 'updated_at'])
                return new_record

            return ExtractedBusinessField.objects.create(
                conversation=conversation,
                visitor=visitor,
                field_name=field_name,
                field_value=cleaned_val,
                provenance=provenance,
                confidence=confidence,
                verified_status=verified_status,
                evidence_excerpt=evidence_excerpt[:400],
                source_message_id=source_message_id,
                version=1,
                is_current=True,
            )

    @classmethod
    def prepare_discovery_input(cls, conversation, visitor, user_message, visitor_intent_info, ai_result, message_id=''):
        """Load current facts for the pure planner; caller is responsible for authorization."""
        from django.core.exceptions import PermissionDenied
        from apps.consultations.discovery_planning import CurrentField, DiscoveryInput
        if conversation.visitor_id != visitor.pk:
            raise PermissionDenied('Visitor does not own this conversation')
        current = tuple(CurrentField(f.field_name, f.field_value, f.provenance, str(f.id))
                        for f in ExtractedBusinessField.objects.filter(conversation=conversation, is_current=True))
        context = ai_result.get('context_state', {}) or {}
        return DiscoveryInput(
            message=user_message or '', message_id=message_id or '',
            visitor_intent=visitor_intent_info.get('visitor_intent', VisitorIntentCategory.UNCLEAR_INTENT),
            business_relevance=float(visitor_intent_info.get('business_relevance_score', 0.0)),
            confidence=float(visitor_intent_info.get('confidence_score', 0.75)),
            primary_problem=context.get('primary_problem') or context.get('known_so_far') or '',
            reply=ai_result.get('reply') or '', is_error=bool(ai_result.get('is_error')),
            visitor_name=visitor.full_name, company_name=visitor.company_name, industry=visitor.industry,
            operational_scale=visitor.operational_scale, is_anonymized=visitor.is_anonymized,
            visitor_category=visitor.visitor_category, visitor_mode=visitor.visitor_mode,
            email_verification_status=visitor.email_verification_status,
            follow_up_state=conversation.follow_up_offer_state,
            prior_assistant_count=conversation.messages.filter(role='assistant').count(),
            business_turn_count=IntentClassificationRecord.objects.filter(
                conversation=conversation, visitor_intent__in=VisitorIntentCategory.BUSINESS_CATEGORIES).count(),
            fields=current,
        )

    @classmethod
    def apply_discovery_proposal(cls, conversation, visitor, proposal):
        """Apply all planned changes atomically; ownership/revalidation belongs to caller."""
        from django.core.exceptions import PermissionDenied
        if conversation.visitor_id != visitor.pk:
            raise PermissionDenied('Visitor does not own this conversation')
        updated_fields = []
        with transaction.atomic():
            for field in proposal.fields:
                record = cls.upsert_extracted_field(
                    conversation, visitor, field.name, field.value, field.provenance,
                    confidence=field.confidence, evidence_excerpt=field.evidence,
                    source_message_id=field.message_id,
                )
                if record:
                    updated_fields.append(record)
            for identity in proposal.identities:
                VisitorIdentity.objects.update_or_create(
                    visitor=visitor, identity_type=identity.kind,
                    defaults={'identity_value': identity.value, 'validation_status': 'PENDING_VERIFICATION'},
                )
                if visitor.visitor_mode == 'anonymous':
                    visitor.visitor_mode = 'registered'
                visitor.visitor_category = 'business_prospect'
                update_fields = ['visitor_mode', 'visitor_category', 'updated_at']
                if identity.kind == 'email':
                    if visitor.email_verification_status == 'NOT_PROVIDED':
                        visitor.email_verification_status = 'PENDING_VERIFICATION'
                    update_fields.append('email_verification_status')
                visitor.save(update_fields=update_fields)
                record_consent_change(visitor, 'followup_contact', True, consent_source='chat_text_extraction')
                record_consent_change(visitor, 'data_storage', True, consent_source='chat_text_extraction')
            for attribute, value in (('full_name', proposal.name), ('company_name', proposal.company),
                                     ('industry', proposal.industry), ('operational_scale', proposal.scale)):
                if value is not None:
                    setattr(visitor, attribute, value)
                    visitor.save(update_fields=[attribute, 'updated_at'])
            if conversation.follow_up_offer_state != proposal.follow_up_state:
                conversation.follow_up_offer_state = proposal.follow_up_state
                conversation.save(update_fields=['follow_up_offer_state', 'updated_at'])
        return updated_fields

    @classmethod
    def extract_from_turn(cls, conversation, visitor, user_message, visitor_intent_info, ai_result, message_id=''):
        from apps.consultations.discovery_planning import calculate_discovery
        context = cls.prepare_discovery_input(conversation, visitor, user_message, visitor_intent_info, ai_result, message_id)
        return cls.apply_discovery_proposal(conversation, visitor, calculate_discovery(context))

    @classmethod
    def evaluate_follow_up_readiness(cls, conversation, visitor, visitor_intent_info, ai_result):
        """Apply the shared planner's follow-up decision for existing direct callers."""
        from apps.consultations.discovery_planning import calculate_discovery
        context = cls.prepare_discovery_input(conversation, visitor, '', visitor_intent_info, ai_result)
        target = calculate_discovery(context).follow_up_state
        if conversation.follow_up_offer_state != target:
            conversation.follow_up_offer_state = target
            conversation.save(update_fields=['follow_up_offer_state', 'updated_at'])
        return target


def compute_next_missing_discovery_question(conversation) -> str:
    """Returns at most ONE contextual missing business discovery question, avoiding anything DECLINED or already CONFIRMED."""
    current_fields = {
        f.field_name: f
        for f in ExtractedBusinessField.objects.filter(conversation=conversation, is_current=True)
    }
    if 'contact_follow_up_preference' in current_fields and current_fields['contact_follow_up_preference'].provenance == 'DECLINED':
        return ''
    if 'industry_domain' not in current_fields:
        return "Which industry or operational team is this intended for?"
    if 'current_systems' not in current_fields:
        return "What tools or software are you currently using to track this workflow (for example ERP, Excel, or manual registers)?"
    if 'operational_scale' not in current_fields:
        return "Roughly how large is the operation—such as number of staff, shifts, plants, or vehicles?"
    if 'timeline_urgency' not in current_fields:
        return "Are you evaluating this for an immediate rollout or exploring options for a future quarter?"
    return ''

