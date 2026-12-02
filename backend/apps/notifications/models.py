from django.db import models
from apps.core.models import BaseModel
from apps.visitors.models import Visitor
from apps.proposals.models import GeneratedProposal

class EmailNotification(BaseModel):
    STATUS_CHOICES = (
        ('queued', 'Queued'),
        ('sending', 'Sending'),
        ('sent', 'Sent Successfully'),
        ('failed', 'Delivery Failed'),
    )
    EMAIL_DELIVERY_STATUS_CHOICES = (
        ('not_sent', 'Not Sent'),
        ('queued', 'Queued'),
        ('accepted_by_provider', 'Accepted by Provider'),
        ('delivered', 'Delivered'),
        ('bounced', 'Bounced'),
        ('failed', 'Failed'),
    )
    visitor = models.ForeignKey(Visitor, on_delete=models.CASCADE, related_name='emails')
    proposal = models.ForeignKey(GeneratedProposal, on_delete=models.SET_NULL, null=True, blank=True, related_name='emails')
    email_type = models.CharField(max_length=50, default='consultation_summary')
    template_key = models.CharField(max_length=50, blank=True, default='general')
    recipient_email = models.EmailField()
    subject = models.CharField(max_length=255)
    body_text = models.TextField()
    body_html = models.TextField(blank=True, default='')
    idempotency_key = models.CharField(max_length=100, unique=True, db_index=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='queued')
    email_delivery_status = models.CharField(
        max_length=30,
        choices=EMAIL_DELIVERY_STATUS_CHOICES,
        default='queued',
    )
    consent_verified_at = models.DateTimeField(null=True, blank=True)
    failure_reason = models.TextField(blank=True, default='')
    sent_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.email_type} to {self.recipient_email} [{self.status}]"

class EmailDeliveryAttempt(BaseModel):
    notification = models.ForeignKey(EmailNotification, on_delete=models.CASCADE, related_name='delivery_attempts')
    attempt_number = models.PositiveSmallIntegerField(default=1)
    status = models.CharField(max_length=20) # success, failed
    provider_response = models.TextField(blank=True, default='')
    error_message = models.TextField(blank=True, default='')

    def __str__(self):
        return f"Attempt {self.attempt_number} for {self.notification.id} - {self.status}"


class ConsultationReportConfig(BaseModel):
    auto_reports_enabled = models.BooleanField(default=True)
    report_title = models.CharField(max_length=150, default='Business Consultation Report')
    company_branding = models.CharField(max_length=150, default='CALDIM IntelliSolve AI')
    logo_url = models.CharField(max_length=500, blank=True, default='')
    company_website = models.URLField(default='https://caldimproducts.com/')
    support_contact = models.CharField(max_length=255, default='support@caldimengg.in')
    pdf_footer_text = models.TextField(
        default=(
            'Confidential — Prepared exclusively for the consultation participant. '
            'AI-generated insights and recommendations are advisory and must be reviewed with CALDIM engineering prior to implementation.'
        )
    )
    section_visibility = models.JSONField(default=dict, blank=True)
    ai_report_config = models.JSONField(default=dict, blank=True)
    report_retention_days = models.PositiveIntegerField(default=30)
    updated_by = models.CharField(max_length=150, default='system')

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.company_branding} — {self.report_title}"


class TranscriptEmailJob(BaseModel):
    STATUS_CHOICES = (
        ('queued', 'Queued'),
        ('processing', 'Processing'),
        ('accepted_by_provider', 'Accepted by Provider'),
        ('sent', 'Sent'),
        ('retry_scheduled', 'Retry Scheduled'),
        ('failed', 'Failed'),
        ('bounced', 'Bounced'),
        ('cancelled', 'Cancelled'),
    )
    REPORT_GEN_STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('generating', 'Generating'),
        ('generated', 'Generated'),
        ('fallback_generated', 'Fallback Generated'),
        ('skipped_empty', 'Skipped Empty Conversation'),
        ('failed', 'Generation Failed'),
    )
    session = models.OneToOneField(
        'sessions_app.VisitorSession',
        on_delete=models.CASCADE,
        related_name='transcript_job',
    )
    visitor = models.ForeignKey(Visitor, on_delete=models.CASCADE, related_name='transcript_jobs')
    conversation = models.ForeignKey(
        'conversations.Conversation',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='transcript_jobs',
    )
    notification = models.ForeignKey(
        EmailNotification,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='transcript_jobs',
    )
    job_type = models.CharField(max_length=40, default='consultation_transcript')
    consultation_reference = models.CharField(max_length=64, blank=True, default='', db_index=True)
    recipient_email = models.EmailField()
    idempotency_key = models.CharField(max_length=120, unique=True, db_index=True)
    consent_verified_at = models.DateTimeField()
    consent_policy_version = models.CharField(max_length=30, default='v1.0_expo_2026')
    report_generation_status = models.CharField(
        max_length=30,
        choices=REPORT_GEN_STATUS_CHOICES,
        default='pending',
        db_index=True,
    )
    report_error = models.TextField(blank=True, default='')
    structured_report_json = models.JSONField(default=dict, blank=True)
    report_expires_at = models.DateTimeField(null=True, blank=True, db_index=True)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='queued', db_index=True)
    attempt_count = models.PositiveSmallIntegerField(default=0)
    max_attempts = models.PositiveSmallIntegerField(default=4)
    next_attempt_at = models.DateTimeField(null=True, blank=True, db_index=True)
    worker_id = models.CharField(max_length=100, blank=True, default='')
    worker_claimed_at = models.DateTimeField(null=True, blank=True)
    provider_message_id = models.CharField(max_length=255, blank=True, default='')
    last_error = models.TextField(blank=True, default='')
    pdf_file = models.FileField(upload_to='transcript_reports/%Y/%m/%d/', blank=True, null=True)
    has_pending_ai_turns = models.BooleanField(default=False)
    sent_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"TranscriptEmailJob({self.id}, session={self.session_id}, status={self.status})"

