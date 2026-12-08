import logging
import threading
import time
import uuid
from datetime import timedelta
from django.conf import settings
from django.utils import timezone
from django.db import transaction, connection
from django.db.models import Q
from apps.conversations.models import Conversation, ConversationMessage, QueuedMessage
from apps.consultations.models import ConsultationState
from apps.uploads.models import UploadedDocument
from apps.ai.service import ai_orchestrator
from apps.sessions_app.exceptions import SessionClosed
from apps.ai.staged_generation import StaleAttachment, StaleTurn

logger = logging.getLogger(__name__)

# Conversation-level mutex locks ensuring strict serialization per conversation
_locks_lock = threading.Lock()
_conversation_locks = {}


class IdempotencyConflict(Exception):
    pass


class InvalidAttachment(Exception):
    pass


class LeaseLost(Exception):
    """This worker no longer owns the queue item (expired, stolen or completed)."""


from dataclasses import dataclass as _dataclass


@_dataclass(frozen=True)
class QueueClaim:
    """Durable ownership: item, random token and the fencing generation it was issued."""
    item_id: str
    token: str
    generation: int


def _lease_seconds() -> int:
    return max(1, int(getattr(settings, 'QUEUE_LEASE_SECONDS', 120)))


def _lease_expiry():
    """Database-time expiry: NOW() + lease (never the worker's clock)."""
    from django.db.models import DateTimeField, ExpressionWrapper
    from django.db.models.functions import Now
    return ExpressionWrapper(Now() + timedelta(seconds=_lease_seconds()), output_field=DateTimeField())


class _LeaseHeartbeat:
    """Renews the lease from a separate thread and DB connection (autocommit), so
    renewal is independently visible to other workers while generation runs."""

    def __init__(self, service, claim):
        self.service, self.claim = service, claim
        default = max(1, _lease_seconds() // 3)
        self.interval = float(getattr(settings, 'QUEUE_HEARTBEAT_SECONDS', default))
        self.stop = threading.Event()
        self.lost = threading.Event()
        self.renewals = 0
        self.thread = None

    def _run(self):
        from django.db import connections
        try:
            while not self.stop.wait(self.interval):
                try:
                    if self.service.renew_lease(self.claim):
                        self.renewals += 1
                    else:
                        self.lost.set()
                        break
                except Exception as exc:
                    logger.warning('Lease heartbeat failed for %s: %s', self.claim.item_id, exc)
        finally:
            connections.close_all()  # this thread's connections only

    def __enter__(self):
        if self.interval > 0:
            self.thread = threading.Thread(target=self._run, daemon=True,
                                           name=f'QueueLease-{str(self.claim.item_id)[:8]}')
            self.thread.start()
        return self

    def __exit__(self, *exc):
        self.stop.set()
        if self.thread is not None:
            self.thread.join(10)
        return False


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
        try:
            att_ids = [uuid.UUID(str(att['id'])) for att in attachments]
        except (ValueError, TypeError, KeyError, AttributeError):
            raise InvalidAttachment('Invalid document reference.')
        attachments = [{'id': str(doc_id)} for doc_id in att_ids]

        with transaction.atomic():
            # Lock the conversation record to assign monotonic sequence atomically
            conv = Conversation.objects.select_for_update().get(id=conversation.id)
            # If idempotency key provided, check for existing
            if idempotency_key:
                existing = QueuedMessage.objects.filter(conversation=conv, idempotency_key=idempotency_key).first()
                if existing:
                    existing_metadata = (existing.user_message.metadata or {}) if existing.user_message else {}
                    existing_extra = {k: v for k, v in existing_metadata.items() if k not in ('sequence_number', 'user_attachments')}
                    requested_extra = {k: v for k, v in extra_user_metadata.items() if v is not None and v != ''}
                    if (existing.content != user_text or existing.attachments != attachments
                            or existing_extra != requested_extra):
                        raise IdempotencyConflict('Idempotency key was already used for a different message.')
                    return existing

            conv.current_sequence_counter += 1
            seq = conv.current_sequence_counter
            conv.save(update_fields=['current_sequence_counter', 'updated_at'])

            # Verify and link only uploaded documents belonging to this visitor & conversation
            owned_docs = []
            resolved_attachments = []
            if attachments:
                owned_docs = list(UploadedDocument.objects.filter(id__in=att_ids, conversation=conv, visitor=conv.visitor,
                    status='active', is_active=True).filter(Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now())))
                if len(owned_docs) != len(att_ids):
                    raise InvalidAttachment('A document is unavailable or does not belong to this conversation.')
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
                        'validation_status': doc.validation_status,
                        'processing_status': doc.processing_status,
                        'created_at': doc.created_at.isoformat(),
                    })

            # Persist user turn message immediately
            user_meta = {'sequence_number': seq}
            if resolved_attachments:
                user_meta['user_attachments'] = resolved_attachments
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

            queued_item = QueuedMessage.objects.create(
                conversation=conv,
                visitor=conv.visitor,
                session=conv.session,
                sequence_number=seq,
                content=user_text,
                attachments=attachments,
                status='queued',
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
        from django.db.models.functions import Now
        return QueuedMessage.objects.filter(
            status='processing',
            lease_expires_at__isnull=False,
            lease_expires_at__lt=Now(),
        ).update(status='queued', worker_id='', lease_token='', lease_expires_at=None, updated_at=Now())

    def claim_and_process_next_conversation(self, worker_id: str = 'worker-default') -> bool:
        """Try ready conversations; the processor acquires the database ownership lock."""
        now = timezone.now()
        candidates = (
            QueuedMessage.objects.filter(
                (Q(status__in=['pending', 'queued']) | Q(status='processing', lease_expires_at__lt=now) | Q(status='processing', lease_expires_at__isnull=True))
                & (Q(next_retry_at__isnull=True) | Q(next_retry_at__lte=now))
            )
            .order_by('created_at', 'sequence_number')
            .values_list('conversation_id', flat=True)[:100]
        )
        for conversation_id in candidates:
            if self.process_conversation_queue(str(conversation_id), worker_id=worker_id):
                return True
        return False

    def trigger_worker_async(self, conversation_id: str):
        """Dispatches sequential processing for a conversation in a separate background thread."""
        def run():
            from django.db import connections
            try:
                self.process_conversation_queue(conversation_id)
            finally:
                connections.close_all()
        thread = threading.Thread(
            target=run,
            daemon=True,
            name=f"QueueWorker-{conversation_id[:8]}"
        )
        thread.start()

    def process_conversation_queue(self, conversation_id: str, worker_id: str = 'inline'):
        """Serialize the entire AI turn, including orchestrator writes, in one DB transaction.

        PostgreSQL row ownership fences all participating DB writes until commit or rollback.
        A disconnected worker cannot commit; external provider execution may still be repeated.
        """
        if getattr(settings, 'QUEUE_EXECUTION_MODE', 'leased') == 'leased':
            return self._process_leased_conversation_queue(conversation_id, worker_id)
        already_atomic = connection.in_atomic_block
        with transaction.atomic():
            query = Conversation.objects
            if connection.vendor == 'postgresql':
                # A stalled or disconnected worker must eventually release its row lock.
                # PostgreSQL rolls back all in-transaction orchestrator writes on timeout.
                if not already_atomic:
                    timeout = max(1, int(getattr(settings, 'QUEUE_DB_IDLE_TIMEOUT_SECONDS', 180)))
                    with connection.cursor() as cursor:
                        cursor.execute("SELECT set_config('idle_in_transaction_session_timeout', %s, true)", [f'{timeout}s'])
                query = query.select_for_update(skip_locked=True)
            else:
                query = query.select_for_update()
            conv = query.filter(id=conversation_id).first()
            if not conv:
                return False
            head = QueuedMessage.objects.filter(
                conversation=conv, status__in=['pending', 'queued', 'processing']
            ).order_by('sequence_number').first()
            now = timezone.now()
            if not head or (head.next_retry_at and head.next_retry_at > now):
                return False
            if head.status == 'processing' and head.lease_expires_at and head.lease_expires_at > now:
                return False
            claim_id = f'{worker_id[:60]}:{uuid.uuid4()}'
            self._process_owned_conversation_queue(conversation_id, worker_id=claim_id)
            return True

    def _process_owned_conversation_queue(self, conversation_id: str, worker_id: str):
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
        if connection.vendor == 'sqlite':
            with connection.cursor() as cursor:
                cursor.execute('PRAGMA busy_timeout = 60000;')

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

                if item.next_retry_at and item.next_retry_at > timezone.now():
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
                    try:
                        self._ensure_attachments_ready(conversation_id, item.attachments)
                    except InvalidAttachment:
                        error_msg = ConversationMessage.objects.create(
                            conversation_id=conversation_id, role='assistant',
                            content='An attached document is unavailable or expired. Please upload it again.',
                            metadata={'sequence_number': item.sequence_number, 'is_error': True,
                                      'queued_id': str(item.id), 'user_message_id': str(item.user_message_id)})
                        item.status = 'failed'
                        item.error_message = 'Attachment unavailable or expired.'
                        item.completed_at = timezone.now()
                        item.assistant_message = error_msg
                        item.save(update_fields=['status', 'error_message', 'completed_at', 'assistant_message', 'updated_at'])
                        continue

                # 4. Process with AI Orchestrator
                conv = Conversation.objects.get(id=conversation_id)
                success = False

                for attempt in range(item.max_retries):
                    try:
                        with transaction.atomic():
                            logger.info(f"Processing turn #{item.sequence_number} for conversation {conv.id} (attempt {attempt + 1})")
                            if item.session_id:
                                from apps.sessions_app.models import VisitorSession
                                if not VisitorSession.objects.filter(
                                    id=item.session_id, visitor_id=item.visitor_id, is_active=True,
                                    ended_at__isnull=True, is_kiosk_cleared=False,
                                ).exists():
                                    raise SessionClosed()
                            # Transitional read-only preflight. The legacy orchestrator still
                            # reads ORM state and the outer queue lock remains authoritative.
                            snapshot = None
                            if item.session_id and item.user_message_id:
                                from apps.ai.turn_contracts import prepare_turn_snapshot
                                snapshot = prepare_turn_snapshot(
                                    session_token=item.session.session_token,
                                    conversation_id=conv.id,
                                    message_id=item.user_message_id,
                                    attachment_ids=tuple(a['id'] for a in item.attachments or ()),
                                )
                            orig_id = (item.user_message.metadata or {}).get('originating_message_id') if item.user_message else None
                            turn_kwargs = {}
                            if orig_id:
                                turn_kwargs['originating_message_id'] = orig_id
                            if snapshot is not None:
                                turn_kwargs['turn_snapshot'] = snapshot
                            ai_turn = ai_orchestrator.process_turn(conv, item.content, **turn_kwargs)

                            # EndSessionView locks this row before closure. Lock it
                            # before completing the turn so either closure wins and
                            # the savepoint rolls back, or this turn commits first.
                            if item.session_id:
                                active_session = VisitorSession.objects.select_for_update().filter(
                                    id=item.session_id, visitor_id=item.visitor_id, is_active=True,
                                    ended_at__isnull=True, is_kiosk_cleared=False,
                                ).first()
                                if active_session is None:
                                    raise SessionClosed()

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
                                success = True  # Error already persisted; do not create a second fallback.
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
                                update_title=True,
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

                            # 7. Commit completed status
                            item.status = 'completed'
                            item.completed_at = timezone.now()
                            item.assistant_message = assistant_msg
                            item.save(update_fields=['status', 'completed_at', 'assistant_message', 'updated_at'])
                            success = True
                            break

                    except StaleAttachment:
                        # Commit-time revalidation (STG-08): do not retry an attachment
                        # that became unavailable; report it like the preflight path.
                        item.refresh_from_db()
                        conv.refresh_from_db()
                        error_msg = ConversationMessage.objects.create(
                            conversation_id=conversation_id, role='assistant',
                            content='An attached document is unavailable or expired. Please upload it again.',
                            metadata={'sequence_number': item.sequence_number, 'is_error': True,
                                      'queued_id': str(item.id), 'user_message_id': str(item.user_message_id)})
                        item.status = 'failed'
                        item.error_message = 'Attachment became unavailable before commit.'
                        item.completed_at = timezone.now()
                        item.assistant_message = error_msg
                        item.save(update_fields=['status', 'error_message', 'completed_at', 'assistant_message', 'updated_at'])
                        success = True
                        break
                    except StaleTurn as stale:
                        item.refresh_from_db()
                        conv.refresh_from_db()
                        item.status = 'cancelled'
                        item.completed_at = timezone.now()
                        item.error_message = f'Turn invalidated before commit: {stale}'
                        item.assistant_message = None
                        item.save(update_fields=['status', 'completed_at', 'error_message', 'assistant_message', 'updated_at'])
                        success = True
                        break
                    except SessionClosed:
                        item.refresh_from_db()
                        conv.refresh_from_db()
                        item.status = 'cancelled'
                        item.completed_at = timezone.now()
                        item.error_message = 'Session closed before completion.'
                        item.assistant_message = None
                        item.save(update_fields=['status', 'completed_at', 'error_message', 'assistant_message', 'updated_at'])
                        success = True
                        break
                    except Exception as e:
                        logger.error(f"Error processing Turn #{item.sequence_number}: {e}")
                        # Savepoint rollback does not restore mutable model instances.
                        item.refresh_from_db()
                        conv.refresh_from_db()
                        item.retry_count += 1
                        item.error_message = str(e)
                        item.save(update_fields=['retry_count', 'error_message', 'updated_at'])
                        if attempt < item.max_retries - 1:
                            time.sleep(min(1.5 ** attempt, 3.0))

                # If failed after all retries
                if not success:
                    if item.session_id:
                        from apps.sessions_app.models import VisitorSession
                        active_session = VisitorSession.objects.select_for_update().filter(
                            id=item.session_id, visitor_id=item.visitor_id, is_active=True,
                            ended_at__isnull=True, is_kiosk_cleared=False,
                        ).first()
                        if active_session is None:
                            item.status = 'cancelled'
                            item.completed_at = timezone.now()
                            item.error_message = 'Session closed before completion.'
                            item.assistant_message = None
                            item.save(update_fields=['status', 'completed_at', 'error_message', 'assistant_message', 'updated_at'])
                            continue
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

    # ------------------------------------------------------------------
    # STG-11/12: renewable leases and fenced commits (QUEUE_EXECUTION_MODE='leased')
    # ------------------------------------------------------------------
    def claim_head(self, conversation_id: str, worker_id: str):
        """Claim the FIFO head in a short transaction using database time.

        Returns a QueueClaim or None. No lock is held after this returns.
        """
        from django.db.models import F, Q
        from django.db.models.functions import Coalesce, Now
        with transaction.atomic():
            conv = Conversation.objects.select_for_update().filter(id=conversation_id).first()
            if conv is None:
                return None
            head = (QueuedMessage.objects.filter(
                        conversation=conv, status__in=['pending', 'queued', 'processing'])
                    .order_by('sequence_number').first())
            if head is None:
                Conversation.objects.filter(id=conversation_id).update(is_processing_turn=False)
                return None
            token = uuid.uuid4().hex
            claimable = (Q(status__in=['pending', 'queued'])
                         | Q(status='processing', lease_expires_at__isnull=True)
                         | Q(status='processing', lease_expires_at__lt=Now()))
            retry_due = Q(next_retry_at__isnull=True) | Q(next_retry_at__lte=Now())
            claimed = QueuedMessage.objects.filter(pk=head.pk).filter(claimable & retry_due).update(
                status='processing', worker_id=worker_id[:100], lease_token=token,
                fencing_generation=F('fencing_generation') + 1, lease_expires_at=_lease_expiry(),
                heartbeat_at=Now(), started_at=Coalesce(F('started_at'), Now()), updated_at=Now())
            if claimed != 1:
                return None
            Conversation.objects.filter(id=conversation_id).update(is_processing_turn=True)
            generation = QueuedMessage.objects.filter(pk=head.pk).values_list('fencing_generation', flat=True).get()
            return QueueClaim(str(head.pk), token, int(generation))

    def renew_lease(self, claim: QueueClaim) -> bool:
        """Extend the lease (database time) only while this claim still owns it."""
        from django.db.models.functions import Now
        return QueuedMessage.objects.filter(
            pk=claim.item_id, lease_token=claim.token, fencing_generation=claim.generation,
            status='processing', lease_expires_at__gt=Now(),
        ).update(lease_expires_at=_lease_expiry(), heartbeat_at=Now()) == 1

    def fence(self, claim: QueueClaim) -> QueuedMessage:
        """Lock the item row and prove current ownership. Call inside the commit
        transaction before ANY authoritative write; raises LeaseLost otherwise."""
        from django.db.models.functions import Now
        item = QueuedMessage.objects.select_for_update().filter(
            pk=claim.item_id, lease_token=claim.token, fencing_generation=claim.generation,
            status='processing', lease_expires_at__gt=Now(),
        ).first()
        if item is None:
            raise LeaseLost(f'Lease for queue item {claim.item_id} is no longer held')
        return item

    def _fenced(self, claim, apply):
        with transaction.atomic():
            item = self.fence(claim)
            return apply(item)

    def _process_leased_conversation_queue(self, conversation_id: str, worker_id: str) -> bool:
        # The database lease is authoritative: claim_head is an atomic conditional
        # update, so at most one claimant (thread or process) owns the head. No
        # in-process mutex is used; it would let a stalled local thread block
        # recovery of its own expired lease.
        processed = False
        try:
            while True:
                claim = self.claim_head(conversation_id, f'{worker_id[:60]}:{uuid.uuid4()}')
                if claim is None:
                    break
                processed = True
                try:
                    self._execute_claim(conversation_id, claim)
                except LeaseLost as lost:
                    # Another worker owns the item now; write nothing and stop.
                    logger.warning(str(lost))
                    break
        finally:
            try:
                if not QueuedMessage.objects.filter(conversation_id=conversation_id, status='processing').exists():
                    safe_db_op(lambda: Conversation.objects.filter(id=conversation_id).update(is_processing_turn=False))
            except Exception:
                pass
        return processed

    def _attachment_failure(self, conversation_id, reason):
        def apply(item):
            error_msg = ConversationMessage.objects.create(
                conversation_id=conversation_id, role='assistant',
                content='An attached document is unavailable or expired. Please upload it again.',
                metadata={'sequence_number': item.sequence_number, 'is_error': True,
                          'queued_id': str(item.id), 'user_message_id': str(item.user_message_id)})
            item.status = 'failed'
            item.error_message = reason
            item.completed_at = timezone.now()
            item.assistant_message = error_msg
            item.lease_expires_at = None
            item.save(update_fields=['status', 'error_message', 'completed_at', 'assistant_message',
                                     'lease_expires_at', 'updated_at'])
        return apply

    @staticmethod
    def _cancel(reason):
        def apply(item):
            item.status = 'cancelled'
            item.completed_at = timezone.now()
            item.error_message = reason
            item.assistant_message = None
            item.lease_expires_at = None
            item.save(update_fields=['status', 'completed_at', 'error_message', 'assistant_message',
                                     'lease_expires_at', 'updated_at'])
        return apply

    def _generate_for_item(self, conv, item, claim, quota_refusal=''):
        """Preflight and provider generation with NO open transaction or lock."""
        from apps.sessions_app.models import VisitorSession
        if item.session_id and not VisitorSession.objects.filter(
                id=item.session_id, visitor_id=item.visitor_id, is_active=True,
                ended_at__isnull=True, is_kiosk_cleared=False).exists():
            raise SessionClosed()
        turn_kwargs = {}
        if item.session_id and item.user_message_id:
            from apps.ai.turn_contracts import prepare_turn_snapshot
            turn_kwargs['turn_snapshot'] = prepare_turn_snapshot(
                session_token=item.session.session_token, conversation_id=conv.id,
                message_id=item.user_message_id,
                attachment_ids=tuple(a['id'] for a in item.attachments or ()))
        orig_id = (item.user_message.metadata or {}).get('originating_message_id') if item.user_message else None
        if orig_id:
            turn_kwargs['originating_message_id'] = orig_id
        with _LeaseHeartbeat(self, claim):
            return ai_orchestrator.generate_staged_turn(conv, item.content, quota_refusal=quota_refusal, **turn_kwargs)

    def _commit_generated(self, conversation_id, claim, generated):
        """One fenced transaction: business state, assistant message and queue state."""
        from apps.sessions_app.models import VisitorSession
        with transaction.atomic():
            item = self.fence(claim)  # item row lock first, then session (EndSessionView order)
            conv = Conversation.objects.get(id=conversation_id)
            ai_turn = ai_orchestrator.persist_generated_turn(generated, conv, telemetry_recorded=True)
            if item.session_id and VisitorSession.objects.select_for_update().filter(
                    id=item.session_id, visitor_id=item.visitor_id, is_active=True,
                    ended_at__isnull=True, is_kiosk_cleared=False).first() is None:
                raise SessionClosed()
            if ai_turn.get('is_error'):
                item.status = 'failed'
                item.error_message = ai_turn.get('error_message', 'AI service unavailable')
                item.completed_at = timezone.now()
                item.assistant_message = ConversationMessage.objects.create(
                    conversation=conv, role='assistant', content=ai_turn.get('reply'),
                    metadata={'sequence_number': item.sequence_number, 'is_error': True, 'can_retry': True,
                              'error_details': item.error_message, 'queued_id': str(item.id)})
                item.lease_expires_at = None
                item.save(update_fields=['status', 'error_message', 'completed_at', 'assistant_message',
                                         'lease_expires_at', 'updated_at'])
                return
            self._complete_item(item, conv, ai_turn)

    def _complete_item(self, item, conv, ai_turn):
        user_msg = item.user_message
        metadata = self._apply_ai_turn_state_and_metadata(
            conv=conv, ai_turn=ai_turn, sequence_number=item.sequence_number,
            extra_metadata={'user_message_id': str(user_msg.id) if user_msg else None,
                            'queued_id': str(item.id)},
            update_title=True)
        existing = None
        if user_msg:
            existing = ConversationMessage.objects.filter(
                conversation=conv, role='assistant', metadata__user_message_id=str(user_msg.id)).first()
        if not existing:
            existing = ConversationMessage.objects.filter(
                conversation=conv, role='assistant', metadata__queued_id=str(item.id)).first()
        if existing:
            existing.content = ai_turn.get('reply', existing.content)
            existing.metadata = metadata
            existing.save(update_fields=['content', 'metadata', 'updated_at'])
            assistant_msg = existing
        else:
            assistant_msg = ConversationMessage.objects.create(
                conversation=conv, role='assistant',
                content=ai_turn.get('reply', 'I have analyzed your requirement. How else can we optimize your operations?'),
                metadata=metadata)
        item.status = 'completed'
        item.completed_at = timezone.now()
        item.assistant_message = assistant_msg
        item.lease_expires_at = None
        item.save(update_fields=['status', 'completed_at', 'assistant_message', 'lease_expires_at', 'updated_at'])

    def _execute_claim(self, conversation_id, claim):
        item = QueuedMessage.objects.get(pk=claim.item_id)
        if item.attachments:
            try:
                self._ensure_attachments_ready(conversation_id, item.attachments)
            except InvalidAttachment:
                self._fenced(claim, self._attachment_failure(conversation_id, 'Attachment unavailable or expired.'))
                return
        conv = Conversation.objects.get(id=conversation_id)
        success = False
        for attempt in range(item.max_retries):
            try:
                logger.info(f"Processing turn #{item.sequence_number} for conversation {conversation_id} "
                            f"(attempt {attempt + 1}, fencing generation {claim.generation})")
                from apps.ai.provider_quota import provider_admission
                with provider_admission(conv, bool(ai_orchestrator.client)) as admission:
                    generated = self._generate_for_item(conv, item, claim, admission.refusal)
                    admission.observe(generated)
                    # Accounting is committed on its own; it survives a failed or fenced commit.
                    ai_orchestrator.record_provider_usage(generated)
                self._commit_generated(conversation_id, claim, generated)
                success = True
                break
            except LeaseLost:
                raise
            except StaleAttachment:
                self._fenced(claim, self._attachment_failure(
                    conversation_id, 'Attachment became unavailable before commit.'))
                return
            except StaleTurn as stale:
                self._fenced(claim, self._cancel(f'Turn invalidated before commit: {stale}'))
                return
            except SessionClosed:
                self._fenced(claim, self._cancel('Session closed before completion.'))
                return
            except Exception as e:
                logger.error(f"Error processing Turn #{item.sequence_number}: {e}")
                def record_retry(locked, error=str(e)):
                    locked.retry_count += 1
                    locked.error_message = error
                    locked.save(update_fields=['retry_count', 'error_message', 'updated_at'])
                    return locked
                item = self._fenced(claim, record_retry)
                conv.refresh_from_db()
                if attempt < item.max_retries - 1:
                    time.sleep(min(1.5 ** attempt, 3.0))
        if success:
            return

        def final_failure(locked):
            from apps.sessions_app.models import VisitorSession
            if locked.session_id and VisitorSession.objects.select_for_update().filter(
                    id=locked.session_id, visitor_id=locked.visitor_id, is_active=True,
                    ended_at__isnull=True, is_kiosk_cleared=False).first() is None:
                return self._cancel('Session closed before completion.')(locked)
            locked.status = 'failed'
            locked.completed_at = timezone.now()
            locked.lease_expires_at = None
            locked.assistant_message = ConversationMessage.objects.create(
                conversation_id=conversation_id, role='assistant',
                content="I encountered a momentary delay with the AI service while processing your request. Please click **Retry** below to regenerate the response.",
                metadata={'sequence_number': locked.sequence_number, 'is_fallback': True, 'is_error': True,
                          'can_retry': True, 'queued_id': str(locked.id), 'quick_replies': []})
            locked.save(update_fields=['status', 'completed_at', 'lease_expires_at', 'assistant_message', 'updated_at'])
        self._fenced(claim, final_failure)

    def _ensure_attachments_ready(self, conversation_id: str, attachments: list):
        """Verifies that uploaded documents are ready before feeding them to Gemini."""
        for att in attachments:
            att_id = att.get('id')
            if not att_id:
                continue
            doc = UploadedDocument.objects.filter(id=att_id, conversation_id=conversation_id).first()
            if doc and doc.processing_status in ('pending', 'processing'):
                # Wait up to 3 seconds for document parsing/validation to finish
                for _ in range(6):
                    time.sleep(0.5)
                    doc.refresh_from_db()
                    if doc.processing_status in ['ready', 'failed']:
                        break
            if (not doc or doc.is_expired or doc.status != 'active' or doc.validation_status != 'valid'
                    or doc.processing_status != 'ready'):
                raise InvalidAttachment('Document unavailable or not ready.')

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
        update_title: bool = False,
    ) -> dict:
        """STG-05: prepare, plan (query-free) and apply metadata, roadmap and title changes."""
        from apps.ai.queue_metadata_planning import (
            apply_queue_metadata_proposal, plan_queue_metadata, prepare_queue_metadata_input)
        inputs = prepare_queue_metadata_input(conv, ai_turn, sequence_number, extra_metadata, update_title)
        return apply_queue_metadata_proposal(plan_queue_metadata(inputs), conv)

    def regenerate_assistant_message(self, conversation: Conversation, target_msg: ConversationMessage):
        if getattr(settings, 'QUEUE_EXECUTION_MODE', 'leased') == 'leased':
            return self._regenerate_leased(conversation, target_msg)
        already_atomic = connection.in_atomic_block
        with transaction.atomic():
            query = Conversation.objects
            if connection.vendor == 'postgresql':
                if not already_atomic:
                    timeout = max(1, int(getattr(settings, 'QUEUE_DB_IDLE_TIMEOUT_SECONDS', 180)))
                    with connection.cursor() as cursor:
                        cursor.execute("SELECT set_config('idle_in_transaction_session_timeout', %s, true)", [f'{timeout}s'])
                query = query.select_for_update(skip_locked=True)
            else:
                query = query.select_for_update()
            locked = query.filter(id=conversation.id).first()
            if not locked:
                return None, 'Conversation is currently busy. Please try again shortly.', 409
            target = ConversationMessage.objects.filter(
                pk=target_msg.pk, conversation=locked, role='assistant', is_active=True,
            ).first()
            if target is None:
                return None, 'Assistant message is unavailable.', 404
            return self._regenerate_owned_message(locked, target)

    def _regenerate_leased(self, conversation: Conversation, target_msg: ConversationMessage):
        """Regenerate with the provider outside any transaction.

        Phase 1 validates in a short transaction; phase 2 generates write-free;
        phase 3 commits only if the target is unchanged (a stale regeneration can
        never overwrite a newer result) and no queued turn is in flight.
        """
        conv_lock = get_conversation_lock(str(conversation.id))
        if not conv_lock.acquire(blocking=True, timeout=60):
            return None, 'Conversation is currently busy. Please try again shortly.', 409
        try:
            with transaction.atomic():
                locked = Conversation.objects.select_for_update().filter(id=conversation.id).first()
                target = ConversationMessage.objects.filter(
                    pk=target_msg.pk, conversation=locked, role='assistant', is_active=True).first() if locked else None
                if target is None:
                    return None, 'Assistant message is unavailable.', 404
                if QueuedMessage.objects.filter(conversation=locked, status__in=['pending', 'queued', 'processing']).exists():
                    return None, 'A response is already being generated in this conversation. Please wait a moment.', 409
                prev_meta = dict(target.metadata or {})
                user_msg = None
                if prev_meta.get('user_message_id'):
                    user_msg = ConversationMessage.objects.filter(
                        id=prev_meta['user_message_id'], conversation=locked, role='user').first()
                if not user_msg:
                    user_msg = (ConversationMessage.objects.filter(
                        conversation=locked, role='user', created_at__lte=target.created_at)
                        .order_by('-created_at').first())
                if not user_msg:
                    return None, 'Cannot regenerate an initial welcome greeting without a preceding user prompt.', 400
                target_version = target.updated_at
                turn_kwargs = {'exclude_message_ids': [target.id]}
                if locked.session_id:
                    from apps.ai.turn_contracts import prepare_turn_snapshot
                    turn_kwargs['turn_snapshot'] = prepare_turn_snapshot(
                        session_token=locked.session.session_token, conversation_id=locked.id,
                        message_id=user_msg.id, regeneration_target_id=target.id)
            from apps.ai.provider_quota import provider_admission
            with provider_admission(locked, bool(ai_orchestrator.client)) as admission:
                try:
                    generated = ai_orchestrator.generate_staged_turn(
                        locked, user_msg.content, quota_refusal=admission.refusal, **turn_kwargs)
                except Exception as exc:
                    logger.error(f"Regenerate failed for message {target_msg.id}: {exc}")
                    return None, f'Unable to regenerate response: {exc}', 503
                admission.observe(generated)
                ai_orchestrator.record_provider_usage(generated)
            try:
                with transaction.atomic():
                    locked = Conversation.objects.select_for_update().get(id=conversation.id)
                    target = ConversationMessage.objects.select_for_update().filter(
                        pk=target_msg.pk, conversation=locked, role='assistant', is_active=True).first()
                    if target is None or target.updated_at != target_version:
                        return None, 'This response changed while regenerating. Please try again.', 409
                    if QueuedMessage.objects.filter(conversation=locked, status__in=['queued', 'processing']).exists():
                        return None, 'A response is already being generated in this conversation. Please wait a moment.', 409
                    ai_turn = ai_orchestrator.persist_generated_turn(generated, locked, telemetry_recorded=True)
                    if not ai_turn or ai_turn.get('is_error'):
                        err_msg = (ai_turn or {}).get('error_message') or 'AI service is temporarily unavailable. Please try again.'
                        return None, err_msg, 503
                    seq_num = prev_meta.get('sequence_number') or (user_msg.metadata or {}).get('sequence_number')
                    new_meta = self._apply_ai_turn_state_and_metadata(
                        conv=locked, ai_turn=ai_turn, sequence_number=seq_num,
                        extra_metadata={
                            'user_message_id': str(user_msg.id),
                            **({'queued_id': prev_meta['queued_id']} if prev_meta.get('queued_id') else {}),
                            'regenerated_at': timezone.now().isoformat(),
                            'regenerate_count': int(prev_meta.get('regenerate_count') or 0) + 1,
                        })
                    new_meta.pop('feedback', None)
                    target.content = ai_turn.get('reply') or target.content
                    target.metadata = new_meta
                    target.save(update_fields=['content', 'metadata', 'updated_at'])
                    return target, None, 200
            except Exception as exc:
                logger.error(f"Regenerate failed for message {target_msg.id}: {exc}")
                return None, f'Unable to regenerate response: {exc}', 503
        finally:
            conv_lock.release()

    def _regenerate_owned_message(self, conversation: Conversation, target_msg: ConversationMessage):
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
            with transaction.atomic():
                safe_db_op(lambda: Conversation.objects.filter(id=conversation.id).update(is_processing_turn=True))
                # STG-10: session-bound regeneration uses the same authorized
                # snapshot, commit-time revalidation and intent attribution as
                # queued turns. Legacy session-less rows keep the old inputs.
                regen_kwargs = {}
                if conversation.session_id:
                    from apps.ai.turn_contracts import prepare_turn_snapshot
                    regen_kwargs['turn_snapshot'] = prepare_turn_snapshot(
                        session_token=conversation.session.session_token,
                        conversation_id=conversation.id,
                        message_id=user_msg.id,
                        regeneration_target_id=target_msg.id,
                    )
                ai_turn = ai_orchestrator.process_turn(
                    conversation,
                    user_msg.content,
                    exclude_message_ids=[target_msg.id],
                    **regen_kwargs,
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
        with transaction.atomic():
            initial = QueuedMessage.objects.filter(id=queued_id).values('conversation_id').first()
            if not initial:
                return False
            Conversation.objects.select_for_update().get(id=initial['conversation_id'])
            item = QueuedMessage.objects.select_for_update().filter(id=queued_id, status='failed').first()
            if not item:
                return False
            item.status = 'queued'
            item.retry_count = 0
            item.error_message = ''
            item.save(update_fields=['status', 'retry_count', 'error_message', 'updated_at'])
        if getattr(settings, 'BACKGROUND_WORKER_MODE', 'inline') == 'inline':
            self.trigger_worker_async(str(item.conversation_id))
        return True


queue_service = ConversationQueueService()
