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

