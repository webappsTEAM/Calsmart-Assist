import re
from django.db import models
from apps.core.models import BaseModel

class Visitor(BaseModel):
    VISITOR_MODE_CHOICES = (
        ('anonymous', 'Anonymous Session'),
        ('registered', 'Registered Contact'),
    )
    VISITOR_CATEGORY_CHOICES = (
        ('general_visitor', 'General Visitor'),
        ('student_academic', 'Student / Academic'),
        ('business_prospect', 'Business Prospect'),
        ('returning_business', 'Returning Business Visitor'),
    )
    EMAIL_VERIFICATION_STATUS_CHOICES = (
        ('NOT_PROVIDED', 'Not Provided'),
        ('PENDING_VERIFICATION', 'Pending Verification'),
        ('VERIFIED', 'Verified'),
        ('INVALID', 'Invalid'),
    )

    full_name = models.CharField(max_length=255, blank=True, default='Expo Visitor')
    company_name = models.CharField(max_length=255, blank=True, default='')
    industry = models.CharField(max_length=150, blank=True, default='')
    designation = models.CharField(max_length=150, blank=True, default='')
    company_size = models.CharField(max_length=100, blank=True, default='')
    operational_scale = models.CharField(max_length=150, blank=True, default='')
    preferred_contact_method = models.CharField(max_length=30, blank=True, default='email')
    visitor_mode = models.CharField(max_length=20, choices=VISITOR_MODE_CHOICES, default='registered')
    visitor_category = models.CharField(max_length=30, choices=VISITOR_CATEGORY_CHOICES, default='general_visitor')
    business_intent = models.CharField(max_length=50, blank=True, default='UNCLEAR_INTENT')
    email_verification_status = models.CharField(
        max_length=30,
        choices=EMAIL_VERIFICATION_STATUS_CHOICES,
        default='NOT_PROVIDED',
    )
    email_verified_at = models.DateTimeField(null=True, blank=True)
    business_interest = models.TextField(blank=True, default='')
    is_anonymized = models.BooleanField(default=False)
    anonymized_at = models.DateTimeField(null=True, blank=True)
    retention_expires_at = models.DateTimeField(null=True, blank=True)
    last_seen_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True, default='')

    def __str__(self):
        return f"{self.full_name} ({self.company_name})"

    @property
    def is_authenticated(self):
        return True

    @property
    def is_anonymous(self):
        return False

    @property
    def primary_mobile(self):
        ident = self.identities.filter(identity_type='mobile', is_verified=True).first()
        if not ident:
            ident = self.identities.filter(identity_type='mobile').first()
        return ident.identity_value if ident else ''

    @property
    def primary_email(self):
        ident = self.identities.filter(identity_type='email', is_verified=True).first()
        if not ident:
            ident = self.identities.filter(identity_type='email').first()
        return ident.identity_value if ident else ''

class VisitorIdentity(BaseModel):
    IDENTITY_TYPES = (
        ('mobile', 'Mobile Phone'),
        ('email', 'Email Address'),
    )
    VALIDATION_STATUS_CHOICES = (
        ('NOT_PROVIDED', 'Not Provided'),
        ('PENDING_VERIFICATION', 'Pending Verification'),
        ('VERIFIED', 'Verified'),
        ('INVALID', 'Invalid'),
    )
    visitor = models.ForeignKey(Visitor, on_delete=models.CASCADE, related_name='identities')
    identity_type = models.CharField(max_length=20, choices=IDENTITY_TYPES)
    identity_value = models.CharField(max_length=255, db_index=True)
    is_verified = models.BooleanField(default=False)
    verified_at = models.DateTimeField(null=True, blank=True)
    validation_status = models.CharField(
        max_length=30,
        choices=VALIDATION_STATUS_CHOICES,
        default='PENDING_VERIFICATION',
    )
    mx_valid = models.BooleanField(null=True, blank=True)
    is_disposable = models.BooleanField(default=False)
    is_catch_all_risk = models.BooleanField(default=False)
    suggested_email = models.CharField(max_length=255, blank=True, default='')
    validation_reason = models.TextField(blank=True, default='')
    
    # OTP verification fields (Hashed storage)
    otp_code = models.CharField(max_length=128, blank=True, null=True)
    otp_expires_at = models.DateTimeField(null=True, blank=True)
    otp_attempts = models.PositiveSmallIntegerField(default=0)
    last_otp_sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=['identity_type', 'identity_value']),
        ]

    def __str__(self):
        return f"{self.identity_type}:{self.identity_value} (verified={self.is_verified})"

class VisitorConsent(BaseModel):
    CONSENT_TYPES = (
        ('data_storage', 'Data Storage & Conversation Continuity Consent'),
        ('email_summary', 'Consultation Email & Proposal Delivery Consent'),
        ('followup_contact', 'Business Follow-Up Contact Consent'),
        ('marketing', 'Future Promotional & Product Update Consent'),
        ('privacy_notice', 'DPDP Privacy Notice Acknowledgement'),
    )
    visitor = models.ForeignKey(Visitor, on_delete=models.CASCADE, related_name='consents')
    consent_type = models.CharField(max_length=50, choices=CONSENT_TYPES)
    purpose = models.CharField(max_length=255, blank=True, default='')
    is_granted = models.BooleanField(default=False)
    policy_version = models.CharField(max_length=20, default='v1.0')
    granted_at = models.DateTimeField(auto_now_add=True)
    withdrawn_at = models.DateTimeField(null=True, blank=True)
    consent_source = models.CharField(max_length=60, blank=True, default='consultation_ui')
    ip_address = models.GenericIPAddressField(blank=True, null=True)

    class Meta:
        unique_together = ('visitor', 'consent_type')

    def __str__(self):
        return f"{self.visitor.full_name} - {self.consent_type}: {self.is_granted}"


class VisitorConsentEvent(BaseModel):
    """Immutable audit trail of every consent grant or withdrawal."""
    visitor = models.ForeignKey(Visitor, on_delete=models.CASCADE, related_name='consent_events')
    consent_type = models.CharField(max_length=50, choices=VisitorConsent.CONSENT_TYPES)
    purpose = models.CharField(max_length=255, blank=True, default='')
    is_granted = models.BooleanField()
    policy_version = models.CharField(max_length=20, default='v1.0')
    consent_source = models.CharField(max_length=60, blank=True, default='consultation_ui')
    ip_address = models.GenericIPAddressField(blank=True, null=True)
    event_timestamp = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['-event_timestamp', '-created_at']

    def __str__(self):
        action = 'GRANTED' if self.is_granted else 'WITHDRAWN'
        return f"{self.visitor_id} [{self.consent_type}] {action} ({self.policy_version})"


class PrivacyErasureRequest(BaseModel):
    STATUS_CHOICES = (
        ('requested', 'Requested'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    )
    visitor = models.ForeignKey(Visitor, on_delete=models.CASCADE, related_name='erasure_requests')
    requested_by = models.CharField(max_length=100, default='visitor')
    reason = models.TextField(blank=True, default='')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='requested', db_index=True)
    summary = models.JSONField(default=dict, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"ErasureRequest {self.id} ({self.status})"

