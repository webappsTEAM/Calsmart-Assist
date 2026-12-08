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
    COMPLETION_STATE_CHOICES = (
        ('active', 'Active'),
        ('completed_anonymous', 'Completed - Anonymous'),
        ('completed_academic', 'Completed - Academic / General'),
        ('completed_business_no_followup', 'Completed - Business No Follow-Up'),
        ('completed_business_verified', 'Completed - Business Contact Captured'),
    )
    FOLLOW_UP_OFFER_CHOICES = (
        ('not_offered', 'Not Offered'),
        ('offered', 'Offered'),
        ('accepted', 'Accepted'),
        ('declined', 'Declined'),
    )
    visitor = models.ForeignKey(Visitor, on_delete=models.CASCADE, related_name='conversations')
    session = models.ForeignKey(VisitorSession, on_delete=models.SET_NULL, null=True, blank=True, related_name='conversations')
    title = models.CharField(max_length=255, default='Business Operations Consultation')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    completion_state = models.CharField(max_length=40, choices=COMPLETION_STATE_CHOICES, default='active')
    follow_up_offer_state = models.CharField(max_length=20, choices=FOLLOW_UP_OFFER_CHOICES, default='not_offered')
    intent_summary = models.CharField(max_length=100, blank=True, default='')
    completed_at = models.DateTimeField(null=True, blank=True)
    topic_summary = models.TextField(blank=True, default='')
    # Product-specific chat scope. Set once at creation and never changed for a
    # conversation that has messages; null means a general consultation.
    product = models.ForeignKey('products.Product', on_delete=models.PROTECT, null=True, blank=True,
                                related_name='scoped_conversations')
    
    # FIFO Queue and Serialization Tracking
    current_sequence_counter = models.PositiveIntegerField(default=0)
    is_processing_turn = models.BooleanField(default=False)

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


class QueuedMessage(BaseModel):
    STATUS_CHOICES = (
        ('pending', 'Pending in Queue'),
        ('queued', 'Queued'),
        ('processing', 'Processing with AI'),
        ('completed', 'Completed'),
        ('failed', 'Processing Failed'),
        ('dead_letter', 'Dead-Lettered'),
        ('cancelled', 'Cancelled'),
    )
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='queued_messages')
    visitor = models.ForeignKey(Visitor, on_delete=models.CASCADE, related_name='queued_messages')
    session = models.ForeignKey(VisitorSession, on_delete=models.SET_NULL, null=True, blank=True, related_name='queued_messages')
    
    sequence_number = models.PositiveIntegerField(db_index=True)
    content = models.TextField()
    attachments = models.JSONField(default=list, blank=True)
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='queued', db_index=True)
    retry_count = models.PositiveSmallIntegerField(default=0)
    max_retries = models.PositiveSmallIntegerField(default=3)
    worker_id = models.CharField(max_length=100, blank=True, default='', db_index=True)
    lease_expires_at = models.DateTimeField(null=True, blank=True, db_index=True)
    next_retry_at = models.DateTimeField(null=True, blank=True, db_index=True)
    # STG-11/12: durable ownership token, monotonically increasing fencing
    # generation and independently committed heartbeat (database time).
    lease_token = models.CharField(max_length=64, blank=True, default='', db_index=True)
    fencing_generation = models.PositiveBigIntegerField(default=0)
    heartbeat_at = models.DateTimeField(null=True, blank=True)
    dead_lettered_at = models.DateTimeField(null=True, blank=True)
    
    # Linked conversation messages
    user_message = models.ForeignKey(ConversationMessage, on_delete=models.SET_NULL, null=True, blank=True, related_name='queued_origin')
    assistant_message = models.ForeignKey(ConversationMessage, on_delete=models.SET_NULL, null=True, blank=True, related_name='queued_result')
    
    # Timing & Failure tracking
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True, default='')
    
    # Idempotency
    idempotency_key = models.CharField(max_length=128, blank=True, default='', db_index=True)

    class Meta:
        ordering = ['sequence_number', 'created_at']
        unique_together = ('conversation', 'sequence_number')

    def __str__(self):
        return f"Queue #{self.sequence_number} [{self.status}] conv={self.conversation_id}: {self.content[:30]}..."


