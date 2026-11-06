from datetime import datetime, timezone
from django.conf import settings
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
        
        # Get active expo event and day
        event, _ = ExpoEvent.objects.get_or_create(
            slug='psg-alumni-expo-2026',
            defaults={'name': 'PSG Alumni Expo 2026', 'is_active': True}
        )
        current_day = ExpoEventDay.objects.filter(event=event, is_current=True).first()
        if not current_day:
            current_day, _ = ExpoEventDay.objects.get_or_create(
                event=event,
                day_number=2, # Returning visitor example day
                defaults={'theme': 'Digital Twins & Supply Chain Execution', 'is_current': True}
            )

        # Create a new session for today's visit (5-day continuity!)
        new_session = VisitorSession.objects.create(
            visitor=visitor,
            expo_event=event,
            expo_day=current_day,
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
        session = VisitorSession.objects.filter(id=session_id).first()
        if not session:
            # Check by session_token as well
            session = VisitorSession.objects.filter(session_token=session_id).first()

        if session:
            session.is_active = False
            session.is_kiosk_cleared = True
            session.ended_at = datetime.now(timezone.utc)
            session.save()

        return Response({'success': True, 'message': 'Kiosk display cleared and session securely ended.'})
