import uuid
from django.db import models

class BaseModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        abstract = True
        ordering = ['-created_at']

class ActivityAuditLog(BaseModel):
    actor_type = models.CharField(max_length=50, default='system') # visitor, staff, system, ai
    actor_id = models.CharField(max_length=100, blank=True, null=True)
    action = models.CharField(max_length=100) # otp_request, otp_verify, login, consultation_start, email_sent, export
    resource_type = models.CharField(max_length=100, blank=True, null=True)
    resource_id = models.CharField(max_length=100, blank=True, null=True)
    details = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(blank=True, null=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.actor_type}] {self.action} on {self.resource_type}:{self.resource_id}"

