import logging
import threading
import time
from datetime import timedelta
from django.conf import settings
from django.utils import timezone
from django.db import transaction
from django.db.models import Q
from apps.conversations.models import Conversation, ConversationMessage, QueuedMessage
from apps.consultations.models import ConsultationState
from apps.uploads.models import UploadedDocument
from apps.ai.service import ai_orchestrator

logger = logging.getLogger(__name__)

# Conversation-level mutex locks ensuring strict serialization per conversation
_locks_lock = threading.Lock()
_conversation_locks = {}

def get_conversation_lock(conversation_id: str) -> threading.Lock:
    with _locks_lock:
        cid = str(conversation_id)
        if cid not in _conversation_locks:
            _conversation_locks[cid] = threading.Lock()
        return _conversation_locks[cid]

def safe_db_op(func, max_retries=6, delay=0.2):
    for attempt in range(max_retries):
        try:
            return func()
        except Exception as e:
            if 'locked' in str(e).lower() and attempt < max_retries - 1:
                time.sleep(delay * (attempt + 1))
                continue
            logger.warning(f"Database operation failed or locked: {e}")
            return None


class ConversationQueueService:
    """
    Manages FIFO queue ingestion, atomic sequence ordering, and sequential execution
    for visitor conversations, ensuring Turn N finishes before Turn N+1 begins.
    """

    def enqueue_message(
        self,
        conversation: Conversation,
        user_text: str,
        attachments: list = None,
        idempotency_key: str = None,
        trigger_worker: bool = True,
        extra_user_metadata: dict = None,
    ) -> QueuedMessage:
        """
        Atomically assigns sequence number, persists the user message, and creates the queued item.
        """
        attachments = attachments or []
        extra_user_metadata = extra_user_metadata or {}
        user_text = user_text.strip()

        with transaction.atomic():
            # Lock the conversation record to assign monotonic sequence atomically
            conv = Conversation.objects.select_for_update().get(id=conversation.id)
            conv.current_sequence_counter += 1
            seq = conv.current_sequence_counter
            conv.save(update_fields=['current_sequence_counter', 'updated_at'])

            # If idempotency key provided, check for existing
            if idempotency_key:
                existing = QueuedMessage.objects.filter(conversation=conv, idempotency_key=idempotency_key).first()
                if existing:
                    return existing

            # Verify and link only uploaded documents belonging to this visitor & conversation
            owned_docs = []
            resolved_attachments = []
            if attachments:
                att_ids = [att['id'] if isinstance(att, dict) and 'id' in att else att for att in attachments]
                owned_docs = list(UploadedDocument.objects.filter(id__in=att_ids, conversation=conv, visitor=conv.visitor))
                for doc in owned_docs:
                    resolved_attachments.append({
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

            # Persist user turn message immediately
            user_meta = {'sequence_number': seq}
            if resolved_attachments or attachments:
                user_meta['user_attachments'] = resolved_attachments or attachments
            if isinstance(extra_user_metadata, dict):
                for mk, mv in extra_user_metadata.items():
                    if mv is not None and mv != '':
                        user_meta[mk] = mv

            user_msg = ConversationMessage.objects.create(
                conversation=conv,
                role='user',
                content=user_text,
                metadata=user_meta
            )

            # Associate verified uploaded documents with this specific message
            if owned_docs:
                UploadedDocument.objects.filter(id__in=[d.id for d in owned_docs]).update(message=user_msg)

            # Determine initial queue position
            active_ahead = QueuedMessage.objects.filter(
                conversation=conv,
                status__in=['queued', 'processing']
            ).count()

            initial_status = 'processing' if active_ahead == 0 and not conv.is_processing_turn else 'queued'

            queued_item = QueuedMessage.objects.create(
                conversation=conv,
                visitor=conv.visitor,
                session=conv.session,
                sequence_number=seq,
                content=user_text,
                attachments=attachments,
                status=initial_status,
                user_message=user_msg,
                idempotency_key=idempotency_key or f"{conv.id}:{seq}"
            )

        # Trigger background queue worker ONLY in inline dev/test mode; external supervised worker claims durably in production
        worker_mode = getattr(settings, 'BACKGROUND_WORKER_MODE', 'inline')
        if trigger_worker and worker_mode == 'inline':
            self.trigger_worker_async(str(conversation.id))
        return queued_item

    def recover_stale_leases(self) -> int:
        """Re-queues processing items whose worker lease expired (crash/restart recovery for G06)."""
        now = timezone.now()
        return QueuedMessage.objects.filter(
            status='processing',
            lease_expires_at__isnull=False,
            lease_expires_at__lt=now,
        ).update(status='queued', worker_id='', lease_expires_at=None, updated_at=now)

    def claim_and_process_next_conversation(self, worker_id: str = 'worker-default') -> bool:
        """Claims the oldest ready conversation queue item with a durable lease and processes the conversation FIFO."""
        self.recover_stale_leases()
        now = timezone.now()
        next_item = (
            QueuedMessage.objects.filter(
                Q(status__in=['pending', 'queued'])
                & (Q(next_retry_at__isnull=True) | Q(next_retry_at__lte=now))
            )
            .order_by('created_at', 'sequence_number')
            .first()
        )
        if not next_item:
            return False

        lease_until = now + timedelta(seconds=120)
        with transaction.atomic():
            claimed = QueuedMessage.objects.filter(
                id=next_item.id,
                status__in=['pending', 'queued'],
            ).update(status='processing', worker_id=worker_id, lease_expires_at=lease_until, updated_at=now)
        if not claimed:
            return False

        self.process_conversation_queue(str(next_item.conversation_id), worker_id=worker_id)
        return True

    def trigger_worker_async(self, conversation_id: str):
        """Dispatches sequential processing for a conversation in a separate background thread."""
        thread = threading.Thread(
            target=self.process_conversation_queue,
            args=(str(conversation_id),),
            daemon=True,
            name=f"QueueWorker-{conversation_id[:8]}"
        )
        thread.start()

    def process_conversation_queue(self, conversation_id: str, worker_id: str = 'inline'):
        """
        Strict FIFO processor for a specific conversation with durable lease extension.
        Serializes execution so multiple messages in the same conversation never run concurrently.
        """
        conv_lock = get_conversation_lock(conversation_id)

        # Acquire per-conversation mutex lock
        if not conv_lock.acquire(blocking=True, timeout=60):
            logger.warning(f"Timeout waiting for conversation lock: {conversation_id}")
            return

        from django.db import connection
        try:
            with connection.cursor() as cursor:
                cursor.execute('PRAGMA busy_timeout = 60000;')
        except Exception:
            pass

        try:
            while True:
                # 1. Fetch the oldest pending/queued message in sequence with retry on table lock
                item = None
                for _ in range(5):
                    try:
                        item = (
                            QueuedMessage.objects.filter(
                                conversation_id=conversation_id,
                                status__in=['pending', 'queued', 'processing']
                            )
                            .exclude(status__in=['completed', 'failed', 'dead_letter', 'cancelled'])
                            .order_by('sequence_number')
                            .first()
                        )
                        break
                    except Exception as db_err:
                        if 'locked' in str(db_err).lower():
                            time.sleep(0.15)
                            continue
                        raise

                if not item:
                    # Queue empty for this conversation
                    safe_db_op(lambda: Conversation.objects.filter(id=conversation_id).update(is_processing_turn=False))
                    break

                # 2. Claim/renew lease & mark processing
                item.status = 'processing'
                item.worker_id = worker_id
                item.lease_expires_at = timezone.now() + timedelta(seconds=120)
                if not item.started_at:
                    item.started_at = timezone.now()
                safe_db_op(lambda: item.save(update_fields=['status', 'worker_id', 'lease_expires_at', 'started_at', 'updated_at']))
                safe_db_op(lambda: Conversation.objects.filter(id=conversation_id).update(is_processing_turn=True))

                # 3. Verify and wait for any uploaded attachments referenced
                if item.attachments:
                    self._ensure_attachments_ready(conversation_id, item.attachments)

                # 4. Process with AI Orchestrator
                conv = Conversation.objects.get(id=conversation_id)
                success = False

                for attempt in range(item.max_retries):
                    try:
                        logger.info(f"Processing turn #{item.sequence_number} for conversation {conv.id} (attempt {attempt + 1})")
                        orig_id = (item.user_message.metadata or {}).get('originating_message_id') if item.user_message else None
                        if orig_id:
                            ai_turn = ai_orchestrator.process_turn(conv, item.content, originating_message_id=orig_id)
                        else:
                            ai_turn = ai_orchestrator.process_turn(conv, item.content)

                        # Explicit AI error handling (Requirements 8, 9, 10):
                        # Display clear error state with retry option. Never mark as completed when generation failed.
                        if ai_turn.get('is_error'):
                            logger.error(f"Turn #{item.sequence_number} returned an AI generation error: {ai_turn.get('error_message')}")
                            item.status = 'failed'
                            item.error_message = ai_turn.get('error_message', 'AI service unavailable')
                            item.completed_at = timezone.now()

                            error_msg = ConversationMessage.objects.create(
                                conversation=conv,
                                role='assistant',
                                content=ai_turn.get('reply'),
                                metadata={
                                    'sequence_number': item.sequence_number,
                                    'is_error': True,
                                    'can_retry': True,
                                    'error_details': item.error_message,
                                    'queued_id': str(item.id)
                                }
                            )
                            item.assistant_message = error_msg
                            item.save(update_fields=['status', 'error_message', 'completed_at', 'assistant_message', 'updated_at'])
                            break

                        # 5. Extract state updates and structured metadata
                        user_msg = item.user_message
                        metadata = self._apply_ai_turn_state_and_metadata(
                            conv=conv,
                            ai_turn=ai_turn,
                            sequence_number=item.sequence_number,
                            extra_metadata={
                                'user_message_id': str(user_msg.id) if user_msg else None,
                                'queued_id': str(item.id),
                            },
                        )

                        # 6. Persist completed AI response with strict idempotency
                        existing_assistant = None
                        if user_msg:
                            existing_assistant = ConversationMessage.objects.filter(
                                conversation=conv,
                                role='assistant',
                                metadata__user_message_id=str(user_msg.id)
                            ).first()

                        if not existing_assistant:
                            existing_assistant = ConversationMessage.objects.filter(
                                conversation=conv,
                                role='assistant',
                                metadata__queued_id=str(item.id)
                            ).first()

                        if not existing_assistant and ai_turn.get('reply'):
                            # Guard against identical duplicate created in the same turn window
                            recent_assistant = conv.messages.filter(role='assistant').order_by('-created_at').first()
                            if recent_assistant and recent_assistant.content == ai_turn.get('reply'):
                                existing_assistant = recent_assistant

                        if existing_assistant:
                            existing_assistant.content = ai_turn.get('reply', existing_assistant.content)
                            existing_assistant.metadata = metadata
                            existing_assistant.save(update_fields=['content', 'metadata', 'updated_at'])
                            assistant_msg = existing_assistant
                        else:
                            assistant_msg = ConversationMessage.objects.create(
                                conversation=conv,
                                role='assistant',
                                content=ai_turn.get('reply', 'I have analyzed your requirement. How else can we optimize your operations?'),
                                metadata=metadata
                            )

                        # Update dynamic conversation title & topic summary
                        ctx = metadata.get('context_state', {})
                        new_title = ai_turn.get('conversation_title') or ctx.get('current_focus')
                        if new_title and (conv.title.startswith('New ') or 'Operations Consultation' in conv.title or conv.title == 'New Consultation'):
                            clean_t = new_title.strip()[:60]
                            conv.title = clean_t
                            conv.topic_summary = clean_t
                            conv.save(update_fields=['title', 'topic_summary', 'updated_at'])
                        elif ctx.get('current_focus') and not conv.topic_summary:
                            conv.topic_summary = ctx['current_focus']
                            conv.save(update_fields=['topic_summary', 'updated_at'])

                        # 7. Commit completed status
                        item.status = 'completed'
                        item.completed_at = timezone.now()
                        item.assistant_message = assistant_msg
                        item.save(update_fields=['status', 'completed_at', 'assistant_message', 'updated_at'])
                        success = True
                        break

                    except Exception as e:
                        logger.error(f"Error processing Turn #{item.sequence_number}: {e}")
                        item.retry_count += 1
                        item.error_message = str(e)
                        item.save(update_fields=['retry_count', 'error_message', 'updated_at'])
                        if attempt < item.max_retries - 1:
                            time.sleep(min(1.5 ** attempt, 3.0))

                # If failed after all retries
                if not success:
                    item.status = 'failed'
                    item.completed_at = timezone.now()
                    item.save(update_fields=['status', 'completed_at', 'updated_at'])

                    # Create explicit error assistant turn with Retry capability
                    fallback_msg = ConversationMessage.objects.create(
                        conversation=conv,
                        role='assistant',
                        content="I encountered a momentary delay with the AI service while processing your request. Please click **Retry** below to regenerate the response.",
                        metadata={
                            'sequence_number': item.sequence_number,
                            'is_fallback': True,
                            'is_error': True,
                            'can_retry': True,
                            'queued_id': str(item.id),
                            'quick_replies': [],
                        }
                    )
                    item.assistant_message = fallback_msg
                    item.save(update_fields=['assistant_message'])

        finally:
            try:
                safe_db_op(lambda: Conversation.objects.filter(id=conversation_id).update(is_processing_turn=False))
            except Exception:
                pass
            conv_lock.release()
            if threading.current_thread() != threading.main_thread():
                from django.db import connection
                try:
                    connection.close()
                except Exception:
                    pass

    def _ensure_attachments_ready(self, conversation_id: str, attachments: list):
        """Verifies that uploaded documents are ready before feeding them to Gemini."""
        for att in attachments:
            att_id = att.get('id')
            if not att_id:
                continue
            doc = UploadedDocument.objects.filter(id=att_id, conversation_id=conversation_id).first()
            if doc and doc.processing_status == 'processing':
                # Wait up to 3 seconds for document parsing/validation to finish
                for _ in range(6):
                    time.sleep(0.5)
                    doc.refresh_from_db()
                    if doc.processing_status in ['ready', 'failed']:
                        break

    def get_queue_status(self, conversation_id: str) -> dict:
        """Returns live queue status and active items for a conversation."""
        items = QueuedMessage.objects.filter(conversation_id=conversation_id).order_by('sequence_number')
        pending_items = items.filter(status__in=['pending', 'queued'])
        processing_item = items.filter(status='processing').first()

        results = []
        for it in items:
            results.append({
                'id': str(it.id),
                'sequence_number': it.sequence_number,
                'content': it.content,
                'status': it.status,
                'retry_count': it.retry_count,
                'user_message_id': str(it.user_message.id) if it.user_message else None,
                'assistant_message_id': str(it.assistant_message.id) if it.assistant_message else None,
                'started_at': it.started_at.isoformat() if it.started_at else None,
                'completed_at': it.completed_at.isoformat() if it.completed_at else None,
                'created_at': it.created_at.isoformat(),
            })

        return {
            'conversation_id': str(conversation_id),
            'total_queued': items.count(),
            'pending_count': pending_items.count(),
            'is_processing': processing_item is not None,
            'processing_item_id': str(processing_item.id) if processing_item else None,
            'items': results
        }

    def _apply_ai_turn_state_and_metadata(
        self,
        conv: Conversation,
        ai_turn: dict,
        sequence_number,
        extra_metadata: dict = None,
    ) -> dict:
        """Updates ConsultationState from an AI turn and constructs canonical message metadata."""
        state, _ = ConsultationState.objects.get_or_create(conversation=conv)
        ctx = ai_turn.get('context_state', {}) or {}
        product_fit = ai_turn.get('product_fit', {}) or {}

        context_state = {
            'industry': ctx.get('industry') or state.discovered_industry or conv.visitor.industry,
            'current_focus': ctx.get('current_focus') or state.current_focus or 'Operational Analysis',
            'known_so_far': ctx.get('known_so_far') or state.known_so_far or 'Discussing requirements',
            'still_to_clarify': ctx.get('still_to_clarify') or state.still_to_clarify or 'Operational workflow',
            'stage': ai_turn.get('stage') or state.current_phase,
            'product_fit_status': product_fit.get('status') or state.product_fit_status or 'pending',
            'product_fit_title': product_fit.get('title') or state.product_fit_title or 'Pending discovery',
            'product_fit_message': product_fit.get('message') or state.product_fit_message or 'No product recommendation until requirements are clear.',
        }

        roadmap_data = ai_turn.get('roadmap', {})
        if roadmap_data and roadmap_data.get('phases'):
            state.implementation_roadmap = roadmap_data['phases']
            state.save(update_fields=['implementation_roadmap', 'updated_at'])

        metadata = {
            'sequence_number': sequence_number,
            'quick_replies': ai_turn.get('quick_replies', []),
            'phase': ai_turn.get('stage', 'discovery'),
            'context_state': context_state,
            'intent': ai_turn.get('intent', 'business_consultation'),
            'visitor_intent': ai_turn.get('visitor_intent'),
            'visitor_category': ai_turn.get('visitor_category'),
            'follow_up_offer_state': ai_turn.get('follow_up_offer_state'),
            'knowledge_sources': ai_turn.get('knowledge_sources', []),
        }

        if ai_turn.get('visual_inspection'):
            metadata['visual_inspection'] = ai_turn['visual_inspection']

        if ai_turn.get('visual_representation'):
            v_rep = ai_turn['visual_representation']
            if isinstance(v_rep, dict) and v_rep.get('should_generate') is not False:
                metadata['visual_representation'] = v_rep

        matched = product_fit.get('matched_products', [])
        if matched and product_fit.get('status') in ['fit_found', 'partial_fit', 'fit_with_customization']:
            metadata['recommendations'] = [{
                'product_name': p.get('product_name'),
                'fit_classification': p.get('fit_classification', 'direct_fit'),
                'fit_label': p.get('fit_classification', '').replace('_', ' ').title(),
                'rationale': p.get('rationale', ''),
                'evidence_points': p.get('evidence_points', []),
                'gaps': p.get('gaps', []),
                'requires_staff_review': p.get('requires_staff_review', False),
            } for p in matched]

        if ai_turn.get('diagram', {}).get('should_generate'):
            diag = ai_turn['diagram']
            metadata['diagram'] = {
                'title': diag.get('title', 'Optimized Architecture'),
                'diagram_type': diag.get('diagram_type', 'flowchart'),
                'summary': diag.get('summary', ''),
                'nodes': diag.get('nodes', []),
                'edges': diag.get('edges', []),
            }

        if ai_turn.get('cost_comparison', {}).get('should_include'):
            cost = ai_turn['cost_comparison']
            metadata['cost_comparison'] = cost
            metadata['chart'] = {
                'title': 'Cost & Investment Analysis',
                'chart_type': 'bar',
                'primary_label': 'Traditional Manual Process',
                'secondary_label': 'CALDIM Automated Solution',
                'unit': '₹ INR',
                'data': [
                    {'label': 'Initial Setup & Hardware', 'value': 200000, 'secondary_value': cost.get('tco_breakdown', {}).get('setup', 40000)},
                    {'label': 'Annual Operational Cost', 'value': cost.get('traditional_cost', 450000), 'secondary_value': cost.get('caldim_solution_cost', 220000)},
                    {'label': 'Estimated Net Annual Savings', 'value': 0, 'secondary_value': cost.get('annual_savings', 230000)},
                ],
            }

        if extra_metadata:
            metadata.update(extra_metadata)

        return metadata

    def regenerate_assistant_message(self, conversation: Conversation, target_msg: ConversationMessage):
        """
        Regenerates an assistant response in place from its triggering user prompt.
        Returns (updated_message, error_message, http_status).
        """
        if QueuedMessage.objects.filter(conversation=conversation, status__in=['queued', 'processing']).exists():
            return None, 'A response is already being generated in this conversation. Please wait a moment.', 409

        prev_meta = dict(target_msg.metadata or {})
        user_msg = None
        if prev_meta.get('user_message_id'):
            user_msg = ConversationMessage.objects.filter(
                id=prev_meta['user_message_id'],
                conversation=conversation,
                role='user',
            ).first()
        if not user_msg:
            user_msg = (
                ConversationMessage.objects.filter(
                    conversation=conversation,
                    role='user',
                    created_at__lte=target_msg.created_at,
                )
                .order_by('-created_at')
                .first()
            )
        if not user_msg:
            return None, 'Cannot regenerate an initial welcome greeting without a preceding user prompt.', 400

        conv_lock = get_conversation_lock(str(conversation.id))
        if not conv_lock.acquire(blocking=True, timeout=60):
            return None, 'Conversation is currently busy. Please try again shortly.', 409

        try:
            safe_db_op(lambda: Conversation.objects.filter(id=conversation.id).update(is_processing_turn=True))
            ai_turn = ai_orchestrator.process_turn(
                conversation,
                user_msg.content,
                exclude_message_ids=[target_msg.id],
            )
            if not ai_turn or ai_turn.get('is_error'):
                err_msg = (ai_turn or {}).get('error_message') or 'AI service is temporarily unavailable. Please try again.'
                return None, err_msg, 503

            seq_num = prev_meta.get('sequence_number') or (user_msg.metadata or {}).get('sequence_number')
            new_meta = self._apply_ai_turn_state_and_metadata(
                conv=conversation,
                ai_turn=ai_turn,
                sequence_number=seq_num,
                extra_metadata={
                    'user_message_id': str(user_msg.id),
                    **({'queued_id': prev_meta['queued_id']} if prev_meta.get('queued_id') else {}),
                    'regenerated_at': timezone.now().isoformat(),
                    'regenerate_count': int(prev_meta.get('regenerate_count') or 0) + 1,
                },
            )
            # Clear stale rating flags on regenerated reply
            new_meta.pop('feedback', None)

            target_msg.content = ai_turn.get('reply') or target_msg.content
            target_msg.metadata = new_meta
            target_msg.save(update_fields=['content', 'metadata', 'updated_at'])
            return target_msg, None, 200
        except Exception as exc:
            logger.error(f"Regenerate failed for message {target_msg.id}: {exc}")
            return None, f'Unable to regenerate response: {exc}', 503
        finally:
            safe_db_op(lambda: Conversation.objects.filter(id=conversation.id).update(is_processing_turn=False))
            conv_lock.release()

    def retry_queued_message(self, queued_id: str) -> bool:
        """Re-enqueues a failed message to re-execute in FIFO order."""
        item = QueuedMessage.objects.filter(id=queued_id).first()
        if not item or item.status != 'failed':
            return False

        item.status = 'queued'
        item.retry_count = 0
        item.error_message = ''
        item.save(update_fields=['status', 'retry_count', 'error_message', 'updated_at'])

        self.trigger_worker_async(str(item.conversation_id))
        return True


queue_service = ConversationQueueService()
