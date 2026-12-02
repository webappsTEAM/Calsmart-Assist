from django.db import models


class VoiceQuota(models.Model):
    # A single locked row serializes reservations across workers and windows.
    name = models.CharField(max_length=32, primary_key=True)
    counters = models.JSONField(default=dict)


class VoiceReservation(models.Model):
    request_id = models.UUIDField(primary_key=True)
    session_id = models.UUIDField()
    kind = models.CharField(max_length=8)
    units = models.PositiveIntegerField()
    fingerprint = models.CharField(max_length=64, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

