import re
from datetime import datetime, timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from apps.visitors.models import Visitor, VisitorIdentity, VisitorConsent
from apps.visitors.serializers import VisitorSerializer, VisitorRegistrationSerializer
from apps.expo.models import ExpoEvent, ExpoEventDay
from apps.sessions_app.models import VisitorSession
from apps.conversations.models import Conversation, ConversationMessage
from apps.consultations.models import ConsultationState
from apps.core.models import ActivityAuditLog

def normalize_phone(phone_str):
    return re.sub(r'[^\d+]', '', phone_str)

class RegisterVisitorView(APIView):
    def post(self, request):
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
                designation=data['designation']
            )
            # Create email identity
            VisitorIdentity.objects.create(
                visitor=visitor,
                identity_type='email',
                identity_value=email_clean,
                is_verified=True,
                verified_at=now_utc
            )
            # Create mobile identity if provided
            if mobile_clean:
                VisitorIdentity.objects.create(
                    visitor=visitor,
                    identity_type='mobile',
                    identity_value=mobile_clean,
                    is_verified=True,
                    verified_at=now_utc
                )

        # Store explicit consents
        VisitorConsent.objects.update_or_create(
            visitor=visitor,
            consent_type='data_storage',
            defaults={'is_granted': data.get('consent_storage', True)}
        )
        VisitorConsent.objects.update_or_create(
            visitor=visitor,
            consent_type='email_summary',
            defaults={'is_granted': data.get('consent_email', True)}
        )
        if 'consent_marketing' in data:
            VisitorConsent.objects.update_or_create(
                visitor=visitor,
                consent_type='marketing',
                defaults={'is_granted': data.get('consent_marketing', False)}
            )

        # Get or create active Expo Event & Current Day
        event, _ = ExpoEvent.objects.get_or_create(
            slug='psg-alumni-expo-2026',
            defaults={'name': 'PSG Alumni Expo 2026', 'is_active': True}
        )
        current_day = ExpoEventDay.objects.filter(event=event, is_current=True).first()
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

        return Response(VisitorSerializer(session.visitor).data)

