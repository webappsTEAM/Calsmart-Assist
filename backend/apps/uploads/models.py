import os
from datetime import timedelta
from django.db import models
from django.utils import timezone
from apps.core.models import BaseModel
from apps.visitors.models import Visitor
from apps.sessions_app.models import VisitorSession
from apps.conversations.models import Conversation


class RetentionPolicyConfig(BaseModel):
    policy_version = models.PositiveIntegerField(default=1)
    retention_hours = models.PositiveIntegerField(default=120)
    allow_manual_deletion = models.BooleanField(default=True)
    auto_cleanup_enabled = models.BooleanField(default=True)
    cleanup_max_retries = models.PositiveSmallIntegerField(default=5)
    cleanup_retry_delay_minutes = models.PositiveSmallIntegerField(default=15)
    max_file_size_mb = models.PositiveSmallIntegerField(default=25)
    allowed_extensions = models.JSONField(default=list, blank=True)
    notice_text = models.TextField(
        default='Your uploaded documents are temporarily stored for five days and will be automatically deleted after the retention period.'
    )
    updated_by = models.CharField(max_length=150, default='system')

    class Meta:
        ordering = ['-created_at']

    @property
    def retention_days(self) -> int:
        return max(1, round(self.retention_hours / 24))

    def __str__(self):
        return f"RetentionPolicy v{self.policy_version} ({self.retention_hours}h)"

class MobileUploadSession(BaseModel):
    STATUS_CHOICES = (
        ('created', 'QR Code Displayed / Waiting for Scan'),
        ('connected', 'Mobile Device Connected'),
        ('uploading', 'Uploading Files'),
        ('completed', 'Upload Completed'),
        ('expired', 'Session Expired'),
        ('revoked', 'Session Revoked'),
    )

    visitor = models.ForeignKey(Visitor, on_delete=models.CASCADE, related_name='upload_sessions')
    visitor_session = models.ForeignKey(VisitorSession, on_delete=models.CASCADE, related_name='upload_sessions')
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='upload_sessions')
    token_hash = models.CharField(max_length=64, db_index=True)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='created')
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)
    connected_at = models.DateTimeField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['-created_at']

    @property
    def is_active(self):
        if self.status in ['revoked', 'expired']:
            return False
        if timezone.now() > self.expires_at:
            return False
        return True

    def revoke(self):
        self.status = 'revoked'
        self.revoked_at = timezone.now()
        self.save(update_fields=['status', 'revoked_at', 'updated_at'])

    def __str__(self):
        return f"UploadSession {self.id} ({self.status}) for {self.visitor.full_name}"


class UploadedDocument(BaseModel):
    VALIDATION_CHOICES = (
        ('validating', 'Validating File Signature & Safety'),
        ('valid', 'Validated & Secure'),
        ('rejected', 'Validation Failed'),
    )

    PROCESSING_CHOICES = (
        ('pending', 'Pending Text Extraction'),
        ('processing', 'Extracting Content'),
        ('ready', 'Ready for AI Analysis'),
        ('failed', 'Processing Failed'),
    )

    upload_session = models.ForeignKey(
        MobileUploadSession, 
        null=True, 
        blank=True, 
        on_delete=models.SET_NULL, 
        related_name='documents'
    )
    visitor = models.ForeignKey(Visitor, on_delete=models.CASCADE, related_name='uploaded_documents')
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='uploaded_documents')
    message = models.ForeignKey(
        'conversations.ConversationMessage',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='attachments'
    )
    original_filename = models.CharField(max_length=255)
    file = models.FileField(upload_to='visitor_uploads/%Y/%m/%d/')
    file_type = models.CharField(max_length=120)
    file_extension = models.CharField(max_length=20)
    file_size = models.PositiveIntegerField(help_text="File size in bytes")
    checksum = models.CharField(max_length=64, db_index=True)
    validation_status = models.CharField(max_length=30, choices=VALIDATION_CHOICES, default='validating')
    processing_status = models.CharField(max_length=30, choices=PROCESSING_CHOICES, default='pending')
    extracted_text = models.TextField(blank=True, default='')
    text_summary = models.TextField(blank=True, default='')
    error_message = models.TextField(blank=True, default='')
    processed_at = models.DateTimeField(null=True, blank=True)

    # E02 Temporary document lifecycle fields
    DOCUMENT_STATUS_CHOICES = (
        ('active', 'Active'),
        ('expired', 'Expired'),
        ('deleting', 'Deleting'),
        ('deleted', 'Deleted'),
        ('deletion_failed', 'Deletion Failed'),
    )
    storage_key = models.CharField(max_length=500, blank=True, default='')
    storage_type = models.CharField(max_length=30, default='local_private')
    uploaded_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True, db_index=True)
    status = models.CharField(max_length=30, choices=DOCUMENT_STATUS_CHOICES, default='active', db_index=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    deletion_attempts = models.PositiveSmallIntegerField(default=0)
    last_deletion_error = models.TextField(blank=True, default='')
    retention_policy_version = models.PositiveIntegerField(default=1)
    derived_artifacts = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ['created_at']

    @property
    def is_expired(self) -> bool:
        if self.status in ('expired', 'deleting', 'deleted') or not self.is_active:
            return True
        if self.expires_at and timezone.now() >= self.expires_at:
            return True
        return False

    @property
    def remaining_seconds(self) -> int:
        if not self.expires_at or self.is_expired:
            return 0
        return max(0, int((self.expires_at - timezone.now()).total_seconds()))

    @property
    def is_image(self) -> bool:
        """Indicates whether this document is an image supporting multimodal visual inspection."""
        return self.file_extension.lower() in ['.png', '.jpg', '.jpeg', '.webp']

    @property
    def normalized_mime_type(self) -> str:
        """Returns standard image/document MIME type recognized by Gemini vision pipeline."""
        ext = self.file_extension.lower()
        if ext == '.png':
            return 'image/png'
        elif ext in ['.jpg', '.jpeg']:
            return 'image/jpeg'
        elif ext == '.webp':
            return 'image/webp'
        elif ext == '.pdf':
            return 'application/pdf'
        return self.file_type or 'application/octet-stream'

    @property
    def file_size_formatted(self) -> str:
        size = self.file_size or 0
        if size >= 1024 * 1024:
            return f"{round(size / (1024 * 1024), 1)} MB"
        return f"{max(1, round(size / 1024))} KB"

    def __str__(self):
        return f"{self.original_filename} ({self.processing_status})"

