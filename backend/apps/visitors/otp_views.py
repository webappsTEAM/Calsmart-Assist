import secrets
import time
import logging
import urllib.request
import json as json_lib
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
from apps.staff.models import ApiUsageLog, ApiLimitConfig, KioskConfig

logger = logging.getLogger(__name__)


def _get_dynamic_branding():
    event = ExpoEvent.objects.filter(is_active=True).order_by('created_at').first()
    kiosk = KioskConfig.objects.filter(is_active=True).first()
    event_name = event.name if event else 'CALDIM Event'
    brand_name = kiosk.brand_name if (kiosk and kiosk.brand_name) else 'CAL SmartAssist'
    support_email = kiosk.support_email if (kiosk and kiosk.support_email) else getattr(settings, 'EMAIL_HOST_USER', 'support@caldimengg.in')
    return event_name, brand_name, support_email


class RequestOtpView(APIView):
    def post(self, request):
        t0 = time.perf_counter()
        identifier = request.data.get('identifier', '').strip()
        intent = request.data.get('intent', 'return_visit')
        if not identifier:
            return Response({'error': 'Contact identifier is required.'}, status=status.HTTP_400_BAD_REQUEST)

        # Rate limit OTP requests per IP to prevent abuse
        from apps.core.client_ip import client_ip as resolve_client_ip
        client_ip = resolve_client_ip(request)
        from apps.core import rate_limit
        max_ip_per_window = int(getattr(settings, 'OTP_IP_RATE_LIMIT', 30))
        try:
            decision = rate_limit.consume((rate_limit.key('otp_request:address', client_ip),), max_ip_per_window, 600)
        except rate_limit.RateLimitUnavailable:
            return rate_limit.unavailable_response()
        if not decision.allowed:
            return Response(
                {'error': 'Too many OTP requests from this device. Please wait a few minutes before retrying.'},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
                headers={'Retry-After': str(decision.retry_after_seconds)},
            )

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
            clean_id = identifier.lower().strip() if '@' in identifier else normalize_phone(identifier)
            identity_type = 'email' if '@' in identifier else 'mobile'
            if identity_type == 'mobile':
                sms_provider = (getattr(settings, 'OTP_SMS_PROVIDER', 'disabled') or 'disabled').lower()
                console_unavailable = (
                    sms_provider == 'console'
                    and (not getattr(settings, 'DEBUG', False) or getattr(settings, 'IS_PRODUCTION', False))
                )
                if sms_provider == 'disabled' or console_unavailable:
                    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
                    try:
                        ApiUsageLog.objects.create(
                            provider='otp',
                            model_or_service='SMS OTP Service (Unconfigured)',
                            endpoint='/api/v1/auth/otp/request/',
                            status_code=400,
                            latency_ms=elapsed_ms,
                            is_error=True,
                            error_message='SMS delivery provider disabled; email OTP required.',
                        )
                    except Exception:
                        pass
                    return Response({
                        'success': False,
                        'code': 'SMS_PROVIDER_UNCONFIGURED',
                        'error': 'Mobile SMS OTP delivery is not configured. Please use your email address to verify.',
                    }, status=status.HTTP_400_BAD_REQUEST)

            identity = VisitorIdentity.objects.filter(identity_value=clean_id).first()
            if not identity and '@' not in identifier and len(clean_id) >= 10:
                identity = VisitorIdentity.objects.filter(identity_value__endswith=clean_id[-10:]).first()

        now = datetime.now(timezone.utc)
        expiry_seconds = int(getattr(settings, 'OTP_EXPIRY_SECONDS', 300))
        expiry_minutes = max(1, round(expiry_seconds / 60))
        cooldown = int(getattr(settings, 'OTP_RESEND_COOLDOWN_SECONDS', 60))

        # Generate cryptographically secure 6-digit code
        otp_code = str(secrets.randbelow(900000) + 100000)
        expires_at = now + timedelta(seconds=expiry_seconds)
        hashed_otp = make_password(otp_code)

        if identity:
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

        event_name, brand_name, support_email = _get_dynamic_branding()
        validity_label = f"{expiry_minutes} minute{'s' if expiry_minutes != 1 else ''}"

        delivery_channel = 'email' if '@' in clean_id else 'sms'
        delivery_ok = False
        delivery_error = None
        provider_status = 'unknown'

        if delivery_channel == 'email':
            if getattr(settings, 'DEBUG', False) and not getattr(settings, 'IS_PRODUCTION', False):
                logger.info(f"[DEV ONLY] OTP generated for {clean_id} (valid {validity_label})")
            try:
                recipient_name = (
                    identity.visitor.full_name
                    if identity.visitor and identity.visitor.full_name != 'Pending Registration'
                    else 'CALDIM Visitor'
                )
                subject = f"Your {brand_name} Access Code: {otp_code}"
                body_text = (
                    f"Dear {recipient_name},\n\n"
                    f"Your one-time access code for {brand_name} is: {otp_code}\n\n"
                    f"This code is valid for {validity_label}.\n\n"
                    f"{event_name} | {brand_name}\n"
                    f"{support_email}"
                )
                body_html = f"""
                <div style="font-family: Arial, sans-serif; max-width: 500px; margin: 0 auto; border: 1px solid #DDE2DE; border-radius: 12px; padding: 24px; background: #ffffff;">
                    <div style="border-bottom: 2px solid #126D65; padding-bottom: 12px; margin-bottom: 16px;">
                        <h2 style="color: #104E49; margin: 0; font-size: 20px;">{brand_name}</h2>
                        <span style="color: #68716D; font-size: 12px;">{event_name} — Secure Visitor Access</span>
                    </div>
                    <p style="color: #191D1B; font-size: 14px;">Hello <strong>{recipient_name}</strong>,</p>
                    <p style="color: #68716D; font-size: 13px;">Use the following one-time verification code to verify your identity and access your consultation:</p>
                    <div style="text-align: center; margin: 24px 0;">
                        <span style="font-size: 32px; font-weight: bold; letter-spacing: 6px; color: #126D65; background: #E8F2F0; padding: 10px 24px; border-radius: 8px; border: 1px dashed #126D65; font-family: monospace;">{otp_code}</span>
                    </div>
                    <p style="color: #8E9893; font-size: 12px; margin-top: 16px;">This code is valid for {validity_label}. If you did not request this login, please disregard this message.</p>
                    <div style="border-top: 1px solid #EAEFED; padding-top: 12px; margin-top: 20px; font-size: 11px; color: #8E9893;">
                        {brand_name} &bull; {support_email}
                    </div>
                </div>
                """
                msg = EmailMultiAlternatives(
                    subject=subject,
                    body=body_text,
                    from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', support_email),
                    to=[clean_id]
                )
                msg.attach_alternative(body_html, "text/html")
                msg.send(fail_silently=False)
                delivery_ok = True
                provider_status = 'delivered'

                # G03: Redact OTP before persisting EmailNotification audit record
                EmailNotification.objects.create(
                    recipient_email=clean_id,
                    subject=f"Your {brand_name} Access Code [OTP REDACTED]",
                    email_type='otp_verification',
                    status='sent',
                    email_delivery_status='accepted_by_provider',
                    visitor=identity.visitor,
                    body_text=f"Verification code dispatched to {clean_id}. Valid for {validity_label}. [OTP REDACTED FOR AUDIT SECURITY]",
                    body_html="",
                    idempotency_key=f"otp-{identity.id}-{secrets.token_hex(6)}",
                    sent_at=now
                )
            except Exception as e:
                delivery_error = str(e)
                provider_status = 'failed'
                logger.warning(f"OTP SMTP dispatch error: {delivery_error}")
                try:
                    EmailNotification.objects.create(
                        recipient_email=clean_id,
                        subject=f"Your {brand_name} Access Code [OTP REDACTED]",
                        email_type='otp_verification',
                        status='failed',
                        email_delivery_status='failed',
                        failure_reason=delivery_error[:400],
                        visitor=identity.visitor,
                        body_text=f"OTP email dispatch failed for {clean_id}. [OTP REDACTED]",
                        body_html="",
                        idempotency_key=f"otp-{identity.id}-{secrets.token_hex(6)}",
                        sent_at=now
                    )
                except Exception:
                    pass
        else:
            # SMS adapter branch (console in explicit dev, or webhook provider if configured)
            sms_provider = (getattr(settings, 'OTP_SMS_PROVIDER', 'disabled') or 'disabled').lower()
            if sms_provider == 'console' and getattr(settings, 'DEBUG', False) and not getattr(settings, 'IS_PRODUCTION', False):
                print(f"\n[DEV SMS OTP] Phone: {clean_id} | Verification PIN valid {validity_label}: {otp_code}\n")
                delivery_ok = True
                provider_status = 'dev_console'
            elif sms_provider == 'webhook':
                webhook_url = getattr(settings, 'OTP_SMS_WEBHOOK_URL', '')
                if not webhook_url:
                    delivery_error = 'OTP_SMS_WEBHOOK_URL is not configured.'
                    provider_status = 'failed'
                else:
                    try:
                        req_obj = urllib.request.Request(
                            webhook_url,
                            data=json_lib.dumps({'to': clean_id, 'message': f"Your {brand_name} code is {otp_code} (valid {validity_label})."}).encode('utf-8'),
                            headers={'Content-Type': 'application/json'},
                            method='POST',
                        )
                        with urllib.request.urlopen(req_obj, timeout=5) as resp:
                            if 200 <= resp.status < 300:
                                delivery_ok = True
                                provider_status = 'delivered'
                            else:
                                delivery_error = f"SMS gateway returned HTTP {resp.status}"
                                provider_status = 'failed'
                    except Exception as sms_err:
                        delivery_error = str(sms_err)
                        provider_status = 'failed'
            else:
                delivery_error = 'SMS provider is disabled in current environment.'
                provider_status = 'unconfigured'

        elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)

        # H02: Record real measured latency and provider status outcome
        try:
            ApiUsageLog.objects.create(
                provider='smtp' if delivery_channel == 'email' else 'otp',
                model_or_service=f"{getattr(settings, 'EMAIL_HOST', 'smtp')} Email OTP" if delivery_channel == 'email' else f"SMS OTP ({getattr(settings, 'OTP_SMS_PROVIDER', 'disabled')})",
                endpoint='/api/v1/auth/otp/request/',
                status_code=200 if delivery_ok else 502,
                latency_ms=elapsed_ms,
                is_error=not delivery_ok,
                error_message=(delivery_error or '')[:400],
            )
            ApiLimitConfig.objects.filter(provider__in=['otp', 'smtp', 'global']).update(used_requests=models.F('used_requests') + 1)
        except Exception:
            pass

        if not delivery_ok:
            # G04: Do not claim dispatch succeeded when SMTP/SMS failed
            return Response({
                'success': False,
                'delivery_status': 'failed',
                'delivery_channel': delivery_channel,
                'can_retry': True,
                'cooldown_seconds': cooldown,
                'error': f'Unable to dispatch verification code via {delivery_channel}. Please retry.',
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        is_existing_profile = bool(
            identity.visitor
            and identity.visitor.full_name
            and identity.visitor.full_name != 'Pending Registration'
        )
        resp_payload = {
            'success': True,
            'delivery_status': provider_status,
            'delivery_channel': delivery_channel,
            'is_registered': is_existing_profile if intent in ('registered_auth', 'scheduled_auth') else True,
            'message': f'Verification code dispatched to {identifier}.',
            'cooldown_seconds': cooldown,
            'expiry_seconds': expiry_seconds,
        }
        # Only expose dev_otp in explicit non-production DEBUG mode when using non-SMTP console backend
        if getattr(settings, 'DEBUG', False) and not getattr(settings, 'IS_PRODUCTION', False):
            backend_path = getattr(settings, 'EMAIL_BACKEND', '')
            if not getattr(settings, 'EMAIL_HOST_PASSWORD', '') or 'console' in backend_path or 'locmem' in backend_path or delivery_channel == 'sms':
                resp_payload['dev_otp'] = otp_code

        return Response(resp_payload)


class VerifyOtpView(APIView):
    def post(self, request):
        identifier = request.data.get('identifier', '').strip()
        otp = request.data.get('otp', '').strip()
        intent = request.data.get('intent', 'return_visit')

        if not identifier or not otp:
            return Response({'error': 'Identifier and OTP code are required.'}, status=status.HTTP_400_BAD_REQUEST)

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

        max_attempts = getattr(settings, 'OTP_MAX_ATTEMPTS', 3)
        if identity.otp_attempts >= max_attempts:
            return Response({'error': 'Maximum verification attempts exceeded. Please request a new OTP.'}, status=status.HTTP_400_BAD_REQUEST)

        if not identity.otp_code or not identity.otp_expires_at or identity.otp_expires_at < now:
            return Response({'error': 'Verification code has expired. Please request a new OTP.'}, status=status.HTTP_400_BAD_REQUEST)

        # Claim one attempt atomically: concurrent guesses (from any worker)
        # cannot exceed OTP_MAX_ATTEMPTS because the row is only incremented
        # while it is still below the limit.
        from django.db.models import F
        claimed = VisitorIdentity.objects.filter(pk=identity.pk, otp_attempts__lt=max_attempts).update(
            otp_attempts=F('otp_attempts') + 1)
        if not claimed:
            return Response({'error': 'Maximum verification attempts exceeded. Please request a new OTP.'}, status=status.HTTP_400_BAD_REQUEST)
        identity.refresh_from_db(fields=['otp_attempts'])

        is_valid = check_password(otp, identity.otp_code)

        if not is_valid:
            remaining = max(0, max_attempts - identity.otp_attempts)
            return Response({
                'error': f'Invalid verification code. {remaining} attempt(s) remaining.'
            }, status=status.HTTP_400_BAD_REQUEST)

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
        session = VisitorSession.objects.create(
            visitor=visitor,
            expo_event=event,
            expo_day=current_day,
            access_mode='registered' if is_registered_auth else access_cfg.registration_mode,
            ip_address=request.META.get('REMOTE_ADDR')
        )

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

        _, brand_name, _ = _get_dynamic_branding()
        topic_summary = ""
        if latest_conv:
            state = getattr(latest_conv, 'consultation_state', None)
            if state and state.current_focus:
                topic_summary = state.current_focus
            elif latest_conv.topic_summary:
                topic_summary = latest_conv.topic_summary

        if topic_summary:
            greeting = f"Welcome back to {brand_name}, {visitor.full_name}! During your previous visit, we discussed challenges regarding **{topic_summary}** at **{visitor.company_name}**.\n\nWould you like to resume that discussion, inspect the recommended architecture, or explore another operational topic today?"
        else:
            greeting = f"Welcome back to {brand_name}, {visitor.full_name}! Great to see you again at Day {current_day.day_number} of {event.name}. Would you like to review your previous consultation or explore new solution capabilities for {visitor.company_name}?"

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
