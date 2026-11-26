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
    def extract_from_turn(
        cls,
        conversation,
        visitor,
        user_message: str,
        visitor_intent_info: Dict[str, Any],
        ai_result: Dict[str, Any],
        message_id: str = '',
    ) -> List[ExtractedBusinessField]:
        msg = (user_message or '').strip()
        msg_lower = msg.lower()
        updated_fields: List[ExtractedBusinessField] = []

        # 1. Check explicit visitor decline signals
        if any(re.search(p, msg_lower) for p in cls.DECLINE_PATTERNS):
            rec = cls.upsert_extracted_field(
                conversation,
                visitor,
                field_name='contact_follow_up_preference',
                field_value='Visitor declined sharing contact or follow-up details',
                provenance='DECLINED',
                confidence=0.98,
                evidence_excerpt=msg,
                source_message_id=message_id,
            )
            if rec:
                updated_fields.append(rec)
            if conversation.follow_up_offer_state != 'declined':
                conversation.follow_up_offer_state = 'declined'
                conversation.save(update_fields=['follow_up_offer_state', 'updated_at'])

        # Skip commercial discovery extraction if strictly student/academic/career non-business turn
        intent_cat = visitor_intent_info.get('visitor_intent', VisitorIntentCategory.UNCLEAR_INTENT)
        is_business = intent_cat in VisitorIntentCategory.BUSINESS_CATEGORIES

        # 2. Extract in-chat contact email if provided by visitor
        email_match = re.search(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b', msg)
        if email_match:
            email_val = email_match.group(0).lower().strip()
            rec = cls.upsert_extracted_field(
                conversation, visitor, 'contact_email', email_val,
                provenance='CONFIRMED', confidence=0.98, evidence_excerpt=msg, source_message_id=message_id,
                verified_status='unverified',
            )
            if rec:
                updated_fields.append(rec)
            VisitorIdentity.objects.update_or_create(
                visitor=visitor,
                identity_type='email',
                defaults={'identity_value': email_val, 'validation_status': 'PENDING_VERIFICATION'},
            )
            if visitor.visitor_mode == 'anonymous':
                visitor.visitor_mode = 'registered'
            visitor.visitor_category = 'business_prospect'
            if visitor.email_verification_status == 'NOT_PROVIDED':
                visitor.email_verification_status = 'PENDING_VERIFICATION'
            visitor.save(update_fields=['visitor_mode', 'visitor_category', 'email_verification_status', 'updated_at'])
            record_consent_change(visitor, 'followup_contact', True, consent_source='chat_text_extraction')
            record_consent_change(visitor, 'data_storage', True, consent_source='chat_text_extraction')
            if conversation.follow_up_offer_state != 'accepted':
                conversation.follow_up_offer_state = 'accepted'
                conversation.save(update_fields=['follow_up_offer_state', 'updated_at'])

        # 3. Extract in-chat mobile / phone number if provided by visitor
        mobile_match = re.search(r'\b(?:\+?91[\s-]?)?([6-9]\d{9})\b', msg)
        if mobile_match:
            mobile_val = mobile_match.group(0).strip()
            clean_digits = re.sub(r'[^\d+]', '', mobile_val)
            rec = cls.upsert_extracted_field(
                conversation, visitor, 'contact_mobile', mobile_val,
                provenance='CONFIRMED', confidence=0.96, evidence_excerpt=msg, source_message_id=message_id,
            )
            if rec:
                updated_fields.append(rec)
            VisitorIdentity.objects.update_or_create(
                visitor=visitor,
                identity_type='mobile',
                defaults={'identity_value': clean_digits, 'validation_status': 'PENDING_VERIFICATION'},
            )
            if visitor.visitor_mode == 'anonymous':
                visitor.visitor_mode = 'registered'
            visitor.visitor_category = 'business_prospect'
            visitor.save(update_fields=['visitor_mode', 'visitor_category', 'updated_at'])
            record_consent_change(visitor, 'followup_contact', True, consent_source='chat_text_extraction')
            record_consent_change(visitor, 'data_storage', True, consent_source='chat_text_extraction')
            if conversation.follow_up_offer_state != 'accepted':
                conversation.follow_up_offer_state = 'accepted'
                conversation.save(update_fields=['follow_up_offer_state', 'updated_at'])

        # 4. Extract contact person's name if explicitly introduced
        name_match = re.search(r'\b(?:my name is|i am|i\'m|this is|myself|name\s*[:\-])\s+([A-Z][a-zA-Z\s]{1,30})\b', msg)
        if name_match:
            candidate_name = name_match.group(1).strip()
            non_names = {'looking', 'trying', 'interested', 'working', 'searching', 'exploring', 'a student', 'student', 'from', 'at'}
            if not any(candidate_name.lower().startswith(nn) for nn in non_names) and len(candidate_name.split()) <= 4:
                rec = cls.upsert_extracted_field(
                    conversation, visitor, 'contact_name', candidate_name,
                    provenance='CONFIRMED', confidence=0.90, evidence_excerpt=msg, source_message_id=message_id,
                )
                if rec:
                    updated_fields.append(rec)
                if not visitor.full_name or visitor.full_name in ('Expo Visitor', 'Pending Registration'):
                    visitor.full_name = candidate_name
                    visitor.save(update_fields=['full_name', 'updated_at'])

        # 5. Extract company name if explicitly stated in message
        company_match = re.search(
            r'\b(?:company is|from|at|we are|work at|run)\s+([A-Z][A-Za-z0-9&\-\s]{2,45}?(?:Pvt\.?\s*Ltd\.?|Ltd\.?|Industries|Motors|Textiles|Mills|Logistics|Engineering|Pumps|Solutions|Tech|Software|Systems))\b',
            msg,
        )
        if not company_match:
            company_match = re.search(
                r'\b(?:my company|our company|my firm|our firm)\s+(?:is\s+)?([A-Z][A-Za-z0-9&\-\s]{2,40})\b',
                msg,
            )
        if company_match:
            comp_name = company_match.group(1).strip(' .,')
            rec = cls.upsert_extracted_field(
                conversation, visitor, 'company_name', comp_name,
                provenance='CONFIRMED', confidence=0.92, evidence_excerpt=msg, source_message_id=message_id,
            )
            if rec:
                updated_fields.append(rec)
            if visitor.is_anonymized is False and not visitor.company_name:
                visitor.company_name = comp_name
                visitor.save(update_fields=['company_name', 'updated_at'])

        # 6. Extract workforce/unit scale (e.g., "150 employees", "3 plants", "40 vehicles", "2 warehouses")
        scale_match = re.search(
            r'\b(\d{1,5}\s*(?:\+\s*)?(?:employees|workers|staff|machines|looms|vehicles|trucks|warehouses|plants|factories|units|shifts))\b',
            msg_lower,
        )
        if scale_match:
            scale_val = scale_match.group(1).strip()
            rec = cls.upsert_extracted_field(
                conversation, visitor, 'operational_scale', scale_val,
                provenance='CONFIRMED', confidence=0.93, evidence_excerpt=msg, source_message_id=message_id,
            )
            if rec:
                updated_fields.append(rec)
            if not visitor.operational_scale:
                visitor.operational_scale = scale_val
                visitor.save(update_fields=['operational_scale', 'updated_at'])

        # 7. Extract industry / business domain (CONFIRMED if explicitly named or first-person stated, else INFERRED)
        for domain_label, patterns in cls.DOMAIN_MAP:
            if any(re.search(p, msg_lower) for p in patterns):
                prov = 'CONFIRMED' if any(tok in msg_lower for tok in ['our ', 'we ', 'my ', 'company', 'factory', 'plant', 'shop']) else 'INFERRED'
                rec = cls.upsert_extracted_field(
                    conversation, visitor, 'industry_domain', domain_label,
                    provenance=prov, confidence=0.88 if prov == 'CONFIRMED' else 0.72,
                    evidence_excerpt=msg, source_message_id=message_id,
                )
                if rec:
                    updated_fields.append(rec)
                if prov == 'CONFIRMED' and not visitor.industry:
                    visitor.industry = domain_label
                    visitor.save(update_fields=['industry', 'updated_at'])
                break

        # 8. Extract existing tools/systems
        found_tools = [t.upper() if t in ('sap', 'erpnext') else t.title() for t in cls.EXISTING_TOOLS_PATTERNS if re.search(rf'\b{re.escape(t)}\b', msg_lower)]
        if found_tools:
            rec = cls.upsert_extracted_field(
                conversation, visitor, 'current_systems', ', '.join(sorted(set(found_tools))),
                provenance='CONFIRMED', confidence=0.90, evidence_excerpt=msg, source_message_id=message_id,
            )
            if rec:
                updated_fields.append(rec)

        # 9. Extract timeline / urgency
        for pat, label in cls.TIMELINE_PATTERNS:
            if re.search(pat, msg_lower):
                rec = cls.upsert_extracted_field(
                    conversation, visitor, 'timeline_urgency', label,
                    provenance='CONFIRMED', confidence=0.86, evidence_excerpt=msg, source_message_id=message_id,
                )
                if rec:
                    updated_fields.append(rec)
                break

        # 10. Primary challenge (confirmed if business enquiry with substantive description)
        ctx = ai_result.get('context_state', {}) or {}
        primary_prob = ctx.get('primary_problem') or ctx.get('known_so_far')
        if is_business and primary_prob and len(msg.split()) >= 5:
            rec = cls.upsert_extracted_field(
                conversation, visitor, 'primary_challenge', str(primary_prob)[:280],
                provenance='CONFIRMED' if visitor_intent_info.get('business_relevance_score', 0) >= 0.7 else 'INFERRED',
                confidence=round(float(visitor_intent_info.get('confidence_score', 0.75)), 2),
                evidence_excerpt=msg,
                source_message_id=message_id,
            )
            if rec:
                updated_fields.append(rec)

        # 11. Evaluate progressive follow-up readiness (without pushing!)
        cls.evaluate_follow_up_readiness(conversation, visitor, visitor_intent_info, ai_result)

        return updated_fields

    @classmethod
    def evaluate_follow_up_readiness(
        cls,
        conversation,
        visitor,
        visitor_intent_info: Dict[str, Any],
        ai_result: Dict[str, Any],
    ) -> str:
        """
        Determines whether the UI and AI assistant may present the progressive follow-up prompt.
        STRICT RULES:
        - NEVER offers to students, academic visitors, or general curiosity browsers.
        - Triggers automatically when a business prospect discusses operational solutions.
        - Accumulates cross-turn business evidence so multi-turn conversations qualify reliably.
        """
        if conversation.follow_up_offer_state in ('accepted', 'declined'):
            return conversation.follow_up_offer_state

        if visitor.email_verification_status == 'VERIFIED':
            conversation.follow_up_offer_state = 'accepted'
            conversation.save(update_fields=['follow_up_offer_state', 'updated_at'])
            return 'accepted'

        intent_cat = visitor_intent_info.get('visitor_intent', VisitorIntentCategory.UNCLEAR_INTENT)
        biz_rel = float(visitor_intent_info.get('business_relevance_score', 0.0))

        # STRICT SAFEGUARD: Never offer lead capture to students, academic, or career seekers
        if intent_cat in VisitorIntentCategory.NON_COMMERCIAL_CATEGORIES or visitor.visitor_category == 'student_academic':
            return conversation.follow_up_offer_state

        if intent_cat not in VisitorIntentCategory.BUSINESS_CATEGORIES and biz_rel < 0.60:
            return conversation.follow_up_offer_state

        if ai_result.get('is_error'):
            return conversation.follow_up_offer_state

        has_value_delivered = (
            conversation.messages.filter(role='assistant').count() >= 1
            or bool((ai_result.get('reply') or '').strip())
        )
        explicit_action_intent = intent_cat in (
            VisitorIntentCategory.DEMO_REQUEST,
            VisitorIntentCategory.PRICING_OR_PROPOSAL_ENQUIRY,
            VisitorIntentCategory.PARTNERSHIP_ENQUIRY,
        )
        has_confirmed_fields = ExtractedBusinessField.objects.filter(
            conversation=conversation,
            is_current=True,
            provenance='CONFIRMED',
        ).exists()

        # Cumulative cross-turn business tracking: count total business-intent turns in this conversation
        business_turn_count = IntentClassificationRecord.objects.filter(
            conversation=conversation,
            visitor_intent__in=VisitorIntentCategory.BUSINESS_CATEGORIES,
        ).count()

        is_genuine_business = (
            explicit_action_intent
            or has_confirmed_fields
            or biz_rel >= 0.60
            or business_turn_count >= 1
            or intent_cat == VisitorIntentCategory.BUSINESS_ENQUIRY
        )

        if has_value_delivered and is_genuine_business:
            if conversation.follow_up_offer_state == 'not_offered':
                conversation.follow_up_offer_state = 'offered'
                conversation.save(update_fields=['follow_up_offer_state', 'updated_at'])
        return conversation.follow_up_offer_state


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

