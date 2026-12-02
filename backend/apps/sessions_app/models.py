import uuid
from django.db import models
from apps.core.models import BaseModel
from apps.visitors.models import Visitor
from apps.expo.models import ExpoEvent, ExpoEventDay

class VisitorSession(BaseModel):
    visitor = models.ForeignKey(Visitor, on_delete=models.CASCADE, related_name='sessions')
    expo_event = models.ForeignKey(ExpoEvent, on_delete=models.SET_NULL, null=True, blank=True, related_name='sessions')
    expo_day = models.ForeignKey(ExpoEventDay, on_delete=models.SET_NULL, null=True, blank=True, related_name='sessions')
    access_mode = models.CharField(max_length=20, default='walk_in', blank=True)
    session_token = models.UUIDField(default=uuid.uuid4, unique=True, db_index=True)
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    is_kiosk_cleared = models.BooleanField(default=False)
    ip_address = models.GenericIPAddressField(blank=True, null=True)
    report_consent_granted = models.BooleanField(default=False)
    report_consent_at = models.DateTimeField(null=True, blank=True)
    report_consent_version = models.CharField(max_length=30, blank=True, default='')
    closure_reason = models.CharField(max_length=40, blank=True, default='')

    def __str__(self):
        day_str = f"Day {self.expo_day.day_number}" if self.expo_day else "General"
        return f"Session {self.session_token} ({self.visitor.full_name} - {day_str})"

