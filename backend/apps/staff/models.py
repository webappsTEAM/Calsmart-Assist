from django.db import models
from django.utils import timezone
from django.contrib.auth.models import User
from apps.core.models import BaseModel
from apps.visitors.models import Visitor

class StaffAssignment(BaseModel):
    ROLE_CHOICES = (
        ('admin', 'Exhibition Administrator'),
        ('manager', 'Solutions Manager'),
        ('sales', 'Business Development Executive'),
    )
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='staff_profile')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='sales')
    phone = models.CharField(max_length=20, blank=True, default='')

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} ({self.role})"

class FollowUpTask(BaseModel):
    PRIORITY_CHOICES = (
        ('high', 'High Priority'),
        ('medium', 'Medium Priority'),
        ('low', 'Low Priority'),
    )
    STATUS_CHOICES = (
        ('new', 'New'),
        ('qualified', 'Qualified'),
        ('discovery', 'Discovery'),
        ('solution_proposed', 'Solution Proposed'),
        ('demo_requested', 'Demo Requested'),
        ('proposal_sent', 'Proposal Sent'),
        ('negotiation', 'Negotiation'),
        ('won', 'Won'),
        ('lost', 'Lost'),
    )
    visitor = models.ForeignKey(Visitor, on_delete=models.CASCADE, related_name='follow_up_tasks')
    assigned_to = models.ForeignKey(StaffAssignment, on_delete=models.SET_NULL, null=True, blank=True, related_name='tasks')
    assigned_staff_name = models.CharField(max_length=150, blank=True, default='')
    task_type = models.CharField(max_length=50, default='technical_discussion')
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='medium')
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='new')
    lead_source = models.CharField(max_length=50, default='Consultation')
    due_date = models.DateField(null=True, blank=True)
    next_follow_up_date = models.DateField(null=True, blank=True)
    loss_reason = models.TextField(blank=True, default='')
    notes = models.TextField(blank=True, default='')

    def __str__(self):
        return f"Lead for {self.visitor.full_name}: {self.status} [{self.priority}]"


class SystemNotification(BaseModel):
    CATEGORY_CHOICES = (
        ('email_failure', 'Email Failure'),
        ('api_threshold', 'API Threshold Warning'),
        ('high_priority_lead', 'High Priority Lead'),
        ('queue_failure', 'Queue Backlog'),
        ('provider_outage', 'Provider Outage'),
        ('system_error', 'System Error'),
    )
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES, default='system_error')
    title = models.CharField(max_length=255)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    related_resource_type = models.CharField(max_length=50, blank=True, default='')
    related_resource_id = models.CharField(max_length=100, blank=True, default='')

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.category}] {self.title} (read={self.is_read})"


class EmailTemplate(BaseModel):
    name = models.CharField(max_length=150, unique=True)
    category = models.CharField(max_length=50, default='general')
    subject = models.CharField(max_length=255)
    body_html = models.TextField()
    body_text = models.TextField(blank=True, default='')
    variables = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True)
    version = models.PositiveSmallIntegerField(default=1)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f"{self.name} (v{self.version})"


class ExportAuditLog(BaseModel):
    report_type = models.CharField(max_length=50) # visitors, conversations, leads, api, emails
    export_format = models.CharField(max_length=20, default='csv') # csv, json, pdf
    generated_by = models.CharField(max_length=150, default='Administrator')
    record_count = models.IntegerField(default=0)
    filter_applied = models.JSONField(default=dict, blank=True)
    file_name = models.CharField(max_length=255)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.report_type} ({self.export_format}) - {self.record_count} records"


class KioskConfig(BaseModel):
    kiosk_identifier = models.CharField(max_length=100, default='KIOSK-HALL-1-A', unique=True)
    brand_name = models.CharField(max_length=120, default='CAL SmartAssist')
    support_email = models.EmailField(default='support@caldimengg.in')
    idle_timeout_seconds = models.IntegerField(default=60)
    idle_countdown_seconds = models.IntegerField(default=15)
    session_reset_seconds = models.IntegerField(default=120)
    auto_cleanup_visitor = models.BooleanField(default=True)
    qr_upload_enabled = models.BooleanField(default=True)
    active_gemini_model = models.CharField(max_length=100, default='gemini-3.5-flash-lite')
    max_upload_size_mb = models.IntegerField(default=25)
    image_analysis_enabled = models.BooleanField(default=True)
    multimodal_vision_enabled = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.kiosk_identifier} (Idle: {self.idle_timeout_seconds}s)"


class StaffSession(BaseModel):
    staff_assignment = models.ForeignKey(StaffAssignment, on_delete=models.CASCADE, related_name='sessions')
    token_hash = models.CharField(max_length=64, unique=True, db_index=True)
    expires_at = models.DateTimeField(db_index=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    last_used_at = models.DateTimeField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['-created_at']

    @property
    def is_valid(self) -> bool:
        if self.revoked_at is not None or not self.is_active:
            return False
        return timezone.now() < self.expires_at

    def revoke(self):
        self.revoked_at = timezone.now()
        self.is_active = False
        self.save(update_fields=['revoked_at', 'is_active', 'updated_at'])

    def __str__(self):
        return f"StaffSession({self.staff_assignment.user.username}, active={self.is_valid})"


class QueueWorkerHeartbeat(BaseModel):
    worker_id = models.CharField(max_length=100, unique=True)
    last_seen_at = models.DateTimeField(auto_now=True, db_index=True)
    pid = models.IntegerField(default=0)
    status = models.CharField(max_length=30, default='idle')
    notes = models.CharField(max_length=255, blank=True, default='')

    class Meta:
        ordering = ['-last_seen_at']

    def __str__(self):
        return f"{self.worker_id} [{self.status}]"


class ApiLimitConfig(BaseModel):
    PROVIDER_CHOICES = (
        ('gemini', 'Google Gemini AI'),
        ('smtp', 'Zoho SMTP Email'),
        ('otp', 'SMS/Email OTP Service'),
        ('global', 'Global Platform API'),
    )
    provider = models.CharField(max_length=50, choices=PROVIDER_CHOICES, default='global', unique=True)
    total_quota = models.IntegerField(default=100000)
    used_requests = models.IntegerField(default=0)
    token_quota = models.IntegerField(default=1000000)
    used_tokens = models.IntegerField(default=0)
    warning_threshold_pct = models.IntegerField(default=75)
    critical_threshold_pct = models.IntegerField(default=90)
    per_visitor_limit = models.IntegerField(default=50)
    per_session_limit = models.IntegerField(default=25)
    daily_budget_usd = models.DecimalField(max_digits=8, decimal_places=2, default=50.00)
    alerts_enabled = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.provider} Quota: {self.used_requests}/{self.total_quota} ({self.usage_pct}%)"

    @property
    def remaining_requests(self):
        return max(0, self.total_quota - self.used_requests)

    @property
    def usage_pct(self):
        if self.total_quota <= 0:
            return 0
        return min(100, round((self.used_requests / self.total_quota) * 100))


class ApiUsageLog(BaseModel):
    provider = models.CharField(max_length=50, default='gemini')
    model_or_service = models.CharField(max_length=100, default='gemini-3.5-flash-lite')
    endpoint = models.CharField(max_length=255, blank=True, default='')
    status_code = models.IntegerField(default=200)
    latency_ms = models.FloatField(default=240.0)
    tokens_consumed = models.IntegerField(default=0)
    prompt_tokens = models.IntegerField(default=0)
    completion_tokens = models.IntegerField(default=0)
    is_error = models.BooleanField(default=False)
    error_message = models.TextField(blank=True, default='')
    is_rate_limited = models.BooleanField(default=False)
    expo_day_number = models.PositiveSmallIntegerField(default=1)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.provider}] {self.model_or_service} ({self.status_code}) - {self.latency_ms}ms"


class AiQuotaReservation(BaseModel):
    """Admission ledger for provider-backed AI generations (one row per generation attempt).

    Reserved atomically under the Gemini ApiLimitConfig row lock before any
    provider call. Only a reservation that provably made no provider call is
    released; uncertain outcomes keep counting (never refunded).
    """
    STATUS_CHOICES = (
        ('reserved', 'Reserved'),
        ('settled', 'Settled'),
        ('uncertain', 'Outcome uncertain'),
        ('released', 'Released (no provider call)'),
    )
    request_key = models.CharField(max_length=100, unique=True)
    visitor_id = models.UUIDField(db_index=True)
    session_id = models.UUIDField(null=True, blank=True, db_index=True)
    conversation_id = models.UUIDField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='reserved', db_index=True)

    class Meta:
        ordering = ['-created_at']


