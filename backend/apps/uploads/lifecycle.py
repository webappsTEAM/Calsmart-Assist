import os
import logging
from datetime import timedelta
from typing import Dict, Any
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.core.models import ActivityAuditLog
from apps.staff.models import SystemNotification
from apps.uploads.models import RetentionPolicyConfig, UploadedDocument

logger = logging.getLogger(__name__)


DEFAULT_ALLOWED_EXTENSIONS = [
    '.pdf', '.docx', '.xlsx', '.pptx', '.csv', '.txt', '.png', '.jpg', '.jpeg', '.webp',
]


def get_effective_retention_policy() -> RetentionPolicyConfig:
    """Returns the latest active retention policy config, defaulting to 120 hours (5 days)."""
    policy = RetentionPolicyConfig.objects.filter(is_active=True).order_by('-policy_version', '-created_at').first()
    if not policy:
        policy = RetentionPolicyConfig.objects.create(
            policy_version=1,
            retention_hours=120,
            allow_manual_deletion=True,
            auto_cleanup_enabled=True,
            cleanup_max_retries=5,
            cleanup_retry_delay_minutes=15,
            max_file_size_mb=25,
            allowed_extensions=list(DEFAULT_ALLOWED_EXTENSIONS),
            notice_text='Your uploaded documents are temporarily stored for five days and will be automatically deleted after the retention period.',
            updated_by='system_default',
        )
    elif not policy.allowed_extensions:
        policy.allowed_extensions = list(DEFAULT_ALLOWED_EXTENSIONS)
        policy.save(update_fields=['allowed_extensions', 'updated_at'])
    return policy


def compute_upload_expiry(uploaded_at, policy: RetentionPolicyConfig):
    base_ts = uploaded_at or timezone.now()
    return base_ts + timedelta(hours=int(policy.retention_hours or 120))


def serialize_retention_policy(policy: RetentionPolicyConfig) -> Dict[str, Any]:
    hours = int(policy.retention_hours or 120)
    days = round(hours / 24, 1) if hours % 24 else hours // 24
    return {
        'policy_version': policy.policy_version,
        'retention_hours': hours,
        'retention_days': days,
        'allow_manual_deletion': policy.allow_manual_deletion,
        'auto_cleanup_enabled': bool(policy.auto_cleanup_enabled),
        'cleanup_max_retries': int(policy.cleanup_max_retries or 5),
        'cleanup_retry_delay_minutes': int(policy.cleanup_retry_delay_minutes or 15),
        'max_file_size_mb': int(policy.max_file_size_mb or 25),
        'max_upload_size_mb': int(policy.max_file_size_mb or 25),
        'allowed_extensions': list(policy.allowed_extensions or DEFAULT_ALLOWED_EXTENSIONS),
        'notice_text': policy.notice_text,
        'updated_by': policy.updated_by,
        'updated_at': policy.updated_at.isoformat() if policy.updated_at else None,
    }


def delete_document_and_artifacts(doc: UploadedDocument, actor: str = 'system_cleanup', soft_fail: bool = False) -> bool:
    """
    Physically removes the uploaded file and any tracked derived artifacts, updating lifecycle state cleanly.
    Audit metadata omits filename and extracted document content (E02 privacy requirement).
    """
    now = timezone.now()
    errors = []

    doc.status = 'deleting'
    doc.deletion_attempts = (doc.deletion_attempts or 0) + 1
    doc.save(update_fields=['status', 'deletion_attempts', 'updated_at'])

    # 1. Remove primary stored file
    if doc.file:
        try:
            file_path = None
            try:
                file_path = doc.file.path
            except Exception:
                file_path = None
            try:
                doc.file.close()
            except Exception:
                pass
            doc.file.delete(save=False)
            if file_path and os.path.isfile(file_path):
                os.remove(file_path)
        except Exception as exc:
            errors.append(f"Primary file delete error: {exc}")

    # 2. Remove derived temporary artifacts (thumbnails, cached extracts, etc.)
    for art_path in list(doc.derived_artifacts or []):
        try:
            if isinstance(art_path, str) and art_path and os.path.isfile(art_path):
                os.remove(art_path)
        except Exception as exc:
            errors.append(f"Artifact cleanup error: {exc}")

    if errors:
        err_msg = "; ".join(errors)[:500]
        doc.status = 'deletion_failed'
        doc.is_active = False
        doc.last_deletion_error = err_msg
        doc.save(update_fields=['status', 'is_active', 'last_deletion_error', 'updated_at'])
        if doc.deletion_attempts >= 3:
            SystemNotification.objects.create(
                category='system_error',
                title='Temporary Document Cleanup Repeated Failure',
                message=f"Document {doc.id} failed physical cleanup {doc.deletion_attempts} times.",
                related_resource_type='UploadedDocument',
                related_resource_id=str(doc.id),
            )
        return False

    # Older queue/message snapshots could contain copies of extracted document text.
    from apps.conversations.models import ConversationMessage, QueuedMessage
    doc_id = str(doc.id)
    def scrub(entries):
        changed = False
        result = []
        for entry in entries if isinstance(entries, list) else []:
            if isinstance(entry, dict) and str(entry.get('id')) == doc_id:
                entry = dict(entry)
                for key in ('extracted_text', 'text_summary', 'summary'):
                    if key in entry:
                        entry.pop(key)
                        changed = True
                if entry.get('status') != 'deleted':
                    entry['status'] = 'deleted'
                    changed = True
            result.append(entry)
        return result, changed
    try:
        for message in ConversationMessage.objects.filter(conversation_id=doc.conversation_id).iterator():
            metadata = dict(message.metadata or {})
            if isinstance(metadata.get('user_attachments'), list):
                metadata['user_attachments'], changed = scrub(metadata['user_attachments'])
                if changed:
                    message.metadata = metadata
                    message.save(update_fields=['metadata', 'updated_at'])
        for item in QueuedMessage.objects.filter(conversation_id=doc.conversation_id).iterator():
            attachments, changed = scrub(item.attachments)
            if changed:
                item.attachments = attachments
                item.save(update_fields=['attachments', 'updated_at'])
    except Exception:
        logger.exception('Failed to scrub document derivatives for %s', doc.id)
        doc.status = 'deletion_failed'
        doc.is_active = False
        doc.last_deletion_error = 'Failed to scrub stored attachment derivatives.'
        doc.save(update_fields=['status', 'is_active', 'last_deletion_error', 'updated_at'])
        return False

    doc.status = 'deleted'
    doc.is_active = False
    doc.deleted_at = now
    doc.extracted_text = ''
    doc.text_summary = '[Deleted per temporary retention policy]'
    doc.derived_artifacts = []
    doc.last_deletion_error = ''
    doc.save(update_fields=[
        'status', 'is_active', 'deleted_at', 'extracted_text',
        'text_summary', 'derived_artifacts', 'last_deletion_error', 'updated_at',
    ])

    ActivityAuditLog.objects.create(
        actor_type='system' if actor == 'system_cleanup' else 'visitor',
        actor_id=actor,
        action='temporary_document_deleted',
        resource_type='UploadedDocument',
        resource_id=str(doc.id),
        details={
            'policy_version': doc.retention_policy_version,
            'storage_type': doc.storage_type,
            'attempts': doc.deletion_attempts,
        },
    )
    return True


def cleanup_expired_visitor_documents(batch_size: int = 50) -> Dict[str, int]:
    """
    Idempotent scheduled cleanup of expired visitor UploadedDocument rows.
    Uses atomic claim updates so concurrent workers cannot double-process the same record.
    Staff KnowledgeDocument records are in an entirely separate model and never touched.
    """
    now = timezone.now()
    stats = {'claimed': 0, 'deleted': 0, 'failed': 0}

    policy = get_effective_retention_policy()
    max_retries = max(1, int(policy.cleanup_max_retries or 5))
    retry_delay_cutoff = now - timedelta(minutes=int(policy.cleanup_retry_delay_minutes or 15))

    candidate_ids = list(
        UploadedDocument.objects.filter(
            Q(expires_at__lte=now) & (
                Q(status__in=['active', 'expired']) |
                Q(status='deletion_failed', deletion_attempts__lt=max_retries, updated_at__lte=retry_delay_cutoff) |
                # A worker that stopped mid-deletion leaves 'deleting'; recover it after the retry delay.
                Q(status='deleting', updated_at__lte=retry_delay_cutoff)
            )
        ).order_by('expires_at')[:batch_size].values_list('id', flat=True)
    )

    for doc_id in candidate_ids:
        with transaction.atomic():
            claimed = UploadedDocument.objects.filter(
                Q(status__in=['active', 'expired', 'deletion_failed']) |
                Q(status='deleting', updated_at__lte=retry_delay_cutoff),
                id=doc_id,
            ).update(status='deleting', updated_at=now)
        if not claimed:
            continue
        stats['claimed'] += 1
        doc = UploadedDocument.objects.filter(id=doc_id).first()
        if not doc:
            continue
        if delete_document_and_artifacts(doc, actor='system_cleanup', soft_fail=False):
            stats['deleted'] += 1
        else:
            stats['failed'] += 1

    return stats
