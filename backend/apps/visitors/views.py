import re
from datetime import datetime, timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from apps.visitors.models import Visitor, VisitorIdentity, VisitorConsent
from apps.visitors.privacy import record_consent_change
from apps.visitors.serializers import VisitorSerializer, VisitorRegistrationSerializer
from apps.consultations.services import BusinessDiscoveryExtractor
from apps.expo.models import ExpoEvent, ExpoEventDay
from apps.sessions_app.models import VisitorSession
from apps.conversations.models import Conversation, ConversationMessage
from apps.consultations.models import ConsultationState
from apps.core.models import ActivityAuditLog

def normalize_phone(phone_str):
    return re.sub(r'[^\d+]', '', phone_str)

class RegisterVisitorView(APIView):
    def post(self, request):
        from apps.expo.services import (
            SlotValidationError,
            get_active_event,
            get_or_init_access_config,
            register_authenticated_visitor,
        )

        event = get_active_event()
        access_cfg = get_or_init_access_config(event)

        if access_cfg.registration_mode in ('registered', 'scheduled'):
            from apps.expo.views import _resolve_verified_registered_session
            sess = _resolve_verified_registered_session(request)
            if not sess:
                return Response(
                    {
                        'error': 'Email OTP verification is required before completing registration.',
                        'code': 'OTP_AUTH_REQUIRED',
                    },
                    status=status.HTTP_401_UNAUTHORIZED,
                )
            try:
                result = register_authenticated_visitor(
                    event=event,
                    raw_data=request.data,
                    entry_channel=request.data.get('entry_channel', 'kiosk'),
                    ip_address=request.META.get('REMOTE_ADDR'),
                    qr_channel_token=request.data.get('qr_channel_token') or request.data.get('channel'),
                    authenticated_visitor=sess.visitor,
                    authenticated_session=sess,
                    event_day_id=request.data.get('event_day_id'),
                )
                return Response(result, status=status.HTTP_201_CREATED)
            except SlotValidationError as exc:
                return Response({'error': exc.message, 'code': exc.code}, status=exc.status_code)

        serializer = VisitorRegistrationSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({'error': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

        data = serializer.validated_data
        mobile_raw = data.get('mobile', '').strip()
        mobile_clean = normalize_phone(mobile_raw) if mobile_raw else ''
        email_clean = data['email'].strip().lower()

        # Check if returning visitor exists by email or mobile
        lookup_values = [email_clean]
        if mobile_clean:
            lookup_values.append(mobile_clean)

        existing_identity = VisitorIdentity.objects.filter(
            identity_value__in=lookup_values
        ).first()

        if existing_identity and existing_identity.visitor and existing_identity.visitor.full_name != 'Pending Registration':
            return Response({
                'error': 'A registered visitor profile already exists for this contact. Please use Continue Previous Visit with your email address.',
                'is_existing_visitor': True
            }, status=status.HTTP_409_CONFLICT)

        now_utc = datetime.now(timezone.utc)
        if existing_identity and existing_identity.visitor and existing_identity.visitor.full_name == 'Pending Registration':
            visitor = existing_identity.visitor
            visitor.full_name = data['full_name']
            visitor.company_name = data['company_name']
            visitor.industry = data['industry']
            visitor.designation = data['designation']
            visitor.save()
            # Ensure email identity exists and is verified
            VisitorIdentity.objects.update_or_create(
                visitor=visitor,
                identity_type='email',
                defaults={'identity_value': email_clean, 'is_verified': True, 'verified_at': now_utc}
            )
            # Ensure mobile identity exists if provided
            if mobile_clean:
                VisitorIdentity.objects.update_or_create(
                    visitor=visitor,
                    identity_type='mobile',
                    defaults={'identity_value': mobile_clean, 'is_verified': True, 'verified_at': now_utc}
                )
        else:
            visitor = Visitor.objects.create(
                full_name=data['full_name'],
                company_name=data['company_name'],
                industry=data['industry'],
                designation=data['designation'],
                visitor_mode='registered',
                visitor_category='business_prospect',
                email_verification_status='VERIFIED',
                email_verified_at=now_utc,
            )
            # Create email identity
            VisitorIdentity.objects.create(
                visitor=visitor,
                identity_type='email',
                identity_value=email_clean,
                is_verified=True,
                validation_status='VERIFIED',
                verified_at=now_utc
            )
            # Create mobile identity if provided
            if mobile_clean:
                VisitorIdentity.objects.create(
                    visitor=visitor,
                    identity_type='mobile',
                    identity_value=mobile_clean,
                    is_verified=True,
                    validation_status='VERIFIED',
                    verified_at=now_utc
                )

        # Store explicit consents with immutable consent event log (email report consent defaults False unless opted in)
        ip_addr = request.META.get('REMOTE_ADDR')
        record_consent_change(visitor, 'data_storage', data.get('consent_storage', True), consent_source='registration_modal', ip_address=ip_addr)
        record_consent_change(visitor, 'email_summary', bool(data.get('consent_email', False)), consent_source='registration_modal', ip_address=ip_addr)
        if 'consent_marketing' in data:
            record_consent_change(visitor, 'marketing', bool(data.get('consent_marketing', False)), consent_source='registration_modal', ip_address=ip_addr)

        # Use active Expo Event & Current Day
        current_day = ExpoEventDay.objects.filter(event=event, is_active=True, is_current=True).first()
        if not current_day:
            current_day = ExpoEventDay.objects.filter(event=event, is_active=True).order_by('day_number').first()
        if not current_day:
            current_day, _ = ExpoEventDay.objects.get_or_create(
                event=event,
                day_number=1,
                defaults={'theme': 'Smart Manufacturing & Enterprise AI', 'is_current': True}
            )

        # Create new Visitor Session
        session = VisitorSession.objects.create(
            visitor=visitor,
            expo_event=event,
            expo_day=current_day,
            access_mode='walk_in',
            ip_address=request.META.get('REMOTE_ADDR')
        )

        # Create initial Conversation for this visit
        conversation = Conversation.objects.create(
            visitor=visitor,
            session=session,
            title=f"Consultation with {visitor.full_name} ({visitor.company_name})"
        )

        # Initial Consultation State
        ConsultationState.objects.create(
            conversation=conversation,
            current_phase='discovery',
            discovered_industry=visitor.industry,
            current_focus='General Exploration',
            known_so_far='Visitor registered for consultation',
            still_to_clarify='Operational bottleneck or question to address',
            product_fit_status='pending',
            product_fit_title='Pending discovery',
            product_fit_message='No product recommendation until requirements are clear.',
            pending_questions=["What is the primary operational friction or bottleneck in your company?"]
        )

        # Initial Welcome Message from CALDIM AI
        initial_greeting = "Hello. Welcome to CALDIM IntelliSolve AI. What operational challenge or business requirement would you like to explore today?"

        ConversationMessage.objects.create(
            conversation=conversation,
            role='assistant',
            content=initial_greeting,
            metadata={
                'quick_replies': [],
                'sequence_number': 1,
                'context_state': {
                    'industry': visitor.industry,
                    'current_focus': 'General Exploration',
                    'known_so_far': 'Visitor registered',
                    'still_to_clarify': 'Operational bottleneck or question',
                    'stage': 'discovery',
                    'product_fit_status': 'pending',
                    'product_fit_title': 'Pending discovery',
                    'product_fit_message': 'No product recommendation until requirements are clear.'
                }
            }
        )

        ActivityAuditLog.objects.create(
            actor_type='visitor',
            actor_id=str(visitor.id),
            action='registered_and_session_started',
            resource_type='VisitorSession',
            resource_id=str(session.id),
            details={'mobile': mobile_clean, 'email': email_clean, 'day': current_day.day_number}
        )

        return Response({
            'success': True,
            'visitor': VisitorSerializer(visitor).data,
            'session': {
                'id': str(session.id),
                'session_token': str(session.session_token),
                'expo_day_number': current_day.day_number,
                'expo_event_name': event.name,
                'started_at': session.started_at.isoformat(),
            },
            'conversation_id': str(conversation.id),
            'greeting': initial_greeting
        }, status=status.HTTP_201_CREATED)

class VisitorProfileView(APIView):
    def get(self, request):
        token = request.headers.get('X-Session-Token')
        if not token:
            return Response({'error': 'Missing session token'}, status=status.HTTP_401_UNAUTHORIZED)
        session = VisitorSession.objects.filter(session_token=token, is_active=True).first()
        if not session:
            return Response({'error': 'Invalid or expired session'}, status=status.HTTP_401_UNAUTHORIZED)

        from apps.notifications.transcript_service import mask_email
        visitor = session.visitor
        data = dict(VisitorSerializer(visitor).data)
        verified_email = VisitorIdentity.objects.filter(
            visitor=visitor, identity_type='email', is_verified=True
        ).first()
        raw_email = (verified_email.identity_value if verified_email else visitor.primary_email) or ''
        consents_map = {c.consent_type: c.is_granted for c in visitor.consents.all()}
        data.update({
            'email_masked': mask_email(raw_email) if raw_email else '',
            'email_verification_status': visitor.email_verification_status,
            'has_email_summary_consent': bool(consents_map.get('email_summary', False)),
            'consents': consents_map,
        })
        return Response(data)


class UpgradeVisitorContactView(APIView):
    """
    Upgrades an active anonymous (or updating) visitor session cleanly with explicit consent
    and preserves existing conversation, attachments, and extracted business history without duplicating Visitor.
    """

    def post(self, request):
        token = request.headers.get('X-Session-Token') or request.data.get('session_token')
        if not token:
            return Response({'error': 'Active session token is required.'}, status=status.HTTP_401_UNAUTHORIZED)

        session = VisitorSession.objects.filter(session_token=token, is_active=True).first()
        if not session:
            session = VisitorSession.objects.filter(id=token, is_active=True).first()
        if not session:
            return Response({'error': 'Invalid or expired session.'}, status=status.HTTP_401_UNAUTHORIZED)

        visitor = session.visitor
        full_name = (request.data.get('full_name') or '').strip()
        company_name = (request.data.get('company_name') or '').strip()
        industry = (request.data.get('industry') or visitor.industry or '').strip()
        designation = (request.data.get('designation') or '').strip()
        email_raw = (request.data.get('email') or '').strip().lower()
        mobile_raw = (request.data.get('mobile') or '').strip()
        preferred_method = (request.data.get('preferred_contact_method') or 'email').strip()
        conversation_id = request.data.get('conversation_id')

        if not full_name:
            return Response({'error': 'Please provide your name to arrange a follow-up.'}, status=status.HTTP_400_BAD_REQUEST)
        if not email_raw and not mobile_raw:
            return Response({'error': 'Please provide an email address or phone number.'}, status=status.HTTP_400_BAD_REQUEST)
        if email_raw and '@' not in email_raw:
            return Response({'error': 'Please provide a valid email address format (e.g., name@company.com).'}, status=status.HTTP_400_BAD_REQUEST)

        ip_addr = request.META.get('REMOTE_ADDR')
        policy_version = (request.data.get('policy_version') or 'v1.0_expo_2026').strip()
        consent_storage = bool(request.data.get('consent_storage', True))
        consent_followup = bool(request.data.get('consent_followup', True))
        consent_email = bool(request.data.get('consent_email', consent_followup))
        consent_marketing = bool(request.data.get('consent_marketing', False))

        if not consent_followup:
            return Response(
                {'error': 'Explicit follow-up consent is required to submit contact details.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Check email collision with another registered visitor
        if email_raw:
            existing_other = (
                VisitorIdentity.objects.filter(identity_type='email', identity_value=email_raw)
                .exclude(visitor=visitor)
                .first()
            )
            if existing_other and existing_other.visitor and existing_other.visitor.visitor_mode == 'registered':
                return Response(
                    {
                        'error': 'This email is already registered from an earlier visit. Please use Existing User login to restore your profile, or use another email address.',
                        'is_existing_visitor': True,
                    },
                    status=status.HTTP_409_CONFLICT,
                )

        visitor.full_name = full_name
        if company_name:
            visitor.company_name = company_name
        if industry:
            visitor.industry = industry
        if designation:
            visitor.designation = designation
        visitor.preferred_contact_method = preferred_method
        visitor.visitor_mode = 'registered'
        if visitor.visitor_category == 'general_visitor':
            visitor.visitor_category = 'business_prospect'

        # Email ownership stays PENDING_VERIFICATION until OTP proof in P1 unless identity already verified
        if email_raw:
            email_ident, _ = VisitorIdentity.objects.get_or_create(
                visitor=visitor,
                identity_type='email',
                defaults={
                    'identity_value': email_raw,
                    'is_verified': False,
                    'validation_status': 'PENDING_VERIFICATION',
                },
            )
            if email_ident.identity_value != email_raw:
                email_ident.identity_value = email_raw
                email_ident.is_verified = False
                email_ident.verified_at = None
                email_ident.validation_status = 'PENDING_VERIFICATION'
                email_ident.save(update_fields=['identity_value', 'is_verified', 'verified_at', 'validation_status', 'updated_at'])

            visitor.email_verification_status = 'VERIFIED' if email_ident.is_verified else 'PENDING_VERIFICATION'

        if mobile_raw:
            mobile_clean = normalize_phone(mobile_raw)
            if mobile_clean:
                VisitorIdentity.objects.update_or_create(
                    visitor=visitor,
                    identity_type='mobile',
                    defaults={'identity_value': mobile_clean},
                )

        visitor.save()

        # Record full consent audit history (Safeguard #3)
        record_consent_change(visitor, 'data_storage', consent_storage, policy_version=policy_version, consent_source='progressive_followup_ui', ip_address=ip_addr)
        record_consent_change(visitor, 'followup_contact', consent_followup, policy_version=policy_version, consent_source='progressive_followup_ui', ip_address=ip_addr)
        record_consent_change(visitor, 'email_summary', consent_email, policy_version=policy_version, consent_source='progressive_followup_ui', ip_address=ip_addr)
        record_consent_change(visitor, 'marketing', consent_marketing, policy_version=policy_version, consent_source='progressive_followup_ui', ip_address=ip_addr)

        if conversation_id:
            conv = Conversation.objects.filter(id=conversation_id, visitor=visitor).first()
            if conv:
                conv.follow_up_offer_state = 'accepted'
                conv.save(update_fields=['follow_up_offer_state', 'updated_at'])
                if company_name:
                    BusinessDiscoveryExtractor.upsert_extracted_field(
                        conv, visitor, 'company_name', company_name, provenance='CONFIRMED', confidence=1.0, evidence_excerpt='Submitted via follow-up opt-in', verified_status='confirmed'
                    )
                if email_raw:
                    BusinessDiscoveryExtractor.upsert_extracted_field(
                        conv, visitor, 'contact_email', email_raw, provenance='CONFIRMED', confidence=1.0, evidence_excerpt='Submitted via follow-up opt-in', verified_status=visitor.email_verification_status.lower()
                    )

        ActivityAuditLog.objects.create(
            actor_type='visitor',
            actor_id=str(visitor.id),
            action='anonymous_visitor_upgraded_contact',
            resource_type='Visitor',
            resource_id=str(visitor.id),
            details={'email_provided': bool(email_raw), 'email_verification_status': visitor.email_verification_status},
            ip_address=ip_addr,
        )

        return Response({
            'success': True,
            'visitor': VisitorSerializer(visitor).data,
            'email_verification_status': visitor.email_verification_status,
            'message': 'Contact preferences captured. Thank you for sharing your details.',
        })

