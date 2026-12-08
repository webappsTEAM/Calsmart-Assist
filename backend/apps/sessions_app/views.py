from datetime import datetime, timezone, timedelta
from uuid import UUID
from secrets import compare_digest
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone as dj_timezone
from django.contrib.auth.hashers import check_password
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from apps.visitors.models import Visitor, VisitorIdentity
from apps.visitors.serializers import VisitorSerializer
from apps.expo.models import ExpoEvent, ExpoEventDay
from apps.sessions_app.models import VisitorSession
from apps.conversations.models import Conversation, ConversationMessage
from apps.consultations.models import ConsultationState
from apps.core.models import ActivityAuditLog

class RestoreSessionView(APIView):
    def post(self, request):
        identifier = request.data.get('identifier', '').strip()
        otp = request.data.get('otp', '').strip()

        if not identifier or not otp:
            return Response({'error': 'Registered email address and verification code are required.'}, status=status.HTTP_400_BAD_REQUEST)

        # Enforce email-only authentication for returning visitors
        if '@' not in identifier:
            return Response({'error': 'Returning visitors must authenticate using their registered email address.'}, status=status.HTTP_400_BAD_REQUEST)

        clean_id = identifier.lower().strip()
        identity = VisitorIdentity.objects.filter(identity_type='email', identity_value=clean_id).first()

        if not identity:
            return Response({'error': 'No visitor found for this email address. Please register first.'}, status=status.HTTP_404_NOT_FOUND)

        now = datetime.now(timezone.utc)
        
        # Check maximum verification attempts
        max_attempts = getattr(settings, 'OTP_MAX_ATTEMPTS', 3)
        if identity.otp_attempts >= max_attempts:
            return Response({'error': 'Maximum verification attempts exceeded. Please request a new OTP.'}, status=status.HTTP_400_BAD_REQUEST)

        if not identity.otp_code or not identity.otp_expires_at or identity.otp_expires_at < now:
            return Response({'error': 'Verification code has expired. Please request a new OTP.'}, status=status.HTTP_400_BAD_REQUEST)

        # Timing-safe cryptographic hash validation
        is_valid = check_password(otp, identity.otp_code)

        if not is_valid:
            identity.otp_attempts += 1
            identity.save(update_fields=['otp_attempts'])
            remaining = max(0, max_attempts - identity.otp_attempts)
            return Response({
                'error': f'Invalid verification code. {remaining} attempt(s) remaining.'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Invalidate OTP on successful verification
        identity.is_verified = True
        identity.verified_at = now
        identity.otp_code = None
        identity.otp_attempts = 0
        identity.save(update_fields=['is_verified', 'verified_at', 'otp_code', 'otp_attempts'])

        visitor = identity.visitor
        
        from apps.expo.services import get_active_event, get_or_init_access_config
        event = get_active_event()
        access_cfg = get_or_init_access_config(event)
        current_day = ExpoEventDay.objects.filter(event=event, is_active=True, is_current=True).first()
        if not current_day:
            current_day = ExpoEventDay.objects.filter(event=event, is_active=True).order_by('day_number').first()
        if not current_day:
            current_day, _ = ExpoEventDay.objects.get_or_create(
                event=event,
                day_number=1,
                defaults={'theme': 'Industrial Automation & Smart Operations', 'is_current': True}
            )

        # Create a new session for today's visit
        new_session = VisitorSession.objects.create(
            visitor=visitor,
            expo_event=event,
            expo_day=current_day,
            access_mode=access_cfg.registration_mode,
            ip_address=request.META.get('REMOTE_ADDR')
        )

        # Retrieve prior conversations
        last_conversation = Conversation.objects.filter(visitor=visitor).order_by('-created_at').first()
        active_conversation_id = None
        topic_summary = ""

        if last_conversation:
            active_conversation_id = str(last_conversation.id)
            state = getattr(last_conversation, 'consultation_state', None)
            if state and state.core_pain_point:
                topic_summary = state.core_pain_point
            elif last_conversation.topic_summary:
                topic_summary = last_conversation.topic_summary

        if topic_summary:
            greeting = f"Welcome back to CALDIM, {visitor.full_name}! During your previous visit, we discussed challenges regarding **{topic_summary}** at **{visitor.company_name}**.\n\nWould you like to resume that discussion, explore the recommended architecture and proposal, or examine another operational topic today?"
        else:
            greeting = f"Welcome back to CALDIM, {visitor.full_name}! Great to see you again at Day {current_day.day_number} of the PSG Alumni Expo. Would you like to review your previous consultation or explore new solution capabilities for {visitor.company_name}?"

        # Attach greeting message to conversation if resuming
        if last_conversation:
            ConversationMessage.objects.create(
                conversation=last_conversation,
                role='assistant',
                content=greeting,
                metadata={'quick_replies': ['Resume Previous Topic', 'View Proposed Solution', 'Start New Topic']}
            )

        ActivityAuditLog.objects.create(
            actor_type='visitor',
            actor_id=str(visitor.id),
            action='returning_visitor_restored',
            resource_type='VisitorSession',
            resource_id=str(new_session.id),
            details={'day': current_day.day_number, 'visits_count': visitor.sessions.count()}
        )

        return Response({
            'success': True,
            'visitor': VisitorSerializer(visitor).data,
            'session': {
                'id': str(new_session.id),
                'session_token': str(new_session.session_token),
                'expo_day_number': current_day.day_number,
                'expo_event_name': event.name,
                'started_at': new_session.started_at.isoformat(),
            },
            'active_conversation_id': active_conversation_id,
            'greeting': greeting
        })

class EndSessionView(APIView):
    def post(self, request, session_id):
        from django.db import transaction
        from apps.core.permissions import is_staff_request
        from apps.visitors.privacy import record_consent_change
        from apps.notifications.transcript_service import enqueue_transcript_report_job, mask_email

        try:
            session_id = UUID(str(session_id))
        except (ValueError, TypeError, AttributeError):
            return Response({'error': 'Invalid session identifier.'}, status=status.HTTP_400_BAD_REQUEST)
        if 'send_report_email' in request.data and type(request.data['send_report_email']) is not bool:
            return Response({'error': 'send_report_email must be a boolean.'}, status=status.HTTP_400_BAD_REQUEST)
        if not isinstance(request.data.get('closure_reason', ''), str):
            return Response({'error': 'closure_reason must be a string.'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            session = VisitorSession.objects.select_for_update().select_related('visitor').filter(id=session_id).first()
            if not session:
                session = VisitorSession.objects.select_for_update().select_related('visitor').filter(session_token=session_id).first()

            if not session:
                return Response({'error': 'Session not found.'}, status=status.HTTP_404_NOT_FOUND)

            # Require the exact session secret even for an idempotent retry after closure.
            token = request.headers.get('X-Session-Token', '')
            if not is_staff_request(request) and not compare_digest(token, str(session.session_token)):
                return Response({'error': 'Unauthorized: You cannot close another visitor session.'}, status=status.HTTP_403_FORBIDDEN)

            now = datetime.now(timezone.utc)
            closure_reason = (request.data.get('closure_reason') or 'visitor_logout').strip()[:40]
            has_send_flag = 'send_report_email' in request.data
            send_flag = bool(request.data.get('send_report_email'))

            if not session.is_active:
                return Response({
                    'success': True, 'session_id': str(session.id), 'is_active': False,
                    'ended_at': session.ended_at.isoformat() if session.ended_at else None,
                    'closure_reason': session.closure_reason,
                    'report_status': 'already_closed',
                })

            visitor = session.visitor
            if has_send_flag and send_flag:
                verified_email = VisitorIdentity.objects.filter(
                    visitor=visitor, identity_type='email', is_verified=True
                ).first()
                if visitor.visitor_mode == 'anonymous' or visitor.is_anonymized or not verified_email:
                    session.report_consent_granted = False
                    session.report_consent_at = now
                else:
                    record_consent_change(
                        visitor=visitor,
                        consent_type='email_summary',
                        is_granted=True,
                        consent_source='logout_dialog',
                        ip_address=request.META.get('REMOTE_ADDR'),
                    )
                    session.report_consent_granted = True
                    session.report_consent_at = now
                    session.report_consent_version = 'v1.0_expo_2026'
            elif has_send_flag and not send_flag:
                session.report_consent_granted = False
                session.report_consent_at = now
                session.report_consent_version = 'v1.0_expo_2026'

            was_already_closed = not session.is_active
            if session.is_active or not session.ended_at:
                session.is_active = False
                session.is_kiosk_cleared = True
                session.ended_at = session.ended_at or now
                session.closure_reason = session.closure_reason or closure_reason
                session.save(update_fields=[
                    'is_active', 'is_kiosk_cleared', 'ended_at', 'closure_reason',
                    'report_consent_granted', 'report_consent_at', 'report_consent_version', 'updated_at',
                ])
            elif has_send_flag:
                session.save(update_fields=[
                    'report_consent_granted', 'report_consent_at', 'report_consent_version', 'updated_at',
                ])

        # Close/queue transcript email strictly outside lock, idempotently per session
        if has_send_flag and not send_flag and not was_already_closed:
            report_job, report_status = (None, 'not_requested')
        else:
            report_job, report_status = enqueue_transcript_report_job(session, closure_reason=session.closure_reason or closure_reason)

        msg = (
            'Your consultation report has been queued for delivery.'
            if report_status == 'queued'
            else 'Kiosk display cleared and session securely ended.'
        )
        return Response({
            'success': True,
            'message': msg,
            'report_status': report_status,
            'job_id': str(report_job.id) if report_job else None,
            'recipient_masked': mask_email(report_job.recipient_email) if report_job else '',
        })


def _get_client_ip(request) -> str:
    from apps.core.client_ip import client_ip
    return client_ip(request)


class AnonymousSessionView(APIView):
    """
    Starts an immediate anonymous consultation session without forcing a registration gate.
    Protected with rate limiting and per-IP active anonymous session abuse controls (Safeguard #1).
    """

    def post(self, request):
        from apps.expo.services import get_active_event, get_or_init_access_config
        event = get_active_event()
        access_cfg = get_or_init_access_config(event)
        if access_cfg.registration_mode in ('registered', 'scheduled'):
            return Response(
                {
                    'error': 'Registered Access (Email OTP) is active. Please verify your email and complete registration before starting your consultation.',
                    'code': 'REGISTRATION_REQUIRED',
                    'registration_mode': 'registered',
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        ip = _get_client_ip(request)
        window_seconds = int(getattr(settings, 'ANONYMOUS_SESSION_WINDOW_SECONDS', 60))
        max_per_window = int(getattr(settings, 'ANONYMOUS_SESSION_RATE_LIMIT', 15))
        max_active_per_ip_hour = int(getattr(settings, 'ANONYMOUS_ACTIVE_PER_IP_HOURLY_CAP', 30))

        one_hour_ago = dj_timezone.now() - timedelta(hours=1)
        active_anon_recent = VisitorSession.objects.filter(
            ip_address=ip,
            is_active=True,
            visitor__visitor_mode='anonymous',
            started_at__gte=one_hour_ago,
        ).count()
        if active_anon_recent >= max_active_per_ip_hour:
            return Response(
                {
                    'error': 'Active anonymous session limit reached for this kiosk/network. Please continue an active consultation or finish existing sessions first.',
                    'retry_after_seconds': 300,
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        # Shared atomic window limit (apps/core/rate_limit.py); checked after the
        # active-session cap so refused requests are not counted, as before.
        from apps.core import rate_limit
        try:
            decision = rate_limit.consume((rate_limit.key('anonymous_session:address', ip),),
                                          max_per_window, window_seconds)
        except rate_limit.RateLimitUnavailable:
            return rate_limit.unavailable_response()
        if not decision.allowed:
            return Response(
                {
                    'error': 'Too many consultation sessions started from this device in a short period. Please wait a moment before starting a new session.',
                    'retry_after_seconds': window_seconds,
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        now_utc = dj_timezone.now()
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

        current_day = ExpoEventDay.objects.filter(event=event, is_active=True, is_current=True).first()
        if not current_day:
            current_day = ExpoEventDay.objects.filter(event=event, is_active=True).order_by('day_number').first()
        if not current_day:
            current_day, _ = ExpoEventDay.objects.get_or_create(
                event=event,
                day_number=1,
                defaults={'theme': 'Smart Manufacturing & Enterprise AI', 'is_current': True},
            )

        session = VisitorSession.objects.create(
            visitor=visitor,
            expo_event=event,
            expo_day=current_day,
            access_mode='walk_in',
            ip_address=ip,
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
            known_so_far='Anonymous booth consultation started',
            still_to_clarify='Visitor intent or operational topic',
            product_fit_status='pending',
            product_fit_title='Pending discovery',
            product_fit_message='Understanding visitor intent before any recommendation.',
        )

        greeting = (
            "Hi there! Welcome to CAL SmartAssist at PSG Alumni Expo 2026. "
            "Feel free to ask anything—whether you're exploring our solutions, looking for ideas, or have a question about how our platforms work."
        )
        ConversationMessage.objects.create(
            conversation=conversation,
            role='assistant',
            content=greeting,
            metadata={'quick_replies': [], 'sequence_number': 1, 'is_initial_greeting': True},
        )

        ActivityAuditLog.objects.create(
            actor_type='visitor',
            actor_id=str(visitor.id),
            action='anonymous_session_started',
            resource_type='VisitorSession',
            resource_id=str(session.id),
            details={'day': current_day.day_number, 'mode': 'anonymous'},
            ip_address=ip,
        )

        return Response(
            {
                'success': True,
                'visitor': VisitorSerializer(visitor).data,
                'session': {
                    'id': str(session.id),
                    'visitor_id': str(visitor.id),
                    'session_token': str(session.session_token),
                    'expo_day_number': current_day.day_number,
                    'expo_event_name': event.name,
                    'access_mode': session.access_mode,
                    'started_at': session.started_at.isoformat(),
                    'is_active': session.is_active,
                },
                'conversation_id': str(conversation.id),
                'greeting': greeting,
            },
            status=status.HTTP_201_CREATED,
        )
