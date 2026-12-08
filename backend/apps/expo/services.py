import re
from datetime import datetime, date, timedelta, timezone as dt_timezone
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.visitors.coordination import coordinated
from apps.consultations.models import ConsultationState
from apps.conversations.models import Conversation, ConversationMessage
from apps.core.models import ActivityAuditLog
from apps.expo.models import (
    ExpoEvent,
    ExpoEventDay,
    QrEntrySession,
    VisitorAccessConfiguration,
    VisitorRegistration,
    VisitorRegistrationField,
    VisitorRegistrationValue,
)
from apps.sessions_app.models import VisitorSession
from apps.visitors.models import Visitor, VisitorIdentity
from apps.visitors.privacy import record_consent_change


class SlotValidationError(Exception):
    def __init__(self, message: str, status_code: int = 400, code: str = 'VALIDATION_ERROR'):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


ExpoValidationError = SlotValidationError


DEFAULT_REGISTRATION_FIELDS: List[Dict[str, Any]] = [
    {
        'field_key': 'full_name',
        'label': 'Full Name',
        'field_type': 'text',
        'placeholder': 'e.g. Ramesh Sundaram',
        'options': [],
        'is_enabled': True,
        'is_required': True,
        'is_system': True,
        'display_order': 1,
    },
    {
        'field_key': 'email',
        'label': 'Email',
        'field_type': 'email',
        'placeholder': 'name@company.com',
        'options': [],
        'is_enabled': True,
        'is_required': True,
        'is_system': True,
        'display_order': 2,
    },
    {
        'field_key': 'company_name',
        'label': 'Company',
        'field_type': 'text',
        'placeholder': 'e.g. Kovai Heavy Pumps Ltd',
        'options': [],
        'is_enabled': True,
        'is_required': True,
        'is_system': True,
        'display_order': 3,
    },
    {
        'field_key': 'industry',
        'label': 'Industry',
        'field_type': 'select',
        'placeholder': 'Select your industry sector',
        'options': [
            'Manufacturing',
            'Textiles & Garments',
            'Automotive & Tier-1/2',
            'Logistics, Warehousing & 3PL',
            'Foundry & Steel Fabrication',
            'Engineering Consulting',
            'Healthcare & Pharma',
            'Other',
        ],
        'is_enabled': True,
        'is_required': True,
        'is_system': True,
        'display_order': 4,
    },
    {
        'field_key': 'designation',
        'label': 'Designation',
        'field_type': 'text',
        'placeholder': 'e.g. Operations Director',
        'options': [],
        'is_enabled': True,
        'is_required': False,
        'is_system': True,
        'display_order': 5,
    },
    {
        'field_key': 'mobile',
        'label': 'Mobile Number',
        'field_type': 'tel',
        'placeholder': '+91 98421 00000',
        'options': [],
        'is_enabled': True,
        'is_required': False,
        'is_system': True,
        'display_order': 6,
    },
    {
        'field_key': 'business_interest',
        'label': 'Business Interest',
        'field_type': 'textarea',
        'placeholder': 'Operational challenges or solutions you wish to explore',
        'options': [],
        'is_enabled': True,
        'is_required': False,
        'is_system': True,
        'display_order': 7,
    },
]


def normalize_phone(phone_str: str) -> str:
    return re.sub(r'[^\d+]', '', phone_str or '')


def normalize_registration_mode(mode: Any) -> str:
    raw = str(mode or '').strip().lower()
    if raw == 'scheduled':
        return 'registered'
    if raw in ('registered', 'walk_in'):
        return raw
    raise SlotValidationError("registration_mode must be 'registered' or 'walk_in'.")


def validate_timezone_name(tz_name: str) -> str:
    tz_clean = (tz_name or '').strip()
    if not tz_clean:
        raise SlotValidationError('Event timezone cannot be empty.')
    try:
        ZoneInfo(tz_clean)
    except ZoneInfoNotFoundError:
        raise SlotValidationError(f"Invalid IANA timezone '{tz_clean}'. Example: 'Asia/Kolkata' or 'UTC'.")
    return tz_clean


def get_event_zoneinfo(event: ExpoEvent) -> ZoneInfo:
    try:
        return ZoneInfo(event.timezone or 'Asia/Kolkata')
    except ZoneInfoNotFoundError:
        return ZoneInfo('UTC')


def get_active_event(event_slug: Optional[str] = None, create_if_missing: bool = True) -> ExpoEvent:
    if event_slug:
        event = ExpoEvent.objects.filter(slug=event_slug, is_active=True).first()
        if not event:
            raise SlotValidationError(
                f"Expo event '{event_slug}' was not found or is inactive.",
                status_code=404,
                code='EVENT_NOT_FOUND',
            )
        return event

    event = ExpoEvent.objects.filter(is_active=True).order_by('created_at').first()
    if event:
        return event

    if not create_if_missing:
        raise SlotValidationError('No active expo event is configured.', status_code=404, code='NO_ACTIVE_EVENT')

    event, _ = ExpoEvent.objects.get_or_create(
        slug='psg-alumni-expo-2026',
        defaults={'name': 'PSG Technology & Innovation Expo 2026', 'booth_number': 'B45',
                  'is_active': True, 'timezone': 'Asia/Kolkata'},
    )
    return event


def get_or_init_access_config(event: ExpoEvent) -> VisitorAccessConfiguration:
    cfg, _ = VisitorAccessConfiguration.objects.get_or_create(
        event=event,
        defaults={'registration_mode': 'walk_in', 'require_otp_verification': True},
    )
    dirty_fields: List[str] = []
    if cfg.registration_mode == 'scheduled':
        cfg.registration_mode = 'registered'
        dirty_fields.append('registration_mode')
    if cfg.registration_mode == 'registered' and not cfg.require_otp_verification:
        cfg.require_otp_verification = True
        dirty_fields.append('require_otp_verification')
    if dirty_fields:
        cfg.save(update_fields=[*dirty_fields, 'updated_at'])

    if not event.registration_fields.exists():
        for f_def in DEFAULT_REGISTRATION_FIELDS:
            VisitorRegistrationField.objects.get_or_create(
                event=event,
                field_key=f_def['field_key'],
                defaults=f_def,
            )
    return cfg


def get_effective_day_date(event: ExpoEvent, day: ExpoEventDay) -> Optional[date]:
    if day.date:
        if isinstance(day.date, str):
            try:
                return date.fromisoformat(day.date)
            except ValueError:
                return None
        return day.date
    if event.start_date and day.day_number:
        sd = date.fromisoformat(event.start_date) if isinstance(event.start_date, str) else event.start_date
        return sd + timedelta(days=max(0, day.day_number - 1))
    return None


def serialize_registration_field(f: VisitorRegistrationField) -> Dict[str, Any]:
    return {
        'id': str(f.id),
        'field_key': f.field_key,
        'label': f.label,
        'field_type': f.field_type,
        'placeholder': f.placeholder or '',
        'options': f.options or [],
        'is_enabled': f.is_enabled,
        'is_required': f.is_required,
        'is_system': f.is_system,
        'display_order': f.display_order,
    }


def serialize_event_day(day: ExpoEventDay, event: ExpoEvent) -> Dict[str, Any]:
    eff_date = get_effective_day_date(event, day)
    active_bookings = VisitorRegistration.objects.filter(
        event_day=day,
        is_active=True,
        status__in=['confirmed', 'checked_in'],
        registration_mode__in=['registered', 'scheduled'],
    ).count()
    return {
        'id': str(day.id),
        'day_number': day.day_number,
        'date': eff_date.isoformat() if eff_date else '',
        'theme': day.theme or '',
        'is_current': day.is_current,
        'registered_count': active_bookings,
    }


def serialize_visitor_registration(reg: VisitorRegistration) -> Dict[str, Any]:
    vals = {fv.field_key: fv.value for fv in reg.field_values.all()}
    mode_norm = 'registered' if reg.registration_mode == 'scheduled' else reg.registration_mode
    return {
        'id': str(reg.id),
        'visitor_id': str(reg.visitor_id),
        'visitor_name': reg.visitor.full_name,
        'company_name': reg.visitor.company_name,
        'industry': reg.visitor.industry,
        'designation': reg.visitor.designation,
        'email': reg.visitor.primary_email,
        'mobile': reg.visitor.primary_mobile,
        'business_interest': reg.visitor.business_interest,
        'event_id': str(reg.event_id),
        'event_name': reg.event.name,
        'day_number': reg.event_day.day_number if reg.event_day else None,
        'session_id': str(reg.session_id) if reg.session_id else None,
        'registration_mode': mode_norm,
        'status': reg.status,
        'entry_channel': reg.entry_channel,
        'field_values': vals,
        'registered_at': reg.created_at.isoformat(),
        'cancelled_at': reg.cancelled_at.isoformat() if reg.cancelled_at else None,
        'cancellation_reason': reg.cancellation_reason,
    }


def build_access_config_payload(event: ExpoEvent, now_utc: Optional[datetime] = None) -> Dict[str, Any]:
    from apps.staff.models import KioskConfig
    from apps.uploads.lifecycle import get_effective_retention_policy
    from django.conf import settings as dj_settings

    cfg = get_or_init_access_config(event)
    kiosk = KioskConfig.objects.filter(is_active=True).first() or KioskConfig.objects.create()
    policy = get_effective_retention_policy()
    days = list(event.days.filter(is_active=True).order_by('day_number'))
    current_day = next((d for d in days if d.is_current), days[0] if days else None)
    fields = [
        serialize_registration_field(f)
        for f in event.registration_fields.filter(is_active=True).order_by('display_order', 'created_at')
    ]
    return {
        'event': {
            'id': str(event.id),
            'name': event.name,
            'slug': event.slug,
            'description': event.description,
            'start_date': event.start_date.isoformat() if event.start_date else None,
            'end_date': event.end_date.isoformat() if event.end_date else None,
            'timezone': event.timezone,
            'current_day_number': current_day.day_number if current_day else None,
        },
        'kiosk': {
            'brand_name': kiosk.brand_name or 'CAL SmartAssist',
            'support_email': kiosk.support_email or getattr(dj_settings, 'EMAIL_HOST_USER', 'support@caldimengg.in'),
            'idle_timeout_seconds': int(kiosk.idle_timeout_seconds or 60),
            'idle_countdown_seconds': int(kiosk.idle_countdown_seconds or 15),
            'qr_upload_enabled': bool(kiosk.qr_upload_enabled),
            'auto_cleanup_visitor': bool(kiosk.auto_cleanup_visitor),
        },
        'retention_policy': {
            'retention_hours': int(policy.retention_hours or 120),
            'retention_days': policy.retention_days,
            'notice_text': policy.notice_text,
        },
        'registration_mode': cfg.registration_mode,
        'require_otp_verification': True if cfg.registration_mode == 'registered' else cfg.require_otp_verification,
        'qr_entry_enabled': cfg.qr_entry_enabled,
        'registered_instructions': cfg.registered_instructions,
        'walk_in_instructions': cfg.walk_in_instructions,
        'updated_at': cfg.updated_at.isoformat() if cfg.updated_at else None,
        'days': [serialize_event_day(d, event) for d in days],
        'registration_fields': fields,
    }


def extract_and_validate_dynamic_fields(
    event: ExpoEvent,
    raw_data: Dict[str, Any],
    verified_email: Optional[str] = None,
) -> Tuple[Dict[str, str], Dict[str, str]]:
    """
    Validates incoming registration payload against admin-configured VisitorRegistrationField definitions.
    Returns (validated_values_map, system_visitor_attrs).
    """
    fields = list(event.registration_fields.filter(is_active=True, is_enabled=True).order_by('display_order'))
    submitted_extra = raw_data.get('field_values') if isinstance(raw_data.get('field_values'), dict) else {}

    validated: Dict[str, str] = {}
    errors: Dict[str, str] = {}

    for field in fields:
        key = field.field_key
        raw_val = raw_data.get(key)
        if raw_val is None and key in submitted_extra:
            raw_val = submitted_extra.get(key)
        if raw_val is None and key == 'company_name':
            raw_val = raw_data.get('company') if raw_data.get('company') is not None else submitted_extra.get('company')
        if (raw_val is None or str(raw_val).strip() == '') and key == 'email' and verified_email:
            raw_val = verified_email

        val_str = str(raw_val).strip() if raw_val is not None else ''

        if field.is_required and not val_str:
            errors[key] = f"{field.label} is required."
            continue

        if val_str and field.field_type == 'email':
            if '@' not in val_str or '.' not in val_str.split('@')[-1]:
                errors[key] = f"Please enter a valid email address for {field.label}."
                continue
            val_str = val_str.lower()

        if val_str and field.field_type == 'tel':
            cleaned_tel = normalize_phone(val_str)
            if len(re.sub(r'\D', '', cleaned_tel)) < 7:
                errors[key] = f"Please enter a valid phone number for {field.label}."
                continue
            val_str = cleaned_tel

        validated[key] = val_str

    if errors:
        first_msg = next(iter(errors.values()))
        raise SlotValidationError(first_msg, status_code=400, code='FIELD_VALIDATION_ERROR')

    system_attrs = {
        'full_name': validated.get('full_name') or str(raw_data.get('full_name') or '').strip() or 'Registered Visitor',
        'email': (verified_email or validated.get('email') or str(raw_data.get('email') or '').strip()).lower(),
        'company_name': validated.get('company_name') or str(raw_data.get('company_name') or raw_data.get('company') or '').strip(),
        'industry': validated.get('industry') or str(raw_data.get('industry') or '').strip(),
        'designation': validated.get('designation') or str(raw_data.get('designation') or '').strip(),
        'mobile': normalize_phone(validated.get('mobile') or str(raw_data.get('mobile') or '').strip()),
        'business_interest': validated.get('business_interest') or str(raw_data.get('business_interest') or '').strip(),
    }
    return validated, system_attrs


def complete_scheduled_visitor_profile(
    event: ExpoEvent,
    visitor: Visitor,
    raw_data: Dict[str, Any],
    ip_address: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Completes profile details for an OTP-authenticated new visitor without duplicating Visitor records.
    """
    verified_ident = VisitorIdentity.objects.filter(
        visitor=visitor,
        identity_type='email',
        is_verified=True,
    ).first()
    if not verified_ident:
        raise SlotValidationError(
            'Email OTP verification is required before completing registration.',
            status_code=401,
            code='OTP_AUTH_REQUIRED',
        )

    validated_values, system_attrs = extract_and_validate_dynamic_fields(
        event,
        raw_data,
        verified_email=verified_ident.identity_value,
    )

    now_utc = datetime.now(dt_timezone.utc)
    with transaction.atomic():
        visitor.full_name = system_attrs['full_name']
        visitor.company_name = system_attrs['company_name']
        visitor.industry = system_attrs['industry']
        visitor.designation = system_attrs['designation']
        visitor.business_interest = system_attrs['business_interest']
        visitor.visitor_mode = 'registered'
        if visitor.visitor_category == 'general_visitor':
            visitor.visitor_category = 'business_prospect'
        visitor.email_verification_status = 'VERIFIED'
        visitor.email_verified_at = visitor.email_verified_at or now_utc
        visitor.last_seen_at = now_utc
        visitor.save()

        if system_attrs['mobile']:
            coordinated(visitor.pk, VisitorIdentity.objects.update_or_create,
                visitor=visitor,
                identity_type='mobile',
                defaults={
                    'identity_value': system_attrs['mobile'],
                    'is_verified': True,
                    'validation_status': 'VERIFIED',
                    'verified_at': now_utc,
                },
            )

        consent_storage = bool(raw_data.get('consent_storage', True))
        consent_email = bool(raw_data.get('consent_email', False))
        consent_marketing = bool(raw_data.get('consent_marketing', False))
        record_consent_change(visitor, 'data_storage', consent_storage, consent_source='registered_profile', ip_address=ip_address)
        record_consent_change(visitor, 'email_summary', consent_email, consent_source='registered_profile', ip_address=ip_address)
        if 'consent_marketing' in raw_data:
            record_consent_change(visitor, 'marketing', consent_marketing, consent_source='registered_profile', ip_address=ip_address)

    from apps.visitors.serializers import VisitorSerializer
    return {
        'success': True,
        'visitor': VisitorSerializer(visitor).data,
        'field_values': validated_values,
    }


complete_visitor_profile = complete_scheduled_visitor_profile


def register_authenticated_visitor(
    event: ExpoEvent,
    raw_data: Dict[str, Any],
    entry_channel: str = 'kiosk',
    ip_address: Optional[str] = None,
    qr_channel_token: Optional[str] = None,
    authenticated_visitor: Optional[Visitor] = None,
    authenticated_session: Optional[VisitorSession] = None,
    event_day_id: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Creates or confirms a registered visitor's consultation check-in after mandatory Email OTP auth.
    No time-slot reservation or capacity lock is applied.
    """
    cfg = get_or_init_access_config(event)
    if cfg.registration_mode != 'registered':
        raise SlotValidationError(
            'Registered Access (Email OTP) is not currently active for this event.',
            status_code=409,
            code='MODE_NOT_REGISTERED',
        )

    if not authenticated_visitor:
        raise SlotValidationError(
            'Email OTP verification is required before starting registration.',
            status_code=401,
            code='OTP_AUTH_REQUIRED',
        )

    verified_ident = VisitorIdentity.objects.filter(
        visitor=authenticated_visitor,
        identity_type='email',
        is_verified=True,
    ).first()
    if not verified_ident:
        raise SlotValidationError(
            'Verified email identity is required before entering consultation.',
            status_code=401,
            code='OTP_AUTH_REQUIRED',
        )

    target_day = None
    if event_day_id:
        target_day = ExpoEventDay.objects.filter(id=event_day_id, event=event, is_active=True).first()
    if not target_day:
        target_day = (
            event.days.filter(is_active=True, is_current=True).first()
            or event.days.filter(is_active=True).order_by('day_number').first()
        )
    if not target_day:
        target_day, _ = ExpoEventDay.objects.get_or_create(
            event=event,
            day_number=1,
            defaults={'theme': 'Industrial Automation & Smart Operations', 'is_current': True},
        )

    is_profile_incomplete = (
        not authenticated_visitor.full_name
        or authenticated_visitor.full_name == 'Pending Registration'
    )
    if is_profile_incomplete:
        validated_values, system_attrs = extract_and_validate_dynamic_fields(
            event,
            raw_data,
            verified_email=verified_ident.identity_value,
        )
    else:
        submitted_extra = raw_data.get('field_values') if isinstance(raw_data.get('field_values'), dict) else {}
        validated_values = {
            'full_name': authenticated_visitor.full_name,
            'email': verified_ident.identity_value,
            'company_name': authenticated_visitor.company_name,
            'industry': authenticated_visitor.industry,
            'designation': authenticated_visitor.designation,
            'mobile': authenticated_visitor.primary_mobile,
            'business_interest': authenticated_visitor.business_interest,
            **{k: str(v) for k, v in submitted_extra.items() if v is not None},
        }
        system_attrs = {
            'full_name': authenticated_visitor.full_name,
            'email': verified_ident.identity_value,
            'company_name': authenticated_visitor.company_name,
            'industry': authenticated_visitor.industry,
            'designation': authenticated_visitor.designation,
            'mobile': authenticated_visitor.primary_mobile,
            'business_interest': authenticated_visitor.business_interest,
        }

    email_clean = verified_ident.identity_value
    mobile_clean = system_attrs['mobile']
    now_dt = datetime.now(dt_timezone.utc)

    with transaction.atomic():
        visitor = authenticated_visitor
        if is_profile_incomplete:
            visitor.full_name = system_attrs['full_name']
            visitor.company_name = system_attrs['company_name']
            visitor.industry = system_attrs['industry']
            visitor.designation = system_attrs['designation']
            visitor.business_interest = system_attrs['business_interest']
            visitor.visitor_mode = 'registered'
            if visitor.visitor_category == 'general_visitor':
                visitor.visitor_category = 'business_prospect'
            visitor.email_verification_status = 'VERIFIED'
            visitor.email_verified_at = visitor.email_verified_at or now_dt
            visitor.last_seen_at = now_dt
            visitor.save()

            if mobile_clean:
                coordinated(visitor.pk, VisitorIdentity.objects.update_or_create,
                    visitor=visitor,
                    identity_type='mobile',
                    defaults={
                        'identity_value': mobile_clean,
                        'is_verified': True,
                        'validation_status': 'VERIFIED',
                        'verified_at': now_dt,
                    },
                )

        if is_profile_incomplete or 'consent_storage' in raw_data:
            consent_storage = bool(raw_data.get('consent_storage', True))
            consent_email = bool(raw_data.get('consent_email', True))
            consent_marketing = bool(raw_data.get('consent_marketing', False))
            record_consent_change(visitor, 'data_storage', consent_storage, consent_source=f'registered_{entry_channel}', ip_address=ip_address)
            record_consent_change(visitor, 'email_summary', consent_email, consent_source=f'registered_{entry_channel}', ip_address=ip_address)
            if 'consent_marketing' in raw_data:
                record_consent_change(visitor, 'marketing', consent_marketing, consent_source=f'registered_{entry_channel}', ip_address=ip_address)

        if authenticated_session:
            session = authenticated_session
            session.expo_event = event
            session.expo_day = target_day
            session.access_mode = 'registered'
            session.save(update_fields=['expo_event', 'expo_day', 'access_mode', 'updated_at'])
        else:
            session = VisitorSession.objects.create(
                visitor=visitor,
                expo_event=event,
                expo_day=target_day,
                access_mode='registered',
                ip_address=ip_address,
            )

        registration = VisitorRegistration.objects.create(
            visitor=visitor,
            event=event,
            event_day=target_day,
            session=session,
            registration_mode='registered',
            status='confirmed',
            entry_channel=entry_channel if entry_channel in ('kiosk', 'qr_mobile', 'staff') else 'kiosk',
        )

        field_objs = {
            f.field_key: f
            for f in event.registration_fields.filter(is_active=True)
        }
        for f_key, f_val in validated_values.items():
            f_obj = field_objs.get(f_key)
            VisitorRegistrationValue.objects.create(
                registration=registration,
                field=f_obj,
                field_key=f_key,
                field_label=f_obj.label if f_obj else f_key,
                value=f_val,
            )

        # Preserve prior conversation & 5-day continuity for returning visitors
        prior_conv = Conversation.objects.filter(visitor=visitor).order_by('-updated_at').first()
        if prior_conv and not is_profile_incomplete:
            conversation = prior_conv
            state = getattr(conversation, 'consultation_state', None)
            topic_summary = (state.current_focus if state and state.current_focus else conversation.topic_summary) or ''
            if topic_summary:
                initial_greeting = (
                    f"Welcome back to CALDIM, {visitor.full_name}! We found your existing profile for **{visitor.company_name or 'your organization'}**.\n\n"
                    f"Previously we discussed **{topic_summary}**. Would you like to resume that discussion or explore a new operational topic?"
                )
            else:
                initial_greeting = (
                    f"Welcome back to CALDIM, {visitor.full_name}! Great to see you at Day {target_day.day_number} of {event.name}. "
                    "How can CAL SmartAssist assist you today?"
                )
            ConversationMessage.objects.create(
                conversation=conversation,
                role='assistant',
                content=initial_greeting,
                metadata={
                    'quick_replies': [],
                    'is_registration_confirmation': True,
                    'day_number': target_day.day_number,
                },
            )
        else:
            title_suffix = f" ({visitor.company_name})" if visitor.company_name else ""
            conversation = Conversation.objects.create(
                visitor=visitor,
                session=session,
                title=f"Consultation with {visitor.full_name}{title_suffix}",
            )
            ConsultationState.objects.create(
                conversation=conversation,
                current_phase='discovery',
                discovered_industry=visitor.industry,
                current_focus='General Exploration',
                known_so_far=visitor.business_interest or 'Visitor registered for AI consultation',
                still_to_clarify='Operational bottleneck or question to address',
                product_fit_status='pending',
                product_fit_title='Pending discovery',
                product_fit_message='No product recommendation until requirements are clear.',
                pending_questions=['What is the primary operational friction or bottleneck in your company?'],
            )
            initial_greeting = (
                f"Hello {visitor.full_name}! Welcome to CAL SmartAssist at {event.name} (Day {target_day.day_number}). "
                "Your registration is complete. What operational challenge or business requirement would you like to explore today?"
            )
            ConversationMessage.objects.create(
                conversation=conversation,
                role='assistant',
                content=initial_greeting,
                metadata={
                    'quick_replies': [],
                    'sequence_number': 1,
                    'is_initial_greeting': True,
                    'day_number': target_day.day_number,
                },
            )

        if qr_channel_token:
            qr_sess = QrEntrySession.objects.filter(channel_token=qr_channel_token, event=event).first()
            if qr_sess and qr_sess.status != 'expired':
                qr_sess.status = 'completed'
                qr_sess.visitor = visitor
                qr_sess.visitor_session = session
                qr_sess.conversation = conversation
                qr_sess.registration = registration
                qr_sess.save()

        ActivityAuditLog.objects.create(
            actor_type='visitor',
            actor_id=str(visitor.id),
            action='visitor_registration_confirmed',
            resource_type='VisitorRegistration',
            resource_id=str(registration.id),
            details={
                'day_number': target_day.day_number,
                'entry_channel': entry_channel,
                'email': email_clean,
                'is_returning': not is_profile_incomplete,
            },
            ip_address=ip_address,
        )

    from apps.visitors.serializers import VisitorSerializer
    return {
        'success': True,
        'is_returning': not is_profile_incomplete,
        'registration': serialize_visitor_registration(registration),
        'visitor': VisitorSerializer(visitor).data,
        'session': {
            'id': str(session.id),
            'visitor_id': str(visitor.id),
            'session_token': str(session.session_token),
            'expo_day_number': target_day.day_number,
            'expo_event_name': event.name,
            'access_mode': 'registered',
            'started_at': session.started_at.isoformat(),
            'is_active': session.is_active,
        },
        'conversation_id': str(conversation.id),
        'greeting': initial_greeting,
    }


register_scheduled_visitor = register_authenticated_visitor


def cancel_visitor_registration(registration_id: Any, reason: str = '') -> Dict[str, Any]:
    with transaction.atomic():
        reg = VisitorRegistration.objects.select_related('event_day', 'visitor').filter(
            id=registration_id,
            is_active=True,
        ).first()
        if not reg:
            raise SlotValidationError('Registration record not found.', status_code=404, code='REGISTRATION_NOT_FOUND')
        if reg.status == 'cancelled':
            return serialize_visitor_registration(reg)

        reg.status = 'cancelled'
        reg.cancelled_at = timezone.now()
        reg.cancellation_reason = (reason or 'Cancelled by user/admin')[:255]
        reg.save(update_fields=['status', 'cancelled_at', 'cancellation_reason', 'updated_at'])

        ActivityAuditLog.objects.create(
            actor_type='staff',
            actor_id=str(reg.visitor_id),
            action='registration_cancelled',
            resource_type='VisitorRegistration',
            resource_id=str(reg.id),
            details={'reason': reg.cancellation_reason},
        )
        return serialize_visitor_registration(reg)


def get_registration_analytics(event: ExpoEvent, day_number_param: Any = 'all') -> Dict[str, Any]:
    cfg = get_or_init_access_config(event)
    days = list(event.days.filter(is_active=True).order_by('day_number'))

    is_all_days = str(day_number_param).lower() in ('all', '', 'none')
    target_day = None
    if not is_all_days:
        try:
            target_day = int(day_number_param)
        except (TypeError, ValueError):
            is_all_days = True

    reg_qs = VisitorRegistration.objects.filter(event=event, is_active=True)
    sess_qs = VisitorSession.objects.filter(expo_event=event)

    if not is_all_days and target_day is not None:
        reg_qs = reg_qs.filter(event_day__day_number=target_day)
        sess_qs = sess_qs.filter(expo_day__day_number=target_day)

    registered_active_regs = reg_qs.filter(
        registration_mode__in=['registered', 'scheduled'],
        status__in=['confirmed', 'checked_in'],
    )
    cancelled_regs = reg_qs.filter(status='cancelled')
    walk_in_sessions = sess_qs.filter(access_mode='walk_in')
    walk_in_unique_visitors = walk_in_sessions.values('visitor_id').distinct().count()

    per_day_stats = []
    for d in days:
        eff_date = get_effective_day_date(event, d)
        d_regs = VisitorRegistration.objects.filter(
            event=event,
            event_day=d,
            is_active=True,
            registration_mode__in=['registered', 'scheduled'],
        )
        d_booked = d_regs.filter(status__in=['confirmed', 'checked_in']).count()
        d_cancelled = d_regs.filter(status='cancelled').count()
        d_walkins = VisitorSession.objects.filter(expo_event=event, expo_day=d, access_mode='walk_in').values('visitor_id').distinct().count()
        per_day_stats.append({
            'day_number': d.day_number,
            'date': eff_date.isoformat() if eff_date else None,
            'theme': d.theme,
            'is_current': d.is_current,
            'registered_count': d_booked,
            'cancelled': d_cancelled,
            'walk_in_visitors': d_walkins,
        })

    active_reg_visitor_ids = list(registered_active_regs.values_list('visitor_id', flat=True).distinct())
    if active_reg_visitor_ids:
        engaged_visitors = Conversation.objects.filter(
            visitor_id__in=active_reg_visitor_ids,
            messages__role='user',
        ).values('visitor_id').distinct().count()
        conversion_rate_pct = round((engaged_visitors / len(active_reg_visitor_ids)) * 100, 1)
    else:
        engaged_visitors = 0
        conversion_rate_pct = 0.0

    return {
        'registration_mode': cfg.registration_mode,
        'selected_scope': 'all' if is_all_days else str(target_day),
        'total_registered_visitors': registered_active_regs.values('visitor_id').distinct().count(),
        'total_active_registrations': registered_active_regs.count(),
        'cancelled_registrations': cancelled_regs.count(),
        'walk_in_visitor_count': walk_in_unique_visitors,
        'walk_in_session_count': walk_in_sessions.count(),
        'engaged_registered_visitors': engaged_visitors,
        'registration_conversion_pct': conversion_rate_pct,
        'per_day': per_day_stats,
    }
