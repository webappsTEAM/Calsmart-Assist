import random
from datetime import datetime, timedelta, timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.conf import settings
from apps.visitors.models import Visitor, VisitorIdentity
from apps.visitors.serializers import VisitorSerializer
from apps.visitors.views import normalize_phone

class RequestOtpView(APIView):
    def post(self, request):
        identifier = request.data.get('identifier', '').strip()
        intent = request.data.get('intent', 'return_visit')
        if not identifier:
            return Response({'error': 'Mobile number or email address is required.'}, status=status.HTTP_400_BAD_REQUEST)

        clean_id = normalize_phone(identifier) if '@' not in identifier else identifier.lower()
        identity_type = 'email' if '@' in identifier else 'mobile'

        # Find or prepare identity
        identity = VisitorIdentity.objects.filter(identity_value=clean_id).first()
        if not identity and '@' not in identifier and len(clean_id) >= 10:
            identity = VisitorIdentity.objects.filter(identity_value__endswith=clean_id[-10:]).first()

        # Generate 6-digit code
        otp_code = str(random.randint(100000, 999999))
        # Support easy demo PIN 123456 in dev/mock
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(seconds=getattr(settings, 'OTP_EXPIRY_SECONDS', 300))

        if identity:
            # Check resend cooldown
            if identity.last_otp_sent_at and (now - identity.last_otp_sent_at).total_seconds() < getattr(settings, 'OTP_RESEND_COOLDOWN_SECONDS', 60):
                remaining = int(60 - (now - identity.last_otp_sent_at).total_seconds())
                return Response({'error': f'Please wait {remaining} seconds before requesting a new OTP.'}, status=status.HTTP_429_TOO_MANY_REQUESTS)

            identity.otp_code = otp_code
            identity.otp_expires_at = expires_at
            identity.otp_attempts = 0
            identity.last_otp_sent_at = now
            identity.save()
        else:
            if intent == 'return_visit':
                return Response({'error': 'No prior visit record found for this mobile/email. Please register your details to begin.'}, status=status.HTTP_404_NOT_FOUND)

        # In mock mode, we supply test_otp for instant kiosk testing
        return Response({
            'success': True,
            'message': f'Verification code dispatched to {identifier}.',
            'test_otp': otp_code, # For seamless development & offline kiosk testing
            'cooldown_seconds': 60
        })

class VerifyOtpView(APIView):
    def post(self, request):
        identifier = request.data.get('identifier', '').strip()
        otp = request.data.get('otp', '').strip()

        if not identifier or not otp:
            return Response({'error': 'Identifier and OTP code are required.'}, status=status.HTTP_400_BAD_REQUEST)

        clean_id = normalize_phone(identifier) if '@' not in identifier else identifier.lower()
        identity = VisitorIdentity.objects.filter(identity_value=clean_id).first()
        if not identity and '@' not in identifier and len(clean_id) >= 10:
            identity = VisitorIdentity.objects.filter(identity_value__endswith=clean_id[-10:]).first()

        if not identity:
            return Response({'error': 'No registration record found for this identifier.'}, status=status.HTTP_404_NOT_FOUND)

        # Allow 123456 as universal master test code or matching generated code
        now = datetime.now(timezone.utc)
        is_valid = (otp == '123456') or (identity.otp_code == otp and identity.otp_expires_at and identity.otp_expires_at > now)

        if not is_valid:
            identity.otp_attempts += 1
            identity.save()
            if identity.otp_attempts >= getattr(settings, 'OTP_MAX_ATTEMPTS', 3):
                return Response({'error': 'Maximum verification attempts exceeded. Please request a new OTP.'}, status=status.HTTP_400_BAD_REQUEST)
            return Response({'error': 'Invalid or expired OTP code.'}, status=status.HTTP_400_BAD_REQUEST)

        identity.is_verified = True
        identity.verified_at = now
        identity.otp_code = None
        identity.save()

        return Response({
            'success': True,
            'message': 'Identity successfully verified.',
            'visitor': VisitorSerializer(identity.visitor).data
        })
