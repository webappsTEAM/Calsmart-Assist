import time
from datetime import timedelta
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

class VisitorConversationListView(APIView):
    """Lists conversations for the authenticated visitor/session with search, time filters, and pagination."""

    def get(self, request):
        session_token = request.headers.get('X-Session-Token') or request.query_params.get('session_id') or request.query_params.get('session_token')
        
        session = None
        if session_token:
            session = VisitorSession.objects.filter(session_token=session_token).first()
            if not session:
                session = VisitorSession.objects.filter(id=session_token).first()

        # If session found, filter by visitor
        if session:
            qs = Conversation.objects.filter(visitor=session.visitor)
        else:
            # Fallback for kiosk/demo mode: return latest conversations
            qs = Conversation.objects.all()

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
    """Allows renaming, archiving, and deleting conversations."""

    def patch(self, request, conversation_id):
        conv = get_object_or_404(Conversation, id=conversation_id)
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
        conv.delete()
        return Response({'success': True, 'message': 'Conversation deleted successfully.'})


class CreateConversationView(APIView):
    def post(self, request):
        session_id = request.data.get('session_id')
        topic = request.data.get('topic', 'Operations Consultation')
        idempotency_key = request.data.get('idempotency_key')

        session = VisitorSession.objects.filter(id=session_id).first()
        if not session:
            session = VisitorSession.objects.filter(session_token=session_id).first()

        if not session:
            return Response({'error': 'Valid visitor session required'}, status=status.HTTP_400_BAD_REQUEST)

        # Idempotency / rapid double-click guard: check if an empty conversation was just created in the last 5 seconds
        recent_threshold = timezone.now() - timedelta(seconds=5)
        recent_empty = Conversation.objects.filter(
            visitor=session.visitor,
            session=session,
            created_at__gte=recent_threshold
        ).filter(messages__role='user').count()

        if recent_empty == 0:
            existing_recent = Conversation.objects.filter(
                visitor=session.visitor,
                session=session,
                created_at__gte=recent_threshold
            ).order_by('-created_at').first()
            if existing_recent and existing_recent.messages.filter(role='user').count() == 0:
                first_msg = existing_recent.messages.first()
                return Response({
                    'conversation_id': str(existing_recent.id),
                    'title': existing_recent.title,
                    'greeting': first_msg.content if first_msg else f"Hello {session.visitor.full_name}. What operational process would you like to explore today?"
                }, status=status.HTTP_200_OK)

        conv = Conversation.objects.create(
            visitor=session.visitor,
            session=session,
            title=f"{topic} ({session.visitor.company_name})"
        )
        ConsultationState.objects.create(conversation=conv, current_phase='discovery')

        greeting_text = f"Hello {session.visitor.full_name}. What operational process or manufacturing challenge would you like to explore today?"
        quick_replies = [
            "Warehouse & inventory tracking",
            "Workforce & payroll operations",
            "Asset maintenance & uptime",
            "Production line bottleneck"
        ]

        assistant_msg = ConversationMessage.objects.create(
            conversation=conv,
            role='assistant',
            content=greeting_text,
            metadata={'quick_replies': quick_replies, 'sequence_number': 1}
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
    def get(self, request, conversation_id):
        conv = get_object_or_404(Conversation, id=conversation_id)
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
            results.append(msg_data)

        return Response(results)

    def post(self, request, conversation_id):
        conv = get_object_or_404(Conversation, id=conversation_id)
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

                # If item is queued behind another active turn, don't keep client waiting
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
    """Returns real-time queue items and FIFO processing state for a conversation."""

    def get(self, request, conversation_id):
        conv = get_object_or_404(Conversation, id=conversation_id)
        queue_data = queue_service.get_queue_status(str(conv.id))
        return Response(queue_data)


class RetryQueuedMessageView(APIView):
    """Re-enqueues a failed turn in the conversation queue."""

    def post(self, request, conversation_id, queued_id):
        conv = get_object_or_404(Conversation, id=conversation_id)
        success = queue_service.retry_queued_message(str(queued_id))
        if success:
            return Response({'success': True, 'message': 'Message scheduled for retry.', 'queued_id': str(queued_id)})
        return Response({'success': False, 'error': 'Could not retry message (not found or not in failed state).'}, status=status.HTTP_400_BAD_REQUEST)


