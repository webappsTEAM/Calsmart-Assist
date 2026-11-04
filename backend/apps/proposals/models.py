import uuid
from django.db import models
from apps.core.models import BaseModel
from apps.conversations.models import Conversation
from apps.visitors.models import Visitor

class GeneratedProposal(BaseModel):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='proposals')
    visitor = models.ForeignKey(Visitor, on_delete=models.CASCADE, related_name='proposals')
    title = models.CharField(max_length=255, default='CALDIM Digital Transformation & Solution Proposal')
    version = models.PositiveSmallIntegerField(default=1)
    executive_summary = models.TextField()
    business_problem = models.TextField()
    proposed_solution = models.TextField()
    caldim_fit_summary = models.TextField()
    implementation_timeline_weeks = models.PositiveSmallIntegerField(default=6)
    estimated_tco = models.CharField(max_length=255, blank=True, default='')
    estimated_roi = models.CharField(max_length=255, blank=True, default='')
    access_token = models.UUIDField(default=uuid.uuid4, unique=True, db_index=True)
    pdf_file = models.FileField(upload_to='proposals/', blank=True, null=True)

    def __str__(self):
        return f"{self.title} for {self.visitor.full_name} ({self.created_at.strftime('%Y-%m-%d')})"

