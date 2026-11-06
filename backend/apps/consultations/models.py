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

    # Persistent structured ConsultationContext fields
    business_domain = models.CharField(max_length=100, blank=True, default='')
    primary_problem = models.TextField(blank=True, default='')
    user_requirements = models.JSONField(default=list, blank=True)
    identified_constraints = models.JSONField(default=list, blank=True)
    proposed_solution = models.TextField(blank=True, default='')
    functional_modules = models.JSONField(default=list, blank=True)
    selected_product = models.CharField(max_length=150, blank=True, default='')
    selected_visualization = models.CharField(max_length=100, blank=True, default='')
    generated_visualizations = models.JSONField(default=list, blank=True)
    active_roadmap_phase = models.IntegerField(null=True, blank=True)
    unresolved_questions = models.JSONField(default=list, blank=True)
    conversation_summary = models.TextField(blank=True, default='')

    def to_context_dict(self) -> dict:
        return {
            'conversation_id': str(self.conversation.id),
            'industry': self.discovered_industry or (self.conversation.visitor.industry if self.conversation and self.conversation.visitor else ''),
            'business_domain': self.business_domain,
            'primary_problem': self.primary_problem or self.core_pain_point,
            'user_requirements': self.user_requirements,
            'identified_constraints': self.identified_constraints,
            'proposed_solution': self.proposed_solution,
            'functional_modules': self.functional_modules,
            'selected_product': self.selected_product,
            'selected_visualization': self.selected_visualization,
            'generated_visualizations': self.generated_visualizations,
            'implementation_roadmap': self.implementation_roadmap,
            'active_roadmap_phase': self.active_roadmap_phase,
            'unresolved_questions': self.unresolved_questions or self.pending_questions,
            'conversation_summary': self.conversation_summary,
            'last_updated': self.updated_at.isoformat() if self.updated_at else None,
        }

    def __str__(self):
        return f"State for Conv {self.conversation.id} ({self.current_phase})"

