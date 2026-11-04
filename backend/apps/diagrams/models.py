from django.db import models
from apps.core.models import BaseModel
from apps.conversations.models import Conversation

class GeneratedDiagram(BaseModel):
    DIAGRAM_TYPES = (
        ('flowchart', 'Workflow Flowchart'),
        ('architecture', 'Solution Architecture'),
        ('process', 'Process Optimization Diagram'),
        ('timeline', 'Implementation Roadmap'),
        ('comparison', 'Solution Comparison Tree'),
    )
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='diagrams')
    diagram_type = models.CharField(max_length=30, choices=DIAGRAM_TYPES, default='flowchart')
    title = models.CharField(max_length=255)
    specification = models.JSONField(default=dict) # nodes, edges, summary
    is_validated = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.title} [{self.diagram_type}] (Conv: {self.conversation.id})"

