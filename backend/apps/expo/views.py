from datetime import date, timedelta
from urllib.parse import urlparse
import os

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.expo.branding import event_branding

from apps.consultations.models import ConsultationState
from apps.conversations.models import Conversation, ConversationMessage
from apps.core.models import ActivityAuditLog
from apps.core.permissions import (
    IsStaffAdmin,
    IsStaffManagerOrAdmin,
    IsStaffOrSuperAdmin,
    is_staff_request,
    is_staff_user,
    resolve_staff_context,
)
from apps.expo.models import (
    ExpoEventDay,
    QrEntrySession,
    VisitorRegistration,
    VisitorRegistrationField,
    VisitorRegistrationValue,
)
from apps.expo.services import (
    SlotValidationError,
    build_access_config_payload,
    cancel_visitor_registration,
    complete_scheduled_visitor_profile,
    get_active_event,
    get_or_init_access_config,
    get_registration_analytics,
    normalize_registration_mode,
    register_authenticated_visitor,
    serialize_event_day,
    serialize_registration_field,
    serialize_visitor_registration,
    validate_timezone_name,
)
from apps.sessions_app.models import VisitorSession
from apps.uploads.utils import generate_qr_data_url
from apps.uploads.views import get_network_ip
from apps.visitors.models import Visitor, VisitorIdentity
from apps.visitors.serializers import VisitorSerializer
from apps.core.permissions import resolve_visitor_session


class StaffExpoBaseView(APIView):
    permission_classes = [IsStaffOrSuperAdmin]


def _resolve_session_from_request(request) -> VisitorSession | None:
    return resolve_visitor_session(request)


def _resolve_verified_registered_session(request) -> VisitorSession | None:
    sess = _resolve_session_from_request(request)
    if not sess:
        return None
    has_verified_email = VisitorIdentity.objects.filter(
        visitor=sess.visitor,
        identity_type='email',
        is_verified=True,
    ).exists()
    if not has_verified_email:
        return None
    return sess


_resolve_verified_scheduled_session = _resolve_verified_registered_session


def _is_staff_request(request) -> bool:
    return is_staff_request(request)


def _is_authorized_for_registration(request, reg: VisitorRegistration) -> bool:
    if _is_staff_request(request):
        return True
    sess = _resolve_session_from_request(request)
    if sess and sess.visitor_id == reg.visitor_id:
        return True
    return False


def _build_qr_entry_url(request, event_slug: str, channel_token: str) -> str:
    network_ip = get_network_ip(request)
    port = os.getenv('FRONTEND_PORT', '')
    if not port:
        origin = request.headers.get('Origin') or request.headers.get('Referer') or ''
        if origin:
            parsed = urlparse(origin)
            if parsed.port:
                port = str(parsed.port)
    if not port:
        port = '5173' if getattr(settings, 'DEBUG', False) else '8000'
    return f"http://{network_ip}:{port}/?qr_entry=1&event={event_slug}&channel={channel_token}"


# ==============================================================================
# PUBLIC VISITOR / KIOSK / QR ENTRY ENDPOINTS
# ==============================================================================

class ActiveAccessModeView(APIView):
    """GET /api/v1/expo/access-mode/ — Returns active registration mode and event metadata."""

    def get(self, request):
        event_slug = request.query_params.get('event')
        try:
            event = get_active_event(event_slug=event_slug, create_if_missing=not bool(event_slug))
            cfg = get_or_init_access_config(event)
        except SlotValidationError as exc:
            return Response({'error': exc.message, 'code': exc.code}, status=exc.status_code)

        current_day = event.days.filter(is_active=True, is_current=True).first() or event.days.filter(is_active=True).order_by('day_number').first()
        return Response({
            'event_id': str(event.id),
            'event_name': event.name,
            'event_slug': event.slug,
            'booth_number': event.booth_number,
            'company_name': event.company_name,
            'website_url': event.website_url,
            'closing_message': event_branding(event).closing_message(),
            'timezone': event.timezone,
            'current_day_number': current_day.day_number if current_day else None,
            'registration_mode': cfg.registration_mode,
            'require_otp_verification': True if cfg.registration_mode == 'registered' else cfg.require_otp_verification,
            'qr_entry_enabled': cfg.qr_entry_enabled,
            'instructions': (
                cfg.registered_instructions
                if cfg.registration_mode == 'registered'
                else cfg.walk_in_instructions
            ),
        })


class PublicAccessConfigView(APIView):
    """GET /api/v1/expo/access-config/ — Public access config with enabled fields and event days."""

    def get(self, request):
        event_slug = request.query_params.get('event')
        try:
            event = get_active_event(event_slug=event_slug, create_if_missing=not bool(event_slug))
            is_auth = _is_staff_request(request) or (_resolve_verified_registered_session(request) is not None)
            payload = build_access_config_payload(event)
            payload['is_authenticated'] = is_auth
            payload['enabled_fields'] = [
                f for f in payload['registration_fields'] if f['is_enabled']
            ]
            return Response(payload)
        except SlotValidationError as exc:
            return Response({'error': exc.message, 'code': exc.code}, status=exc.status_code)


class PublicEventDaysView(APIView):
    """GET /api/v1/expo/days/ — Returns active expo days from database (requires OTP auth in registered mode)."""

    def get(self, request):
        event_slug = request.query_params.get('event')
        try:
            event = get_active_event(event_slug=event_slug, create_if_missing=not bool(event_slug))
            cfg = get_or_init_access_config(event)
        except SlotValidationError as exc:
            return Response({'error': exc.message, 'code': exc.code}, status=exc.status_code)

        if cfg.registration_mode == 'registered' and not (_is_staff_request(request) or _resolve_verified_registered_session(request)):
            return Response(
                {'error': 'Email OTP authentication is required before viewing event schedule.', 'code': 'OTP_AUTH_REQUIRED'},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        days = event.days.filter(is_active=True).order_by('day_number')
        return Response({
            'event_id': str(event.id),
            'event_name': event.name,
            'timezone': event.timezone,
            'days': [serialize_event_day(d, event) for d in days],
        })


class CompleteVisitorProfileView(APIView):
    """POST /api/v1/expo/profile/complete/ — Completes new visitor details after mandatory Email OTP verification."""

    def post(self, request):
        sess = _resolve_verified_registered_session(request)
        if not sess:
            return Response(
                {'error': 'Email OTP authentication is required before saving visitor profile.', 'code': 'OTP_AUTH_REQUIRED'},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        event_slug = request.data.get('event_slug') or request.query_params.get('event')
        try:
            event = get_active_event(event_slug=event_slug, create_if_missing=not bool(event_slug))
            result = complete_scheduled_visitor_profile(
                event=event,
                visitor=sess.visitor,
                raw_data=request.data,
                ip_address=request.META.get('REMOTE_ADDR'),
            )
            return Response(result, status=status.HTTP_200_OK)
        except SlotValidationError as exc:
            return Response({'error': exc.message, 'code': exc.code}, status=exc.status_code)


class VisitorRegistrationListCreateView(APIView):
    """
    POST /api/v1/expo/registrations/ — Completes/confirms registered visitor check-in after mandatory Email OTP auth.
    GET /api/v1/expo/registrations/ — Lists registrations for current session visitor or staff.
    """

    def get(self, request):
        if _is_staff_request(request):
            qs = VisitorRegistration.objects.filter(is_active=True).select_related('visitor', 'event', 'event_day').prefetch_related('field_values')
            return Response({'results': [serialize_visitor_registration(r) for r in qs[:100]]})

        sess = _resolve_session_from_request(request)
        if not sess:
            return Response({'error': 'Authentication or active session token required.'}, status=status.HTTP_401_UNAUTHORIZED)

        qs = VisitorRegistration.objects.filter(visitor=sess.visitor, is_active=True).select_related('visitor', 'event', 'event_day').prefetch_related('field_values')
        return Response({'results': [serialize_visitor_registration(r) for r in qs]})

    def post(self, request):
        event_slug = request.data.get('event_slug') or request.query_params.get('event')
        entry_channel = request.data.get('entry_channel', 'kiosk')
        qr_channel_token = request.data.get('qr_channel_token') or request.data.get('channel')
        event_day_id = request.data.get('event_day_id')
        ip_address = request.META.get('REMOTE_ADDR')

        sess = _resolve_verified_registered_session(request)
        if not sess:
            return Response(
                {'error': 'Email OTP verification is required before completing registration.', 'code': 'OTP_AUTH_REQUIRED'},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        try:
            event = get_active_event(event_slug=event_slug, create_if_missing=not bool(event_slug))
            result = register_authenticated_visitor(
                event=event,
                raw_data=request.data,
                entry_channel=entry_channel,
                ip_address=ip_address,
                qr_channel_token=qr_channel_token,
                authenticated_visitor=sess.visitor,
                authenticated_session=sess,
                event_day_id=event_day_id,
            )
            return Response(result, status=status.HTTP_201_CREATED)
        except SlotValidationError as exc:
            return Response({'error': exc.message, 'code': exc.code}, status=exc.status_code)


class VisitorRegistrationDetailView(APIView):
    """GET / PATCH /api/v1/expo/registrations/<registration_id>/"""

    def get(self, request, registration_id):
        reg = VisitorRegistration.objects.select_related('visitor', 'event', 'event_day').prefetch_related('field_values').filter(id=registration_id, is_active=True).first()
        if not reg:
            return Response({'error': 'Registration not found.'}, status=status.HTTP_404_NOT_FOUND)
        if not _is_authorized_for_registration(request, reg):
            return Response({'error': 'Unauthorized to access this registration.'}, status=status.HTTP_403_FORBIDDEN)
        return Response(serialize_visitor_registration(reg))

    def patch(self, request, registration_id):
        reg = VisitorRegistration.objects.select_related('visitor', 'event', 'event_day').filter(id=registration_id, is_active=True).first()
        if not reg:
            return Response({'error': 'Registration not found.'}, status=status.HTTP_404_NOT_FOUND)
        if not _is_authorized_for_registration(request, reg):
            return Response({'error': 'Unauthorized to modify this registration.'}, status=status.HTTP_403_FORBIDDEN)

        if reg.status == 'cancelled':
            return Response({'error': 'Cannot modify a cancelled registration.'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            visitor = reg.visitor
            for attr in ('full_name', 'company_name', 'industry', 'designation', 'business_interest'):
                if attr in request.data:
                    setattr(visitor, attr, str(request.data[attr] or '').strip())
            visitor.save()

            field_values = request.data.get('field_values')
            if isinstance(field_values, dict):
                fields_map = {f.field_key: f for f in reg.event.registration_fields.filter(is_active=True)}
                for k, v in field_values.items():
                    f_obj = fields_map.get(k)
                    VisitorRegistrationValue.objects.update_or_create(
                        registration=reg,
                        field_key=k,
                        defaults={
                            'field': f_obj,
                            'field_label': f_obj.label if f_obj else k,
                            'value': str(v or '').strip(),
                        },
                    )

            if 'status' in request.data and request.data['status'] in ('confirmed', 'checked_in'):
                reg.status = request.data['status']

            reg.save()
        reg.refresh_from_db()
        return Response({'success': True, 'registration': serialize_visitor_registration(reg)})


class CancelVisitorRegistrationView(APIView):
    """POST /api/v1/expo/registrations/<registration_id>/cancel/"""

    def post(self, request, registration_id):
        reg = VisitorRegistration.objects.select_related('visitor').filter(id=registration_id, is_active=True).first()
        if not reg:
            return Response({'error': 'Registration not found.'}, status=status.HTTP_404_NOT_FOUND)
        if not _is_authorized_for_registration(request, reg):
            return Response({'error': 'Unauthorized to cancel this registration.'}, status=status.HTTP_403_FORBIDDEN)

        reason = request.data.get('reason', '')
        try:
            updated = cancel_visitor_registration(registration_id, reason=reason)
            return Response({'success': True, 'registration': updated})
        except SlotValidationError as exc:
            return Response({'error': exc.message, 'code': exc.code}, status=exc.status_code)


class QrEntryCreateView(APIView):
    """POST /api/v1/expo/qr-entry/create/ — Creates a QR entry session & QR image for kiosk/mobile access."""

    def post(self, request):
        event_slug = request.data.get('event_slug')
        try:
            event = get_active_event(event_slug=event_slug, create_if_missing=not bool(event_slug))
            cfg = get_or_init_access_config(event)
        except SlotValidationError as exc:
            return Response({'error': exc.message, 'code': exc.code}, status=exc.status_code)

        if not cfg.qr_entry_enabled:
            return Response({'error': 'QR entry is currently disabled by administrator.'}, status=status.HTTP_403_FORBIDDEN)

        expires_at = timezone.now() + timedelta(minutes=20)
        qr_sess = QrEntrySession.objects.create(
            event=event,
            status='pending',
            expires_at=expires_at,
        )
        qr_url = _build_qr_entry_url(request, event.slug, str(qr_sess.channel_token))
        qr_image = generate_qr_data_url(qr_url)

        return Response({
            'channel_token': str(qr_sess.channel_token),
            'qr_url': qr_url,
            'qr_image': qr_image,
            'registration_mode': cfg.registration_mode,
            'expires_at': expires_at.isoformat(),
        }, status=status.HTTP_201_CREATED)


class QrEntryStatusView(APIView):
    """GET /api/v1/expo/qr-entry/<channel_token>/status/ — Polled by kiosk to auto-enter consultation when QR phone completes."""

    def get(self, request, channel_token):
        qr_sess = QrEntrySession.objects.select_related(
            'event', 'visitor', 'visitor_session', 'visitor_session__expo_day', 'conversation', 'registration'
        ).filter(channel_token=channel_token).first()
        if not qr_sess:
            return Response({'error': 'QR session not found.'}, status=status.HTTP_404_NOT_FOUND)

        if qr_sess.status != 'completed' and timezone.now() > qr_sess.expires_at:
            qr_sess.status = 'expired'
            qr_sess.save(update_fields=['status', 'updated_at'])

        payload = {
            'channel_token': str(qr_sess.channel_token),
            'status': qr_sess.status,
            'registration_mode': get_or_init_access_config(qr_sess.event).registration_mode,
            'expires_at': qr_sess.expires_at.isoformat(),
        }
        if qr_sess.status == 'completed' and qr_sess.visitor and qr_sess.visitor_session and qr_sess.conversation:
            sess = qr_sess.visitor_session
            first_msg = qr_sess.conversation.messages.order_by('created_at').first()
            payload['visitor'] = VisitorSerializer(qr_sess.visitor).data
            payload['session'] = {
                'id': str(sess.id),
                'visitor_id': str(qr_sess.visitor_id),
                'session_token': str(sess.session_token),
                'expo_day_number': sess.expo_day.day_number if sess.expo_day else 1,
                'expo_event_name': qr_sess.event.name,
                'access_mode': sess.access_mode,
                'started_at': sess.started_at.isoformat(),
                'is_active': sess.is_active,
            }
            payload['conversation_id'] = str(qr_sess.conversation_id)
            payload['greeting'] = first_msg.content if first_msg else ''
            if qr_sess.registration:
                payload['registration'] = serialize_visitor_registration(qr_sess.registration)
        return Response(payload)


class QrEntryConnectView(APIView):
    """POST /api/v1/expo/qr-entry/<channel_token>/connect/ — Marks QR session as scanned/connected on mobile."""

    def post(self, request, channel_token):
        qr_sess = QrEntrySession.objects.select_related('event').filter(channel_token=channel_token).first()
        if not qr_sess:
            return Response({'error': 'QR entry session not found.'}, status=status.HTTP_404_NOT_FOUND)
        if qr_sess.status == 'expired' or timezone.now() > qr_sess.expires_at:
            qr_sess.status = 'expired'
            qr_sess.save(update_fields=['status', 'updated_at'])
            return Response({'error': 'This QR code has expired.'}, status=status.HTTP_400_BAD_REQUEST)
        if qr_sess.status == 'pending':
            qr_sess.status = 'connected'
            qr_sess.save(update_fields=['status', 'updated_at'])
        return Response({'status': qr_sess.status, 'event_slug': qr_sess.event.slug})


class QrEntryCompleteWalkInView(APIView):
    """
    POST /api/v1/expo/qr-entry/<channel_token>/complete-walkin/
    In Walk-in mode, starts a direct walk-in session from mobile QR and syncs it with the kiosk.
    """

    def post(self, request, channel_token=None):
        event_slug = request.data.get('event_slug')
        qr_sess = None
        if channel_token:
            qr_sess = QrEntrySession.objects.select_related('event').filter(channel_token=channel_token).first()
            if not qr_sess:
                return Response({'error': 'QR entry session not found.'}, status=status.HTTP_404_NOT_FOUND)
            if qr_sess.status == 'expired' or timezone.now() > qr_sess.expires_at:
                return Response({'error': 'QR entry session has expired.'}, status=status.HTTP_400_BAD_REQUEST)
            event = qr_sess.event
        else:
            try:
                event = get_active_event(event_slug=event_slug, create_if_missing=not bool(event_slug))
            except SlotValidationError as exc:
                return Response({'error': exc.message, 'code': exc.code}, status=exc.status_code)

        cfg = get_or_init_access_config(event)
        if cfg.registration_mode != 'walk_in':
            return Response(
                {
                    'error': 'Registered Access (Email OTP) is active. Please verify your email and complete registration.',
                    'code': 'REGISTRATION_REQUIRED',
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        now_utc = timezone.now()
        current_day = event.days.filter(is_active=True, is_current=True).first() or event.days.filter(is_active=True).order_by('day_number').first()

        if qr_sess and qr_sess.status == 'completed' and qr_sess.visitor and qr_sess.visitor_session and qr_sess.conversation:
            sess = qr_sess.visitor_session
            first_msg = qr_sess.conversation.messages.order_by('created_at').first()
            return Response({
                'success': True,
                'visitor': VisitorSerializer(qr_sess.visitor).data,
                'session': {
                    'id': str(sess.id),
                    'visitor_id': str(qr_sess.visitor_id),
                    'session_token': str(sess.session_token),
                    'expo_day_number': sess.expo_day.day_number if sess.expo_day else 1,
                    'expo_event_name': event.name,
                    'access_mode': 'walk_in',
                    'started_at': sess.started_at.isoformat(),
                    'is_active': sess.is_active,
                },
                'conversation_id': str(qr_sess.conversation_id),
                'greeting': first_msg.content if first_msg else '',
            })

        with transaction.atomic():
            visitor = Visitor.objects.create(
                full_name='Expo Visitor',
                company_name='',
                industry='',
                designation='',
                visitor_mode='anonymous',
                visitor_category='general_visitor',
                business_intent='UNCLEAR_INTENT',
                email_verification_status='NOT_PROVIDED',
                retention_expires_at=now_utc + timedelta(hours=24),
                last_seen_at=now_utc,
            )
            session = VisitorSession.objects.create(
                visitor=visitor,
                expo_event=event,
                expo_day=current_day,
                access_mode='walk_in',
                ip_address=request.META.get('REMOTE_ADDR'),
            )
            conversation = Conversation.objects.create(
                visitor=visitor,
                session=session,
                title='New AI Consultation',
                status='active',
                completion_state='active',
                follow_up_offer_state='not_offered',
            )
            ConsultationState.objects.create(
                conversation=conversation,
                current_phase='discovery',
                current_focus='General Exploration',
                known_so_far='QR mobile walk-in consultation started',
                still_to_clarify='Visitor intent or operational topic',
                product_fit_status='pending',
                product_fit_title='Pending discovery',
                product_fit_message='Understanding visitor intent before any recommendation.',
            )
            greeting = (
                f"Hi there! Welcome to CAL SmartAssist at {event.name}. "
                "Feel free to ask anything—whether you're exploring our solutions, looking for ideas, or have a question about how our platforms work."
            )
            ConversationMessage.objects.create(
                conversation=conversation,
                role='assistant',
                content=greeting,
                metadata={'quick_replies': [], 'sequence_number': 1, 'is_initial_greeting': True, 'entry_channel': 'qr_mobile'},
            )
            if qr_sess:
                qr_sess.status = 'completed'
                qr_sess.visitor = visitor
                qr_sess.visitor_session = session
                qr_sess.conversation = conversation
                qr_sess.save()

            ActivityAuditLog.objects.create(
                actor_type='visitor',
                actor_id=str(visitor.id),
                action='qr_walkin_session_started',
                resource_type='VisitorSession',
                resource_id=str(session.id),
                details={'day': current_day.day_number if current_day else None, 'mode': 'walk_in'},
                ip_address=request.META.get('REMOTE_ADDR'),
            )

        return Response({
            'success': True,
            'visitor': VisitorSerializer(visitor).data,
            'session': {
                'id': str(session.id),
                'visitor_id': str(visitor.id),
                'session_token': str(session.session_token),
                'expo_day_number': current_day.day_number if current_day else 1,
                'expo_event_name': event.name,
                'access_mode': 'walk_in',
                'started_at': session.started_at.isoformat(),
                'is_active': session.is_active,
            },
            'conversation_id': str(conversation.id),
            'greeting': greeting,
        }, status=status.HTTP_201_CREATED)


# ==============================================================================
# ADMIN COMMAND CENTER ENDPOINTS
# ==============================================================================

class AdminAccessConfigView(APIView):
    """GET / PATCH /api/v1/dashboard/expo-access-config/"""
    permission_classes = [IsStaffAdmin]

    def get(self, request):
        event = get_active_event()
        return Response(build_access_config_payload(event))

    def patch(self, request):
        event = get_active_event()
        cfg = get_or_init_access_config(event)

        if 'event_name' in request.data:
            name_val = str(request.data['event_name'] or '').strip()
            if not name_val:
                return Response({'error': 'Event name cannot be empty.'}, status=status.HTTP_400_BAD_REQUEST)
            event.name = name_val

        if 'description' in request.data:
            event.description = str(request.data['description'] or '').strip()

        if 'booth_number' in request.data:
            booth_val = str(request.data['booth_number'] or '').strip()
            if len(booth_val) > 32:
                return Response({'error': 'Booth number is too long.'}, status=status.HTTP_400_BAD_REQUEST)
            event.booth_number = booth_val

        if 'timezone' in request.data:
            try:
                event.timezone = validate_timezone_name(request.data['timezone'])
            except SlotValidationError as exc:
                return Response({'error': exc.message}, status=exc.status_code)

        if 'start_date' in request.data:
            sd = request.data['start_date']
            event.start_date = date.fromisoformat(str(sd)) if sd else None
        if 'end_date' in request.data:
            ed = request.data['end_date']
            event.end_date = date.fromisoformat(str(ed)) if ed else None

        event.save()

        if 'registration_mode' in request.data:
            try:
                cfg.registration_mode = normalize_registration_mode(request.data['registration_mode'])
            except SlotValidationError as exc:
                return Response({'error': exc.message}, status=status.HTTP_400_BAD_REQUEST)

        for bool_field in ('require_otp_verification', 'qr_entry_enabled'):
            if bool_field in request.data:
                setattr(cfg, bool_field, bool(request.data[bool_field]))

        if cfg.registration_mode == 'registered':
            cfg.require_otp_verification = True

        if 'registered_instructions' in request.data:
            cfg.registered_instructions = str(request.data['registered_instructions'] or '').strip()
        elif 'scheduled_instructions' in request.data:
            cfg.registered_instructions = str(request.data['scheduled_instructions'] or '').strip()
        if 'walk_in_instructions' in request.data:
            cfg.walk_in_instructions = str(request.data['walk_in_instructions'] or '').strip()

        cfg.save()

        _, _, _, actor = resolve_staff_context(request) if hasattr(request, 'user') else (False, None, None, 'staff')
        ActivityAuditLog.objects.create(
            actor_type='staff',
            actor_id=actor,
            action='expo_access_config_updated',
            resource_type='VisitorAccessConfiguration',
            resource_id=str(cfg.id),
            details={'registration_mode': cfg.registration_mode, 'timezone': event.timezone},
        )

        return Response({
            'success': True,
            'message': 'Visitor access configuration saved.',
            'config': build_access_config_payload(event),
        })


class AdminEventDayListCreateView(APIView):
    """GET / POST /api/v1/dashboard/expo-days/"""
    permission_classes = [IsStaffAdmin]

    def get(self, request):
        event = get_active_event()
        days = event.days.filter(is_active=True).order_by('day_number')
        return Response({'days': [serialize_event_day(d, event) for d in days]})

    def post(self, request):
        event = get_active_event()
        existing_max = event.days.filter(is_active=True).order_by('-day_number').first()
        next_num = (existing_max.day_number + 1) if existing_max else 1

        try:
            day_number = int(request.data.get('day_number') or next_num)
        except (TypeError, ValueError):
            return Response({'error': 'Invalid day_number.'}, status=status.HTTP_400_BAD_REQUEST)

        if day_number < 1:
            return Response({'error': 'day_number must be >= 1.'}, status=status.HTTP_400_BAD_REQUEST)

        if ExpoEventDay.objects.filter(event=event, day_number=day_number, is_active=True).exists():
            return Response({'error': f'Day {day_number} already exists.'}, status=status.HTTP_400_BAD_REQUEST)

        day_date_raw = request.data.get('date') or None
        day_date = None
        if day_date_raw:
            try:
                day_date = date.fromisoformat(str(day_date_raw))
            except ValueError:
                return Response({'error': 'Invalid date format. Use YYYY-MM-DD.'}, status=status.HTTP_400_BAD_REQUEST)
        theme = str(request.data.get('theme') or 'Exhibition Operations Track').strip()
        is_current = bool(request.data.get('is_current', False))

        with transaction.atomic():
            if is_current:
                ExpoEventDay.objects.filter(event=event).update(is_current=False)
            day = ExpoEventDay.objects.filter(event=event, day_number=day_number).first()
            if day:
                day.date = day_date
                day.theme = theme
                day.is_current = is_current
                day.is_active = True
                day.save()
            else:
                day = ExpoEventDay.objects.create(
                    event=event,
                    day_number=day_number,
                    date=day_date,
                    theme=theme,
                    is_current=is_current,
                )

        return Response({'success': True, 'day': serialize_event_day(day, event)}, status=status.HTTP_201_CREATED)


class AdminEventDayDetailView(APIView):
    """PATCH / DELETE /api/v1/dashboard/expo-days/<day_id>/"""
    permission_classes = [IsStaffAdmin]

    def patch(self, request, day_id):
        day = ExpoEventDay.objects.select_related('event').filter(id=day_id, is_active=True).first()
        if not day:
            return Response({'error': 'Event day not found.'}, status=status.HTTP_404_NOT_FOUND)

        if 'date' in request.data:
            raw_d = request.data['date']
            if raw_d:
                try:
                    day.date = date.fromisoformat(str(raw_d))
                except ValueError:
                    return Response({'error': 'Invalid date format. Use YYYY-MM-DD.'}, status=status.HTTP_400_BAD_REQUEST)
            else:
                day.date = None
        if 'theme' in request.data:
            day.theme = str(request.data['theme'] or '').strip()
        if 'is_current' in request.data and bool(request.data['is_current']):
            ExpoEventDay.objects.filter(event=day.event).update(is_current=False)
            day.is_current = True
        if 'day_number' in request.data:
            try:
                new_num = int(request.data['day_number'])
            except (TypeError, ValueError):
                return Response({'error': 'Invalid day_number.'}, status=status.HTTP_400_BAD_REQUEST)
            if new_num != day.day_number and ExpoEventDay.objects.filter(event=day.event, day_number=new_num, is_active=True).exists():
                return Response({'error': f'Day {new_num} already exists.'}, status=status.HTTP_400_BAD_REQUEST)
            day.day_number = new_num

        day.save()
        return Response({'success': True, 'day': serialize_event_day(day, day.event)})

    def delete(self, request, day_id):
        day = ExpoEventDay.objects.select_related('event').filter(id=day_id, is_active=True).first()
        if not day:
            return Response({'error': 'Event day not found.'}, status=status.HTTP_404_NOT_FOUND)

        active_regs = VisitorRegistration.objects.filter(
            event_day=day, is_active=True, status__in=['confirmed', 'checked_in']
        ).count()
        if active_regs > 0:
            return Response(
                {'error': f'Cannot delete Day {day.day_number} because {active_regs} active visitor registration(s) exist.'},
                status=status.HTTP_409_CONFLICT,
            )

        if day.event.days.filter(is_active=True).count() <= 1:
            return Response({'error': 'At least one event day must remain configured.'}, status=status.HTTP_400_BAD_REQUEST)

        was_current = day.is_current
        day.is_active = False
        day.is_current = False
        day.save(update_fields=['is_active', 'is_current', 'updated_at'])

        if was_current:
            fallback = day.event.days.filter(is_active=True).order_by('day_number').first()
            if fallback:
                fallback.is_current = True
                fallback.save(update_fields=['is_current', 'updated_at'])

        return Response({'success': True, 'message': f'Day {day.day_number} removed.'})


class AdminRegistrationFieldsView(APIView):
    """GET / PUT / PATCH /api/v1/dashboard/expo-fields/"""
    permission_classes = [IsStaffAdmin]

    def get(self, request):
        event = get_active_event()
        get_or_init_access_config(event)
        fields = event.registration_fields.filter(is_active=True).order_by('display_order', 'created_at')
        return Response({'fields': [serialize_registration_field(f) for f in fields]})

    def put(self, request):
        return self.patch(request)

    def patch(self, request):
        event = get_active_event()
        get_or_init_access_config(event)
        fields_payload = request.data.get('fields')
        if not isinstance(fields_payload, list):
            return Response({'error': 'Expected a list of fields under "fields".'}, status=status.HTTP_400_BAD_REQUEST)

        enabled_count = sum(1 for item in fields_payload if item.get('is_enabled', True))
        if enabled_count == 0:
            return Response({'error': 'At least one registration field must remain enabled.'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            seen_keys = set()
            for idx, item in enumerate(fields_payload):
                raw_key = str(item.get('field_key') or '').strip().lower()
                raw_key = '_'.join(raw_key.split())
                if not raw_key:
                    label_slug = ''.join(ch if ch.isalnum() else '_' for ch in str(item.get('label') or 'field').lower()).strip('_')
                    raw_key = label_slug or f'custom_field_{idx + 1}'
                seen_keys.add(raw_key)

                is_enabled = bool(item.get('is_enabled', True))
                is_required = bool(item.get('is_required', False)) and is_enabled
                field_type = item.get('field_type', 'text')
                if field_type not in ('text', 'email', 'tel', 'select', 'textarea'):
                    field_type = 'text'

                VisitorRegistrationField.objects.update_or_create(
                    event=event,
                    field_key=raw_key,
                    defaults={
                        'label': str(item.get('label') or raw_key.replace('_', ' ').title()).strip(),
                        'field_type': field_type,
                        'placeholder': str(item.get('placeholder') or '').strip(),
                        'options': item.get('options') if isinstance(item.get('options'), list) else [],
                        'is_enabled': is_enabled,
                        'is_required': is_required,
                        'is_system': bool(item.get('is_system', False)) or raw_key in (
                            'full_name', 'email', 'company_name', 'industry', 'designation', 'mobile', 'business_interest'
                        ),
                        'display_order': int(item.get('display_order', idx + 1)),
                        'is_active': True,
                    },
                )

            event.registration_fields.filter(is_system=False).exclude(field_key__in=seen_keys).update(
                is_active=False, is_enabled=False
            )

        updated = event.registration_fields.filter(is_active=True).order_by('display_order', 'created_at')
        return Response({
            'success': True,
            'message': 'Visitor registration fields updated.',
            'fields': [serialize_registration_field(f) for f in updated],
        })


class AdminRegistrationListView(APIView):
    """GET /api/v1/dashboard/registrations/"""
    permission_classes = [IsStaffManagerOrAdmin]

    def get(self, request):
        event = get_active_event()
        qs = (
            VisitorRegistration.objects.filter(event=event, is_active=True)
            .select_related('visitor', 'event', 'event_day')
            .prefetch_related('field_values')
            .order_by('-created_at')
        )

        day_number = request.query_params.get('day_number')
        reg_status = request.query_params.get('status')
        mode = request.query_params.get('registration_mode')
        search = (request.query_params.get('search') or '').strip()

        if day_number and str(day_number).lower() != 'all':
            try:
                qs = qs.filter(event_day__day_number=int(day_number))
            except ValueError:
                pass
        if reg_status and reg_status.lower() != 'all':
            qs = qs.filter(status=reg_status)
        if mode and mode.lower() != 'all':
            qs = qs.filter(registration_mode=mode)
        if search:
            qs = qs.filter(
                Q(visitor__full_name__icontains=search)
                | Q(visitor__company_name__icontains=search)
                | Q(visitor__identities__identity_value__icontains=search)
            ).distinct()

        return Response({
            'count': qs.count(),
            'results': [serialize_visitor_registration(r) for r in qs[:200]],
        })


class AdminRegistrationAnalyticsView(APIView):
    """GET /api/v1/dashboard/registrations/analytics/"""
    permission_classes = [IsStaffManagerOrAdmin]

    def get(self, request):
        event = get_active_event()
        day_param = request.query_params.get('day_number') or request.query_params.get('day', 'all')
        return Response(get_registration_analytics(event, day_number_param=day_param))
