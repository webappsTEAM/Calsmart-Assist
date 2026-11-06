import re
from django.db import models
from apps.core.models import BaseModel

class Visitor(BaseModel):
    full_name = models.CharField(max_length=255)
    company_name = models.CharField(max_length=255)
    industry = models.CharField(max_length=150)
    designation = models.CharField(max_length=150)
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
    visitor = models.ForeignKey(Visitor, on_delete=models.CASCADE, related_name='identities')
    identity_type = models.CharField(max_length=20, choices=IDENTITY_TYPES)
    identity_value = models.CharField(max_length=255, db_index=True)
    is_verified = models.BooleanField(default=False)
    verified_at = models.DateTimeField(null=True, blank=True)
    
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
        ('marketing', 'Future Promotional & Product Update Consent'),
    )
    visitor = models.ForeignKey(Visitor, on_delete=models.CASCADE, related_name='consents')
    consent_type = models.CharField(max_length=50, choices=CONSENT_TYPES)
    is_granted = models.BooleanField(default=False)
    policy_version = models.CharField(max_length=20, default='v1.0')
    granted_at = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(blank=True, null=True)

    class Meta:
        unique_together = ('visitor', 'consent_type')

    def __str__(self):
        return f"{self.visitor.full_name} - {self.consent_type}: {self.is_granted}"

