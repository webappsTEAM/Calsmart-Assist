from django.db import models
from apps.core.models import BaseModel
from apps.visitors.models import Visitor
from apps.sessions_app.models import VisitorSession

class Conversation(BaseModel):
    STATUS_CHOICES = (
        ('active', 'Active'),
        ('completed', 'Completed'),
        ('archived', 'Archived'),
    )
    visitor = models.ForeignKey(Visitor, on_delete=models.CASCADE, related_name='conversations')
    session = models.ForeignKey(VisitorSession, on_delete=models.SET_NULL, null=True, blank=True, related_name='conversations')
    title = models.CharField(max_length=255, default='Business Operations Consultation')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    topic_summary = models.TextField(blank=True, default='')

    def __str__(self):
        return f"{self.title} - {self.visitor.full_name} ({self.created_at.strftime('%Y-%m-%d')})"

class ConversationMessage(BaseModel):
    ROLE_CHOICES = (
        ('user', 'User'),
        ('assistant', 'Assistant'),
        ('system', 'System'),
    )
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='messages')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    content = models.TextField()
    metadata = models.JSONField(default=dict, blank=True)
    token_count = models.IntegerField(default=0)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"[{self.role}] {self.content[:40]}..."

