from django.db import models
from apps.core.models import BaseModel
from apps.visitors.models import Visitor
from apps.conversations.models import Conversation

class BusinessProfile(BaseModel):
    visitor = models.ForeignKey(Visitor, on_delete=models.CASCADE, related_name='business_profiles')
    company_details = models.TextField(blank=True, default='')
    primary_workflow = models.TextField(blank=True, default='')
    scale = models.CharField(max_length=150, blank=True, default='') # e.g. 50 machines, 300 employees, 2 factories
    current_systems = models.JSONField(default=list, blank=True) # ERP, Excel, manual paper, Tally
    constraints = models.JSONField(default=list, blank=True) # budget, on-premise, security

    def __str__(self):
        return f"Profile for {self.visitor.company_name}"

class PainPoint(BaseModel):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='pain_points')
    description = models.TextField()
    severity = models.CharField(max_length=50, default='medium') # low, medium, high, critical
    frequency = models.CharField(max_length=50, blank=True, default='daily')
    business_impact = models.TextField(blank=True, default='')

    def __str__(self):
        return f"Pain Point: {self.description[:40]}..."

class DiagnosticFinding(BaseModel):
    FINDING_TYPES = (
        ('fact', 'Confirmed Fact'),
        ('hypothesis', 'Likely Root-Cause Hypothesis'),
        ('unknown', 'Missing / Unverified Information'),
        ('pain_point', 'Operational Pain Point'),
    )
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='findings')
    finding_type = models.CharField(max_length=30, choices=FINDING_TYPES)
    title = models.CharField(max_length=255)
    description = models.TextField()
    confidence = models.FloatField(default=0.85)
    evidence = models.JSONField(default=list, blank=True)

    def __str__(self):
        return f"[{self.finding_type}] {self.title}"

class ConsultationState(BaseModel):
    PHASE_CHOICES = (
        ('discovery', 'Business Discovery'),
        ('diagnosis', 'Root-Cause Diagnosis'),
        ('recommendation', 'CALDIM Solution Matching'),
        ('proposal_ready', 'Proposal & Action Plan Ready'),
    )
    conversation = models.OneToOneField(Conversation, on_delete=models.CASCADE, related_name='consultation_state')
    current_phase = models.CharField(max_length=30, choices=PHASE_CHOICES, default='discovery')
    discovered_industry = models.CharField(max_length=150, blank=True, default='')
    current_focus = models.CharField(max_length=255, blank=True, default='')
    known_so_far = models.TextField(blank=True, default='')
    still_to_clarify = models.TextField(blank=True, default='')
    product_fit_status = models.CharField(max_length=50, blank=True, default='pending') # pending, evaluating, fit_found, no_fit
    product_fit_title = models.CharField(max_length=150, blank=True, default='Pending discovery')
    product_fit_message = models.TextField(blank=True, default='No product recommendation until requirements are clear.')
    core_pain_point = models.TextField(blank=True, default='')
    root_cause = models.TextField(blank=True, default='')
    facts = models.JSONField(default=list, blank=True)
    hypotheses = models.JSONField(default=list, blank=True)
    unknowns = models.JSONField(default=list, blank=True)
    pending_questions = models.JSONField(default=list, blank=True)
    implementation_roadmap = models.JSONField(default=list, blank=True)

    def __str__(self):
        return f"State for Conv {self.conversation.id} ({self.current_phase})"

