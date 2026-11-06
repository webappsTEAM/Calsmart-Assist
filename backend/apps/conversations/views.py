import time
from datetime import timedelta
from django.conf import settings
from django.utils import timezone
from django.db.models import Q
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from apps.conversations.models import Conversation, ConversationMessage, QueuedMessage
from apps.sessions_app.models import VisitorSession
from apps.consultations.models import ConsultationState
from apps.recommendations.models import ProductRecommendation, SolutionComparison
from apps.diagrams.models import GeneratedDiagram
from apps.ai.service import ai_orchestrator
from apps.conversations.queue_service import queue_service

def is_staff_user(user) -> bool:
    if not user:
        return False
    return bool(getattr(user, 'is_staff', False) or getattr(user, 'is_superuser', False))

def check_conversation_ownership(request, conv: Conversation) -> bool:
    """Verifies that the request belongs to the conversation owner or authorized staff."""
    if is_staff_user(request.user):
        return True
    staff_key = getattr(settings, 'STAFF_API_KEY', None)
    if staff_key and (request.headers.get('X-Staff-Token') == staff_key or request.headers.get('x-staff-token') == staff_key):
        return True

    token = (
        request.headers.get('X-Session-Token') or 
        request.headers.get('x-session-token') or 
        request.query_params.get('session_token') or
        (request.data.get('session_token') if hasattr(request, 'data') and isinstance(request.data, dict) else None)
    )
    if token:
        session = VisitorSession.objects.filter(session_token=token, is_active=True).first()
        if not session:
            session = VisitorSession.objects.filter(id=token, is_active=True).first()
        if session and session.visitor_id == conv.visitor_id:
            return True
    return False


class VisitorConversationListView(APIView):
    """Lists conversations for the authenticated visitor/session with search, time filters, and pagination."""

    def get(self, request):
        session_token = (
            request.headers.get('X-Session-Token') or 
            request.headers.get('x-session-token') or 
            request.query_params.get('session_id') or 
            request.query_params.get('session_token')
        )
        
        session = None
        if session_token:
            session = VisitorSession.objects.filter(session_token=session_token, is_active=True).first()
            if not session:
                session = VisitorSession.objects.filter(id=session_token, is_active=True).first()

        is_staff = is_staff_user(request.user) or \
                   (getattr(settings, 'STAFF_API_KEY', None) and request.headers.get('X-Staff-Token') == settings.STAFF_API_KEY)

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
            })

        return Response({
            'count': total_count,
            'page': page,
            'page_size': page_size,
            'has_more': end_idx < total_count,
            'results': results
        })


class ConversationDetailView(APIView):
    """Allows renaming, archiving, and deleting conversations with authorization enforcement."""

    def patch(self, request, conversation_id):
        conv = get_object_or_404(Conversation, id=conversation_id)
        if not check_conversation_ownership(request, conv):
            return Response({'error': 'Unauthorized: You do not have permission to modify this conversation.'}, status=status.HTTP_403_FORBIDDEN)

        if 'title' in request.data:
            conv.title = request.data['title'].strip()
        if 'status' in request.data:
            conv.status = request.data['status']
        conv.save(update_fields=['title', 'status', 'updated_at'])

        return Response({
            'success': True,
            'id': str(conv.id),
            'title': conv.title,
            'status': conv.status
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
        session_id = (
            request.data.get('session_id') or 
            request.headers.get('X-Session-Token') or 
            request.headers.get('x-session-token')
        )
        topic = request.data.get('topic', 'Operations Consultation')
        idempotency_key = request.data.get('idempotency_key')

        session = None
        if session_id:
            session = VisitorSession.objects.filter(id=session_id, is_active=True).first()
            if not session:
                session = VisitorSession.objects.filter(session_token=session_id, is_active=True).first()

        if not session:
            return Response({'error': 'Valid active visitor session required'}, status=status.HTTP_401_UNAUTHORIZED)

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
        conv = Conversation.objects.create(
            visitor=session.visitor,
            session=session,
            title=f"{topic} ({session.visitor.company_name})"
        )
        ConsultationState.objects.create(conversation=conv, current_phase='discovery')

        greeting_text = f"Hello {session.visitor.full_name}. Welcome to CALDIM IntelliSolve AI. What operational challenge or business requirement would you like to explore today?"
        quick_replies = []

        metadata = {'quick_replies': quick_replies, 'sequence_number': 1}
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
                'created_at': assistant_msg.created_at.isoformat()
            }
        }, status=status.HTTP_201_CREATED)


class ConversationMessagesView(APIView):
    """Manages messages inside a conversation with ownership checks and FIFO queuing."""

    def get(self, request, conversation_id):
        conv = get_object_or_404(Conversation, id=conversation_id)
        if not check_conversation_ownership(request, conv):
            return Response({'error': 'Unauthorized: You do not have permission to view messages in this conversation.'}, status=status.HTTP_403_FORBIDDEN)

        messages = conv.messages.order_by('created_at')
        results = []
        for m in messages:
            msg_data = {
                'id': str(m.id),
                'role': m.role,
                'content': m.content,
                'created_at': m.created_at.isoformat(),
                'quick_replies': m.metadata.get('quick_replies', []),
                'diagram': m.metadata.get('diagram'),
                'chart': m.metadata.get('chart'),
                'recommendations': m.metadata.get('recommendations'),
                'cost_comparison': m.metadata.get('cost_comparison'),
                'context_state': m.metadata.get('context_state'),
                'visual_inspection': m.metadata.get('visual_inspection'),
                'visual_representation': m.metadata.get('visual_representation'),
                'intent': m.metadata.get('intent'),
                'knowledge_sources': m.metadata.get('knowledge_sources', []),
                'user_attachments': m.metadata.get('user_attachments', []),
                'sequence_number': m.metadata.get('sequence_number'),
            }

            attachments_list = []
            for doc in m.attachments.all():
                attachments_list.append({
                    'id': str(doc.id),
                    'original_filename': doc.original_filename,
                    'file_type': doc.file_type,
                    'file_size_formatted': doc.file_size_formatted,
                    'download_url': f"/api/v1/uploads/documents/{doc.id}/download/",
                    'is_image': doc.is_image
                })
            if not attachments_list and m.metadata.get('user_attachments'):
                attachments_list = m.metadata.get('user_attachments')

            msg_data['attachments'] = attachments_list
            msg_data['user_attachments'] = attachments_list
            results.append(msg_data)

        return Response(results)

    def post(self, request, conversation_id):
        conv = get_object_or_404(Conversation, id=conversation_id)
        if not check_conversation_ownership(request, conv):
            return Response({'error': 'Unauthorized: You do not have permission to post messages in this conversation.'}, status=status.HTTP_403_FORBIDDEN)

        user_text = request.data.get('message', '').strip()
        if not user_text:
            return Response({'error': 'Message text is required'}, status=status.HTTP_400_BAD_REQUEST)

        attachments = request.data.get('attachments', [])
        idempotency_key = request.data.get('idempotency_key')
        wait_seconds = float(request.data.get('wait_seconds', 8.0))

        # Enqueue the message atomically in FIFO queue
        queued_item = queue_service.enqueue_message(
            conversation=conv,
            user_text=user_text,
            attachments=attachments,
            idempotency_key=idempotency_key
        )

        user_msg = queued_item.user_message

        # If wait_seconds > 0, wait briefly if this item can be processed directly
        if wait_seconds > 0:
            start_time = time.time()
            while time.time() - start_time < wait_seconds:
                queued_item.refresh_from_db()
                if queued_item.status in ['completed', 'failed'] and queued_item.assistant_message:
                    m = queued_item.assistant_message
                    meta = m.metadata or {}
                    return Response({
                        'id': str(m.id),
                        'role': m.role,
                        'content': m.content,
                        'created_at': m.created_at.isoformat(),
                        'quick_replies': meta.get('quick_replies', []),
                        'diagram': meta.get('diagram'),
                        'chart': meta.get('chart'),
                        'recommendations': meta.get('recommendations'),
                        'cost_comparison': meta.get('cost_comparison'),
                        'visual_inspection': meta.get('visual_inspection'),
                        'visual_representation': meta.get('visual_representation'),
                        'intent': meta.get('intent'),
                        'knowledge_sources': meta.get('knowledge_sources', []),
                        'context_state': meta.get('context_state'),
                        'sequence_number': queued_item.sequence_number,
                        'queue_status': queued_item.status,
                        'user_message_id': str(user_msg.id) if user_msg else None,
                    }, status=status.HTTP_201_CREATED)

                if queued_item.status == 'queued':
                    break

                time.sleep(0.3)

        # If still queued or processing after wait, return 202 Accepted with queue details
        queued_item.refresh_from_db()
        return Response({
            'status': queued_item.status,
            'queued_id': str(queued_item.id),
            'sequence_number': queued_item.sequence_number,
            'user_message': {
                'id': str(user_msg.id) if user_msg else None,
                'role': 'user',
                'content': queued_item.content,
                'sequence_number': queued_item.sequence_number,
                'user_attachments': queued_item.attachments,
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
