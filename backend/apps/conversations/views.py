import time
import math
from datetime import timedelta
from django.conf import settings
from django.utils import timezone
from django.db.models import Q
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework import serializers
from django.shortcuts import get_object_or_404
from apps.conversations.models import Conversation, ConversationMessage, QueuedMessage
from apps.sessions_app.models import VisitorSession
from apps.consultations.models import ConsultationState, ExtractedBusinessField
from apps.consultations.services import BusinessDiscoveryExtractor
from apps.recommendations.models import ProductRecommendation, SolutionComparison
from apps.diagrams.models import GeneratedDiagram
from apps.ai.service import ai_orchestrator
from apps.conversations.queue_service import queue_service, IdempotencyConflict, InvalidAttachment

from apps.core.permissions import is_staff_request, resolve_visitor_session


class MessageRequestSerializer(serializers.Serializer):
    message = serializers.CharField(max_length=20000, trim_whitespace=True, allow_blank=False)
    attachments = serializers.ListField(child=serializers.DictField(), required=False, default=list, max_length=20)
    idempotency_key = serializers.CharField(max_length=128, required=False, allow_null=True, allow_blank=True)
    originating_message_id = serializers.UUIDField(required=False, allow_null=True)
    selected_suggestion = serializers.CharField(max_length=2000, required=False, allow_blank=True, allow_null=True)
    wait_seconds = serializers.FloatField(required=False, default=8.0, min_value=0, max_value=8)

    def validate_wait_seconds(self, value):
        if not math.isfinite(value):
            raise serializers.ValidationError('Must be finite.')
        return value


def check_conversation_ownership(request, conv: Conversation) -> bool:
    """Verifies that the request belongs to the conversation owner or authorized staff."""
    if is_staff_request(request):
        return True

    session = resolve_visitor_session(request)
    return bool(session and session.visitor_id == conv.visitor_id)


def _product_payload(conv):
    if not conv.product_id:
        return None
    from apps.products.product_chat import scope_of
    return scope_of(conv.product).as_dict()


class VisitorConversationListView(APIView):
    """Lists conversations for the authenticated visitor/session with search, time filters, and pagination."""

    def get(self, request):
        session = resolve_visitor_session(request)

        is_staff = is_staff_request(request)

        # Enforce strict visitor data isolation: visitors can only see their own conversations
        if session:
            qs = Conversation.objects.filter(visitor=session.visitor)
        elif is_staff:
            qs = Conversation.objects.all()
        else:
            return Response({'error': 'Authentication required. A valid visitor session token is required.'}, status=status.HTTP_401_UNAUTHORIZED)

        # Exclude archived if requested
        include_archived = request.query_params.get('include_archived', 'false') == 'true'
        if not include_archived:
            qs = qs.exclude(status='archived')

        # Search filter
        search = request.query_params.get('search', '').strip()
        if search:
            qs = qs.filter(
                Q(title__icontains=search) | 
                Q(topic_summary__icontains=search) |
                Q(messages__content__icontains=search)
            ).distinct()

        # Timeframe filter: all, today, this_week, earlier
        timeframe = request.query_params.get('timeframe', 'all').lower()
        now = timezone.now()
        start_of_today = now.replace(hour=0, minute=0, second=0, microsecond=0)

        if timeframe == 'today':
            qs = qs.filter(updated_at__gte=start_of_today)
        elif timeframe in ['this_week', 'week']:
            start_of_week = start_of_today - timedelta(days=start_of_today.weekday())
            qs = qs.filter(updated_at__gte=start_of_week)
        elif timeframe == 'earlier':
            start_of_week = start_of_today - timedelta(days=start_of_today.weekday())
            qs = qs.filter(updated_at__lt=start_of_week)

        # Order by most recent activity
        qs = qs.order_by('-updated_at')

        # Pagination
        try:
            page = max(1, int(request.query_params.get('page', 1)))
            page_size = min(50, max(1, int(request.query_params.get('page_size', 15))))
        except ValueError:
            page = 1
            page_size = 15

        total_count = qs.count()
        start_idx = (page - 1) * page_size
        end_idx = start_idx + page_size
        paged_items = qs[start_idx:end_idx]

        results = []
        for conv in paged_items:
            last_msg = conv.messages.order_by('-created_at').first()
            state = getattr(conv, 'consultation_state', None)
            
            # Determine domain topic or summary
            topic = conv.topic_summary
            if not topic and state and state.current_focus:
                topic = state.current_focus
            if not topic:
                topic = "Industrial Operations Consultation"

            results.append({
                'id': str(conv.id),
                'title': conv.title,
                'status': conv.status,
                'topic_summary': topic,
                'created_at': conv.created_at.isoformat(),
                'updated_at': conv.updated_at.isoformat(),
                'last_message_preview': (last_msg.content[:90] + '...') if last_msg else 'No messages yet',
                'last_message_time': last_msg.created_at.isoformat() if last_msg else conv.updated_at.isoformat(),
                'message_count': conv.messages.count(),
                'industry': state.discovered_industry if state else conv.visitor.industry,
                'has_attachments': conv.uploaded_documents.exists(),
                'product': _product_payload(conv),
            })

        return Response({
            'count': total_count,
            'page': page,
            'page_size': page_size,
            'has_more': end_idx < total_count,
            'results': results
        })


def serialize_message_attachments(message: ConversationMessage) -> list:
    """Serializes attachments linked to a ConversationMessage with complete preview metadata."""
    attachments_list = []
    for doc in message.attachments.all():
        attachments_list.append({
            'id': str(doc.id),
            'original_filename': doc.original_filename,
            'file_type': doc.normalized_mime_type,
            'file_extension': doc.file_extension,
            'file_size': doc.file_size,
            'file_size_formatted': doc.file_size_formatted,
            'download_url': f"/api/v1/uploads/documents/{doc.id}/download/",
            'is_image': doc.is_image,
            'text_summary': doc.text_summary,
            'extracted_text': doc.extracted_text,
            'validation_status': doc.validation_status,
            'processing_status': doc.processing_status,
            'created_at': doc.created_at.isoformat(),
        })
    if not attachments_list and message.metadata.get('user_attachments'):
        attachments_list = message.metadata.get('user_attachments')
    return attachments_list


def serialize_conversation_message(m: ConversationMessage, extra: dict = None) -> dict:
    """Canonical JSON serializer for ConversationMessage across GET, POST, and Regenerate views."""
    meta = m.metadata or {}
    attachments_list = serialize_message_attachments(m)
    payload = {
        'id': str(m.id),
        'role': m.role,
        'content': m.content,
        'created_at': m.created_at.isoformat(),
        'quick_replies': meta.get('quick_replies', []),
        'diagram': meta.get('diagram'),
        'chart': meta.get('chart'),
        'recommendations': meta.get('recommendations'),
        'cost_comparison': meta.get('cost_comparison'),
        'context_state': meta.get('context_state'),
        'visual_inspection': meta.get('visual_inspection'),
        'visual_representation': meta.get('visual_representation'),
        'visualization_status': meta.get('visualization_status'),
        'comparison_summary': meta.get('comparison_summary'),
        'customer_financial_statements': meta.get('customer_financial_statements'),
        'intent': meta.get('intent'),
        'knowledge_sources': meta.get('knowledge_sources', []),
        'user_message_id': meta.get('user_message_id'),
        'sequence_number': meta.get('sequence_number'),
        'feedback': meta.get('feedback'),
        'is_error': bool(meta.get('is_error', False)),
        'is_fallback': bool(meta.get('is_fallback', False)),
        'is_initial_greeting': bool(meta.get('is_initial_greeting', False)),
        'is_product_introduction': bool(meta.get('is_product_introduction', False)),
        'product_scope': meta.get('product_scope'),
        'product_switch': meta.get('product_switch'),
        'product_introduction': meta.get('product_introduction'),
        'speech_text': meta.get('speech_text'),
        'supporting_sources': meta.get('supporting_sources'),
        'solution_recommendations': meta.get('solution_recommendations'),
        'solution_plan': meta.get('solution_plan'),
        'follow_up_question': meta.get('follow_up_question'),
        'regenerated_at': meta.get('regenerated_at'),
        'regenerate_count': meta.get('regenerate_count', 0),
        'attachments': attachments_list,
        'user_attachments': attachments_list,
    }
    if extra:
        payload.update(extra)
    return payload


class ConversationDetailView(APIView):
    """Allows renaming, archiving, deleting conversations and persisting message feedback with ownership enforcement."""

    def get(self, request, conversation_id):
        conv = get_object_or_404(Conversation, id=conversation_id)
        if not check_conversation_ownership(request, conv):
            return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)
        return Response({'id': str(conv.id), 'title': conv.title, 'status': conv.status,
                         'product': _product_payload(conv)})

    def patch(self, request, conversation_id):
        conv = get_object_or_404(Conversation, id=conversation_id)
        if not check_conversation_ownership(request, conv):
            return Response({'error': 'Unauthorized: You do not have permission to modify this conversation.'}, status=status.HTTP_403_FORBIDDEN)

        if 'title' in request.data and isinstance(request.data['title'], str):
            conv.title = request.data['title'].strip()
        if 'status' in request.data:
            conv.status = request.data['status']
        conv.save(update_fields=['title', 'status', 'updated_at'])

        # Persist helpful / not_helpful feedback on an assistant message inside this conversation
        feedback_payload = request.data.get('message_feedback')
        updated_feedback = None
        if isinstance(feedback_payload, dict) and feedback_payload.get('message_id'):
            msg = ConversationMessage.objects.filter(id=feedback_payload['message_id'], conversation=conv).first()
            if not msg:
                return Response({'error': 'Message not found in this conversation.'}, status=status.HTTP_404_NOT_FOUND)
            fb_val = feedback_payload.get('feedback')
            if fb_val not in ('helpful', 'not_helpful', None, ''):
                return Response({'error': 'Invalid feedback value.'}, status=status.HTTP_400_BAD_REQUEST)
            meta = dict(msg.metadata or {})
            if fb_val:
                meta['feedback'] = fb_val
            else:
                meta.pop('feedback', None)
            msg.metadata = meta
            msg.save(update_fields=['metadata', 'updated_at'])
            updated_feedback = {'message_id': str(msg.id), 'feedback': meta.get('feedback')}

        return Response({
            'success': True,
            'id': str(conv.id),
            'title': conv.title,
            'status': conv.status,
            **({'message_feedback': updated_feedback} if updated_feedback is not None else {})
        })

    def delete(self, request, conversation_id):
        conv = get_object_or_404(Conversation, id=conversation_id)
        if not check_conversation_ownership(request, conv):
            return Response({'error': 'Unauthorized: You do not have permission to delete this conversation.'}, status=status.HTTP_403_FORBIDDEN)

        conv.delete()
        return Response({'success': True, 'message': 'Conversation deleted successfully.'})


class CreateConversationView(APIView):
    """Creates a distinct new consultation conversation for an authenticated visitor."""

    def post(self, request):
        session_id = request.data.get('session_id')
        topic = request.data.get('topic', 'Operations Consultation')
        idempotency_key = request.data.get('idempotency_key')

        session = resolve_visitor_session(request)

        if not session:
            return Response({'error': 'Valid active visitor session required'}, status=status.HTTP_401_UNAUTHORIZED)
        if session_id and str(session_id) != str(session.id):
            return Response({'error': 'Session does not match the authenticated visitor.'}, status=status.HTTP_403_FORBIDDEN)

        if request.data.get('product_id'):
            return self._product_chat(request, session, request.data.get('product_id'))

        # Idempotency key check: if caller provided an explicit key and we already created it, return that
        if idempotency_key:
            existing_by_key = Conversation.objects.filter(
                visitor=session.visitor,
                messages__metadata__idempotency_key=idempotency_key
            ).first()
            if existing_by_key:
                first_msg = existing_by_key.messages.first()
                return Response({
                    'conversation_id': str(existing_by_key.id),
                    'title': existing_by_key.title,
                    'greeting': first_msg.content if first_msg else f"Hello {session.visitor.full_name}. What operational process would you like to explore today?"
                }, status=status.HTTP_200_OK)

        # Create distinct new conversation
        company_suffix = f" ({session.visitor.company_name})" if session.visitor.company_name else ""
        default_title = "New AI Consultation" if topic == "Operations Consultation" and not company_suffix else f"{topic}{company_suffix}"
        conv = Conversation.objects.create(
            visitor=session.visitor,
            session=session,
            title=default_title,
        )
        ConsultationState.objects.create(conversation=conv, current_phase='discovery')

        is_anon_visitor = (
            getattr(session.visitor, 'visitor_mode', 'registered') == 'anonymous'
            or session.visitor.full_name == 'Expo Visitor'
        )
        if is_anon_visitor:
            greeting_text = (
                "Hi there! Welcome to CAL SmartAssist. "
                "Feel free to ask anything—I'm happy to help you explore our platforms, bounce around ideas, or answer any questions."
            )
        else:
            greeting_text = (
                f"Hi {session.visitor.full_name}! Great to see you here at CAL SmartAssist. "
                "Feel free to share what you're curious about or working on today."
            )
        quick_replies = []

        metadata = {'quick_replies': quick_replies, 'sequence_number': 1, 'is_initial_greeting': True}
        if idempotency_key:
            metadata['idempotency_key'] = idempotency_key

        assistant_msg = ConversationMessage.objects.create(
            conversation=conv,
            role='assistant',
            content=greeting_text,
            metadata=metadata
        )

        return Response({
            'conversation_id': str(conv.id),
            'title': conv.title,
            'greeting': greeting_text,
            'initial_message': {
                'id': str(assistant_msg.id),
                'role': 'assistant',
                'content': greeting_text,
                'quick_replies': quick_replies,
                'is_initial_greeting': True,
                'created_at': assistant_msg.created_at.isoformat()
            }
        }, status=status.HTTP_201_CREATED)


    @staticmethod
    def _product_chat(request, session, product_id):
        """Create or resume this session's product-scoped conversation.

        The introduction is persisted once, at creation, from approved catalog
        data and validated capability records; resuming never adds another.
        """
        from django.db import transaction
        from apps.products.product_chat import (chat_product, introduction_metadata, introduction_payload, scope_of)
        from apps.visitors.coordination import lock_visitor_context
        product = chat_product(product_id)
        if product is None:
            return Response({'error': 'Product chat is not available for this product.'},
                            status=status.HTTP_404_NOT_FOUND)
        with transaction.atomic():
            lock_visitor_context(session.visitor_id)
            conv = (Conversation.objects.filter(visitor=session.visitor, session=session, product=product,
                                                status='active', is_active=True)
                    .order_by('-created_at').first())
            created = conv is None
            if created:
                conv = Conversation.objects.create(visitor=session.visitor, session=session, product=product,
                                                   title=f'{product.name} Product Chat'[:255],
                                                   topic_summary=product.name[:255])
                ConsultationState.objects.create(conversation=conv, current_phase='discovery')
                payload = introduction_payload(product)
                ConversationMessage.objects.create(
                    conversation=conv, role='assistant', content=payload['reply'],
                    metadata=introduction_metadata(product, payload['quick_replies'], payload['knowledge_sources'],
                                                   payload))
        intro = conv.messages.filter(role='assistant').order_by('created_at').first()
        return Response({
            'conversation_id': str(conv.id),
            'title': conv.title,
            'product': scope_of(product).as_dict(),
            'resumed': not created,
            'greeting': intro.content if intro else '',
            'initial_message': serialize_conversation_message(intro) if intro else None,
        }, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class ConversationMessagesView(APIView):
    """Manages messages inside a conversation with ownership checks and FIFO queuing."""

    def get(self, request, conversation_id):
        conv = get_object_or_404(Conversation, id=conversation_id)
        if not check_conversation_ownership(request, conv):
            return Response({'error': 'Unauthorized: You do not have permission to view messages in this conversation.'}, status=status.HTTP_403_FORBIDDEN)

        messages = conv.messages.order_by('created_at')
        results = [serialize_conversation_message(m) for m in messages]
        return Response(results)

    def post(self, request, conversation_id):
        conv = get_object_or_404(Conversation, id=conversation_id)
        if not check_conversation_ownership(request, conv):
            return Response({'error': 'Unauthorized: You do not have permission to post messages in this conversation.'}, status=status.HTTP_403_FORBIDDEN)

        serializer = MessageRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user_text = data['message']
        attachments = data['attachments']
        idempotency_key = data.get('idempotency_key')
        originating_message_id = data.get('originating_message_id')
        selected_suggestion = data.get('selected_suggestion')
        wait_seconds = data['wait_seconds']

        extra_user_metadata = {}
        if originating_message_id:
            extra_user_metadata['originating_message_id'] = str(originating_message_id)
        if selected_suggestion:
            extra_user_metadata['selected_suggestion'] = str(selected_suggestion)

        # Enqueue the message atomically in FIFO queue
        try:
            queued_item = queue_service.enqueue_message(
                conversation=conv,
                user_text=user_text,
                attachments=attachments,
                idempotency_key=idempotency_key,
                extra_user_metadata=extra_user_metadata,
            )
        except IdempotencyConflict as exc:
            return Response({'error': str(exc)}, status=status.HTTP_409_CONFLICT)
        except InvalidAttachment as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        user_msg = queued_item.user_message

        # If wait_seconds > 0, wait briefly if this item can be processed directly
        if wait_seconds > 0:
            start_time = time.time()
            while time.time() - start_time < wait_seconds:
                queued_item.refresh_from_db()
                if queued_item.status in ['completed', 'failed'] and queued_item.assistant_message:
                    m = queued_item.assistant_message
                    return Response(
                        serialize_conversation_message(
                            m,
                            extra={
                                'sequence_number': queued_item.sequence_number,
                                'queue_status': queued_item.status,
                                'user_message_id': str(user_msg.id) if user_msg else None,
                                'user_attachments': serialize_message_attachments(user_msg) if user_msg else [],
                            },
                        ),
                        status=status.HTTP_201_CREATED,
                    )

                if queued_item.status == 'queued':
                    break

                time.sleep(0.3)

        # If still queued or processing after wait, return 202 Accepted with queue details
        queued_item.refresh_from_db()
        serialized_user_atts = serialize_message_attachments(user_msg) if user_msg else queued_item.attachments
        return Response({
            'status': queued_item.status,
            'queued_id': str(queued_item.id),
            'sequence_number': queued_item.sequence_number,
            'user_message': {
                'id': str(user_msg.id) if user_msg else None,
                'role': 'user',
                'content': queued_item.content,
                'sequence_number': queued_item.sequence_number,
                'user_attachments': serialized_user_atts,
                'created_at': queued_item.created_at.isoformat(),
            },
            'message': 'Message queued for sequential FIFO processing.'
        }, status=status.HTTP_202_ACCEPTED)


class ConversationQueueStatusView(APIView):
    """Returns real-time queue items and FIFO processing state for an authorized conversation."""

    def get(self, request, conversation_id):
        conv = get_object_or_404(Conversation, id=conversation_id)
        if not check_conversation_ownership(request, conv):
            return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

        queue_data = queue_service.get_queue_status(str(conv.id))
        return Response(queue_data)


class RetryQueuedMessageView(APIView):
    """Re-enqueues a failed turn in the conversation queue."""

    def post(self, request, conversation_id, queued_id):
        conv = get_object_or_404(Conversation, id=conversation_id)
        if not check_conversation_ownership(request, conv):
            return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

        success = queue_service.retry_queued_message(str(queued_id))
        if success:
            return Response({'success': True, 'message': 'Message scheduled for retry.', 'queued_id': str(queued_id)})
        return Response({'success': False, 'error': 'Could not retry message (not found or not in failed state).'}, status=status.HTTP_400_BAD_REQUEST)


class RegenerateMessageView(APIView):
    """Regenerates an assistant response in place from its preceding user prompt."""

    def post(self, request, conversation_id, message_id):
        conv = get_object_or_404(Conversation, id=conversation_id)
        if not check_conversation_ownership(request, conv):
            return Response(
                {'error': 'Unauthorized: You do not have permission to regenerate messages in this conversation.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        target_msg = ConversationMessage.objects.filter(
            id=message_id,
            conversation=conv,
            role='assistant',
        ).first()
        if not target_msg:
            return Response(
                {'error': 'Assistant message not found in this conversation.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        updated_msg, error_msg, http_status = queue_service.regenerate_assistant_message(conv, target_msg)
        if error_msg or not updated_msg:
            return Response({'success': False, 'error': error_msg or 'Regeneration failed.'}, status=http_status)

        return Response(
            serialize_conversation_message(updated_msg, extra={'regenerated': True}),
            status=status.HTTP_200_OK,
        )


class FollowUpDecisionView(APIView):
    """Records visitor follow-up opt-in ('accept') or opt-out ('decline') cleanly with provenance."""

    def post(self, request, conversation_id):
        conv = get_object_or_404(Conversation, id=conversation_id)
        if not check_conversation_ownership(request, conv):
            return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

        decision = (request.data.get('decision') or '').strip().lower()
        if decision not in ('accept', 'decline'):
            return Response({'error': "decision must be 'accept' or 'decline'."}, status=status.HTTP_400_BAD_REQUEST)

        if decision == 'decline':
            conv.follow_up_offer_state = 'declined'
            conv.save(update_fields=['follow_up_offer_state', 'updated_at'])
            BusinessDiscoveryExtractor.upsert_extracted_field(
                conv,
                conv.visitor,
                field_name='contact_follow_up_preference',
                field_value='Continue without sharing details',
                provenance='DECLINED',
                confidence=1.0,
                evidence_excerpt='Visitor selected Continue without sharing details in UI',
            )
            return Response({
                'success': True,
                'follow_up_offer_state': conv.follow_up_offer_state,
                'message': 'Understood. We have noted that you prefer to explore without sharing contact details.',
            })

        conv.follow_up_offer_state = 'accepted'
        conv.save(update_fields=['follow_up_offer_state', 'updated_at'])
        return Response({
            'success': True,
            'follow_up_offer_state': conv.follow_up_offer_state,
        })


class CompleteConversationView(APIView):
    """Computes and records the 4 tailored humanized consultation completion states."""

    def post(self, request, conversation_id):
        conv = get_object_or_404(Conversation, id=conversation_id)
        if not check_conversation_ownership(request, conv):
            return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

        visitor = conv.visitor
        latest_intent = conv.intent_records.order_by('-created_at').first()
        visitor_intent = latest_intent.visitor_intent if latest_intent else (conv.intent_summary or visitor.business_intent)

        is_academic = (
            visitor.visitor_category == 'student_academic'
            or visitor_intent in ('STUDENT_LEARNING', 'ACADEMIC_ENQUIRY', 'CAREER_OR_INTERNSHIP_ENQUIRY')
        )
        has_declined_followup = (
            conv.follow_up_offer_state == 'declined'
            or ExtractedBusinessField.objects.filter(
                conversation=conv,
                field_name='contact_follow_up_preference',
                is_current=True,
                provenance='DECLINED',
            ).exists()
        )
        has_contact = visitor.visitor_mode == 'registered' and bool(visitor.primary_email or visitor.primary_mobile)
        is_business_context = (
            visitor.visitor_category in ('business_prospect', 'returning_business')
            or visitor_intent in (
                'BUSINESS_ENQUIRY',
                'PRODUCT_EXPLORATION',
                'PARTNERSHIP_ENQUIRY',
                'PRICING_OR_PROPOSAL_ENQUIRY',
                'DEMO_REQUEST',
            )
        )

        from apps.expo.branding import event_branding
        branding = event_branding()
        at_event = f" at {branding.event_name}" if branding.event_name else ""
        if is_academic:
            c_state = 'completed_academic'
            c_title = 'Thank You for Exploring with CALDIM'
            c_message = (
                f"Thank you for visiting the {branding.company_name} booth{at_event}. "
                "We hope these architectural insights and industrial examples help your learning and research journey."
            )
            next_steps = ['Download Architecture / Solution Overview', 'Explore more topics anytime']
        elif has_contact and is_business_context:
            c_state = 'completed_business_verified'
            c_title = 'Consultation & Follow-Up Preferences Saved'
            if visitor.email_verification_status == 'VERIFIED':
                c_message = (
                    f"Thank you for sharing your requirements, {visitor.full_name}. "
                    "Your verified contact preferences and consultation notes have been recorded for follow-up by our CALDIM solutions team."
                )
            else:
                c_message = (
                    f"Thank you, {visitor.full_name}. Your business requirements and contact preferences have been recorded "
                    "(email ownership verification pending)."
                )
            next_steps = ['Generate Consultation Proposal PDF', 'Finish & Clear Booth Screen']
        elif is_business_context or has_declined_followup:
            c_state = 'completed_business_no_followup'
            c_title = 'Consultation Summary Ready (No Contact Shared)'
            c_message = (
                "Thank you for discussing your operational requirements with CAL SmartAssist. "
                "We respect your privacy—no personal contact details were collected. Feel free to revisit or ask questions anytime."
            )
            next_steps = ['Download Session PDF Summary', 'Finish & Clear Booth Screen']
        else:
            c_state = 'completed_anonymous'
            c_title = 'Thanks for Exploring CAL SmartAssist'
            c_message = (
                f"Thank you for exploring our industrial technology platforms{at_event}. "
                "Feel free to start another question whenever you need!"
            )
            next_steps = ['Ask Another Question', 'Finish & Clear Booth Screen']

        conv.status = 'completed'
        conv.completion_state = c_state
        conv.completed_at = timezone.now()
        conv.save(update_fields=['status', 'completion_state', 'completed_at', 'updated_at'])

        return Response({
            'success': True,
            'conversation_id': str(conv.id),
            'completion_state': c_state,
            'completion_title': c_title,
            'completion_message': c_message,
            'next_steps': next_steps,
            'closing_message': branding.closing_message(),
            'event': branding.as_dict(),
            'visitor_category': visitor.visitor_category,
            'email_verification_status': visitor.email_verification_status,
            'follow_up_offer_state': conv.follow_up_offer_state,
        })
