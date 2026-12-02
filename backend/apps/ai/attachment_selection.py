"""Shared, read-only eligibility for consultation attachments."""
from django.db.models import Q
from django.utils import timezone
from apps.uploads.models import UploadedDocument


def eligible_conversation_documents(conversation):
    """Select active, validated and ready documents owned by this visitor."""
    return UploadedDocument.objects.filter(
        conversation_id=conversation.id, visitor_id=conversation.visitor_id,
        is_active=True, status='active', validation_status='valid', processing_status='ready',
    ).filter(Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now())).order_by('created_at', 'id')
