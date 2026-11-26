import secrets
import logging
from datetime import datetime, timedelta, timezone
from django.conf import settings
from django.core.cache import cache
from django.db import models
from django.core.mail import EmailMultiAlternatives
from django.contrib.auth.hashers import make_password, check_password
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from apps.visitors.models import Visitor, VisitorIdentity
from apps.visitors.serializers import VisitorSerializer
from apps.visitors.views import normalize_phone
from apps.expo.models import ExpoEvent, ExpoEventDay
from apps.sessions_app.models import VisitorSession
from apps.conversations.models import Conversation, ConversationMessage
from apps.notifications.models import EmailNotification
from apps.core.models import ActivityAuditLog
from apps.staff.models import ApiUsageLog, ApiLimitConfig

logger = logging.getLogger(__name__)

class RequestOtpView(APIView):
    def post(self, request):
        identifier = request.data.get('identifier', '').strip()
        intent = request.data.get('intent', 'return_visit')
        if not identifier:
            return Response({'error': 'Contact identifier is required.'}, status=status.HTTP_400_BAD_REQUEST)

        # Rate limit OTP requests per IP to prevent abuse
        client_ip = request.META.get('HTTP_X_FORWARDED_FOR', '').split(',')[0].strip() or request.META.get('REMOTE_ADDR') or '127.0.0.1'
        ip_rl_key = f"otp_req_ip:{client_ip}"
        ip_hits = cache.get(ip_rl_key, 0)
        max_ip_per_window = int(getattr(settings, 'OTP_IP_RATE_LIMIT', 30))
        if ip_hits >= max_ip_per_window:
            return Response(
                {'error': 'Too many OTP requests from this device. Please wait a few minutes before retrying.'},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )
        if cache.add(ip_rl_key, 1, timeout=600) is False:
            try:
                cache.incr(ip_rl_key)
            except Exception:
                cache.set(ip_rl_key, ip_hits + 1, timeout=600)

        # Enforce email-only authentication for returning visitors and registered_auth
        if intent in ('return_visit', 'registered_auth', 'scheduled_auth'):
            clean_id = identifier.lower().strip()
            if '@' not in clean_id or '.' not in clean_id.split('@')[-1]:
                return Response({
                    'error': 'Please enter a valid email address.'
                }, status=status.HTTP_400_BAD_REQUEST)
            identity_type = 'email'
            identity = VisitorIdentity.objects.filter(identity_type='email', identity_value=clean_id).first()
        else:
            # Registration: allow mobile or email
            clean_id = identifier.lower().strip() if '@' in identifier else normalize_phone(identifier)
            identity_type = 'email' if '@' in identifier else 'mobile'
            identity = VisitorIdentity.objects.filter(identity_value=clean_id).first()
            if not identity and '@' not in identifier and len(clean_id) >= 10:
                identity = VisitorIdentity.objects.filter(identity_value__endswith=clean_id[-10:]).first()

        now = datetime.now(timezone.utc)
        # Generate cryptographically secure 6-digit code
        otp_code = str(secrets.randbelow(900000) + 100000)
        expires_at = now + timedelta(seconds=getattr(settings, 'OTP_EXPIRY_SECONDS', 300))
        hashed_otp = make_password(otp_code)

        cooldown = 10 if intent == 'register' else int(getattr(settings, 'OTP_RESEND_COOLDOWN_SECONDS', 60))

        if identity:
            # Check resend cooldown
            if identity.last_otp_sent_at:
                elapsed = (now - identity.last_otp_sent_at).total_seconds()
                if elapsed < cooldown:
                    remaining = max(1, int(cooldown - elapsed))
                    return Response({
                        'error': f'Please wait {remaining} seconds before requesting a new OTP.',
                        'retry_after_seconds': remaining,
                    }, status=status.HTTP_429_TOO_MANY_REQUESTS)

            identity.otp_code = hashed_otp
            identity.otp_expires_at = expires_at
            identity.otp_attempts = 0
            identity.last_otp_sent_at = now
            identity.save(update_fields=['otp_code', 'otp_expires_at', 'otp_attempts', 'last_otp_sent_at'])
        else:
            if intent == 'return_visit':
                return Response({
                    'success': False,
                    'is_registered': False,
                    'error': f'No prior visit record found for {identifier}. Please register to begin your consultation.'
                }, status=status.HTTP_404_NOT_FOUND)

            # Create a placeholder visitor + identity for new registrations / registered_auth
            placeholder_visitor = Visitor.objects.create(
                full_name='Pending Registration',
                company_name='' if intent in ('registered_auth', 'scheduled_auth') else 'Pending',
                industry='' if intent == 'scheduled_auth' else 'Manufacturing',
                designation='' if intent == 'scheduled_auth' else 'Visitor',
                visitor_mode='registered',
            )
            identity = VisitorIdentity.objects.create(
                visitor=placeholder_visitor,
                identity_type=identity_type,
                identity_value=clean_id,
                otp_code=hashed_otp,
                otp_expires_at=expires_at,
                otp_attempts=0,
                last_otp_sent_at=now
            )

        # Dispatch email if destination is an email address
        smtp_sent = False
        smtp_error = None
        if '@' in clean_id:
            if getattr(settings, 'DEBUG', False):
                logger.info(f"[DEV DEBUG] Generated OTP for {clean_id}: {otp_code}")
                print(f"\n[DEV DEBUG OTP] Email: {clean_id} | Verification PIN: {otp_code}\n")
            try:
                recipient_name = (
                    identity.visitor.full_name 
                    if identity.visitor and identity.visitor.full_name != 'Pending Registration' 
                    else 'CALDIM Visitor'
                )
                subject = f"Your CALDIM IntelliSolve AI Access Code: {otp_code}"
                body_text = (
                    f"Dear {recipient_name},\n\n"
                    f"Your one-time access code for CALDIM IntelliSolve AI is: {otp_code}\n\n"
                    f"This code is valid for 5 minutes.\n\n"
                    f"PSG Alumni Expo 2026 | CALDIM Engineering Team\n"
                    f"support@caldimengg.in"
                )
                body_html = f"""
                <div style="font-family: Arial, sans-serif; max-width: 500px; margin: 0 auto; border: 1px solid #DDE2DE; border-radius: 12px; padding: 24px; background: #ffffff;">
                    <div style="border-bottom: 2px solid #126D65; padding-bottom: 12px; margin-bottom: 16px;">
                        <h2 style="color: #104E49; margin: 0; font-size: 20px;">CALDIM IntelliSolve AI</h2>
                        <span style="color: #68716D; font-size: 12px;">PSG Alumni Expo 2026 — Secure Visitor Access</span>
                    </div>
                    <p style="color: #191D1B; font-size: 14px;">Hello <strong>{recipient_name}</strong>,</p>
                    <p style="color: #68716D; font-size: 13px;">Use the following one-time verification code to resume your consultation, inspect previous diagnostics, and access your implementation roadmaps:</p>
                    <div style="text-align: center; margin: 24px 0;">
                        <span style="font-size: 32px; font-weight: bold; letter-spacing: 6px; color: #126D65; background: #E8F2F0; padding: 10px 24px; border-radius: 8px; border: 1px dashed #126D65; font-family: monospace;">{otp_code}</span>
                    </div>
                    <p style="color: #8E9893; font-size: 12px; margin-top: 16px;">This code is valid for 5 minutes. If you did not request this login, please disregard this message.</p>
                    <div style="border-top: 1px solid #EAEFED; padding-top: 12px; margin-top: 20px; font-size: 11px; color: #8E9893;">
                        CALDIM Engineering &bull; Industrial Technology and Operations Advisor
                    </div>
                </div>
                """
                msg = EmailMultiAlternatives(
                    subject=subject,
                    body=body_text,
                    from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'support@caldimengg.in'),
                    to=[clean_id]
                )
                msg.attach_alternative(body_html, "text/html")
                msg.send(fail_silently=False)
                smtp_sent = True

                # Persist in EmailNotification audit log
                EmailNotification.objects.create(
                    recipient_email=clean_id,
                    subject=subject,
                    email_type='otp_verification',
                    status='sent',
                    visitor=identity.visitor,
                    body_text=body_text,
                    body_html=body_html,
                    idempotency_key=f"otp-{identity.id}-{secrets.token_hex(6)}",
                    sent_at=now
                )
            except Exception as e:
                smtp_error = str(e)
                logger.warning(f"SMTP dispatch note: {e}")
                # Record in EmailNotification as well so notification history reflects the dispatch attempt
                try:
                    EmailNotification.objects.create(
                        recipient_email=clean_id,
                        subject=subject,
                        email_type='otp_verification',
                        status='failed',
                        visitor=identity.visitor,
                        body_text=body_text,
                        body_html=body_html,
                        idempotency_key=f"otp-{identity.id}-{secrets.token_hex(6)}",
                        sent_at=now
                    )
                except Exception:
                    pass

        # Audit API Usage
        try:
            ApiUsageLog.objects.create(
                provider='smtp' if '@' in clean_id else 'otp',
                model_or_service='Zoho Mail SMTP OTP Gateway' if '@' in clean_id else 'SMS OTP Gateway',
                endpoint='/api/v1/auth/otp/request/',
                status_code=200,
                latency_ms=115.0
            )
            ApiLimitConfig.objects.filter(provider__in=['otp', 'smtp', 'global']).update(used_requests=models.F('used_requests') + 1)
        except Exception:
            pass

        cooldown = 10 if intent == 'register' else int(getattr(settings, 'OTP_RESEND_COOLDOWN_SECONDS', 60))
        is_existing_profile = bool(
            identity.visitor
            and identity.visitor.full_name
            and identity.visitor.full_name != 'Pending Registration'
        )
        resp_payload = {
            'success': True,
            'is_registered': is_existing_profile if intent in ('registered_auth', 'scheduled_auth') else True,
            'message': f'Verification code dispatched to {identifier}.',
            'cooldown_seconds': cooldown
        }
        # In DEBUG / local dev mode, provide helpful diagnostics and dev_otp if SMTP is unconfigured or failed
        if getattr(settings, 'DEBUG', False):
            if not smtp_sent or not getattr(settings, 'EMAIL_HOST_PASSWORD', ''):
                resp_payload['dev_otp'] = otp_code
                resp_payload['smtp_status'] = 'unconfigured_or_failed'
                resp_payload['smtp_note'] = f'SMTP delivery note: {smtp_error or "EMAIL_HOST_PASSWORD is blank in .env"}'
            else:
                resp_payload['smtp_status'] = 'delivered'

        return Response(resp_payload)


class VerifyOtpView(APIView):
    def post(self, request):
        identifier = request.data.get('identifier', '').strip()
        otp = request.data.get('otp', '').strip()
        intent = request.data.get('intent', 'return_visit')

        if not identifier or not otp:
            return Response({'error': 'Identifier and OTP code are required.'}, status=status.HTTP_400_BAD_REQUEST)

        # Enforce email-only authentication for returning visitors and registered_auth
        if intent in ('return_visit', 'registered_auth', 'scheduled_auth'):
            clean_id = identifier.lower().strip()
            if '@' not in clean_id or '.' not in clean_id.split('@')[-1]:
                return Response({
                    'error': 'Please authenticate using a valid email address.'
                }, status=status.HTTP_400_BAD_REQUEST)
            identity = VisitorIdentity.objects.filter(identity_type='email', identity_value=clean_id).first()
        else:
            clean_id = identifier.lower().strip() if '@' in identifier else normalize_phone(identifier)
            identity = VisitorIdentity.objects.filter(identity_value=clean_id).first()
            if not identity and '@' not in identifier and len(clean_id) >= 10:
                identity = VisitorIdentity.objects.filter(identity_value__endswith=clean_id[-10:]).first()

        now = datetime.now(timezone.utc)

        if not identity:
            return Response({'error': 'No registration record found for this identifier.'}, status=status.HTTP_404_NOT_FOUND)

        # Check maximum verification attempts (security rule)
        max_attempts = getattr(settings, 'OTP_MAX_ATTEMPTS', 3)
        if identity.otp_attempts >= max_attempts:
            return Response({'error': 'Maximum verification attempts exceeded. Please request a new OTP.'}, status=status.HTTP_400_BAD_REQUEST)

        # Verify expiration
        if not identity.otp_code or not identity.otp_expires_at or identity.otp_expires_at < now:
            return Response({'error': 'Verification code has expired. Please request a new OTP.'}, status=status.HTTP_400_BAD_REQUEST)

        # Timing-safe cryptographic hash validation (no plaintext or backdoor)
        is_valid = check_password(otp, identity.otp_code)

        if not is_valid:
            identity.otp_attempts += 1
            identity.save(update_fields=['otp_attempts'])
            remaining = max(0, max_attempts - identity.otp_attempts)
            return Response({
                'error': f'Invalid verification code. {remaining} attempt(s) remaining.'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Mark verified & invalidate OTP code to prevent reuse (replay protection)
        identity.is_verified = True
        identity.validation_status = 'VERIFIED'
        identity.verified_at = now
        identity.otp_code = None
        identity.otp_expires_at = None
        identity.otp_attempts = 0
        identity.save(update_fields=['is_verified', 'validation_status', 'verified_at', 'otp_code', 'otp_expires_at', 'otp_attempts'])

        visitor = identity.visitor
        is_existing_visitor = bool(
            visitor.full_name
            and visitor.full_name != 'Pending Registration'
            and visitor.visitor_mode == 'registered'
        )
        visitor.email_verification_status = 'VERIFIED'
        visitor.email_verified_at = now
        visitor.last_seen_at = now
        visitor.save(update_fields=['email_verification_status', 'email_verified_at', 'last_seen_at', 'updated_at'])

        from apps.expo.services import get_active_event, get_or_init_access_config, serialize_registration_field
        event = get_active_event()
        current_day = ExpoEventDay.objects.filter(event=event, is_active=True, is_current=True).first()
        if not current_day:
            current_day = ExpoEventDay.objects.filter(event=event, is_active=True).order_by('day_number').first()
        if not current_day:
            current_day, _ = ExpoEventDay.objects.get_or_create(
                event=event,
                day_number=1,
                defaults={'theme': 'Smart Manufacturing & Industrial AI', 'is_current': True}
            )

        access_cfg = get_or_init_access_config(event)

        is_registered_auth = intent in ('registered_auth', 'scheduled_auth')
        # Create authenticated VisitorSession
        session = VisitorSession.objects.create(
            visitor=visitor,
            expo_event=event,
            expo_day=current_day,
            access_mode='registered' if is_registered_auth else access_cfg.registration_mode,
            ip_address=request.META.get('REMOTE_ADDR')
        )

        # Retrieve prior conversations
        conversations = Conversation.objects.filter(visitor=visitor).order_by('-updated_at')
        latest_conv = conversations.first()
        active_conversation_id = str(latest_conv.id) if latest_conv else None

        if is_registered_auth:
            enabled_fields = [
                serialize_registration_field(f)
                for f in event.registration_fields.filter(is_active=True, is_enabled=True).order_by('display_order', 'created_at')
            ]
            ActivityAuditLog.objects.create(
                actor_type='visitor',
                actor_id=str(visitor.id),
                action='registered_email_otp_verified',
                resource_type='VisitorSession',
                resource_id=str(session.id),
                details={'email': clean_id, 'is_existing_visitor': is_existing_visitor, 'day': current_day.day_number}
            )
            return Response({
                'success': True,
                'message': (
                    f"Welcome back, {visitor.full_name}. Your profile has been verified."
                    if is_existing_visitor
                    else "Email verified. Please complete your visitor details to continue."
                ),
                'is_existing_visitor': is_existing_visitor,
                'requires_registration': not is_existing_visitor,
                'visitor': VisitorSerializer(visitor).data,
                'session': {
                    'id': str(session.id),
                    'visitor_id': str(visitor.id),
                    'session_token': str(session.session_token),
                    'expo_day_number': current_day.day_number,
                    'expo_event_name': event.name,
                    'access_mode': 'registered',
                    'started_at': session.started_at.isoformat(),
                    'is_active': session.is_active,
                },
                'registration_fields': enabled_fields,
                'active_conversation_id': active_conversation_id if is_existing_visitor else None,
                'conversations_count': conversations.count(),
            }, status=status.HTTP_200_OK)

        topic_summary = ""
        if latest_conv:
            state = getattr(latest_conv, 'consultation_state', None)
            if state and state.current_focus:
                topic_summary = state.current_focus
            elif latest_conv.topic_summary:
                topic_summary = latest_conv.topic_summary

        if topic_summary:
            greeting = f"Welcome back to CALDIM, {visitor.full_name}! During your previous visit, we discussed challenges regarding **{topic_summary}** at **{visitor.company_name}**.\n\nWould you like to resume that discussion, inspect the recommended architecture, or explore another operational topic today?"
        else:
            greeting = f"Welcome back to CALDIM, {visitor.full_name}! Great to see you again at Day {current_day.day_number} of the PSG Alumni Expo. Would you like to review your previous consultation or explore new solution capabilities for {visitor.company_name}?"

        # Audit login event
        ActivityAuditLog.objects.create(
            actor_type='visitor',
            actor_id=str(visitor.id),
            action='returning_visitor_login',
            resource_type='VisitorSession',
            resource_id=str(session.id),
            details={'identifier': clean_id, 'day': current_day.day_number, 'sessions_count': visitor.sessions.count()}
        )

        return Response({
            'success': True,
            'message': 'Identity successfully verified. Previous consultation session restored.',
            'visitor': VisitorSerializer(visitor).data,
            'session': {
                'id': str(session.id),
                'session_token': str(session.session_token),
                'expo_day_number': current_day.day_number,
                'expo_event_name': event.name,
                'started_at': session.started_at.isoformat(),
            },
            'active_conversation_id': active_conversation_id,
            'greeting': greeting,
            'conversations_count': conversations.count()
        }, status=status.HTTP_200_OK)
