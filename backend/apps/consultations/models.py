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


class IntentClassificationRecord(BaseModel):
    INTENT_CATEGORIES = (
        ('BUSINESS_ENQUIRY', 'Business Enquiry'),
        ('PRODUCT_EXPLORATION', 'Product Exploration'),
        ('PARTNERSHIP_ENQUIRY', 'Partnership Enquiry'),
        ('PRICING_OR_PROPOSAL_ENQUIRY', 'Pricing or Proposal Enquiry'),
        ('DEMO_REQUEST', 'Demo Request'),
        ('ACADEMIC_ENQUIRY', 'Academic Enquiry'),
        ('STUDENT_LEARNING', 'Student Learning'),
        ('GENERAL_EXPLORATION', 'General Exploration'),
        ('CAREER_OR_INTERNSHIP_ENQUIRY', 'Career or Internship Enquiry'),
        ('UNCLEAR_INTENT', 'Unclear Intent'),
    )
    VISITOR_ROLE_CHOICES = (
        ('BUSINESS_OWNER', 'Business Owner / Executive'),
        ('OPERATIONS_LEADER', 'Operations / Plant Manager'),
        ('IT_TECHNICAL', 'IT / Engineering Lead'),
        ('PROCUREMENT', 'Procurement / Supply Chain'),
        ('PARTNER', 'Partner / Integrator'),
        ('ACADEMIC_FACULTY', 'Faculty / Researcher'),
        ('STUDENT', 'Student / Learner'),
        ('JOB_SEEKER', 'Job / Internship Seeker'),
        ('GENERAL_VISITOR', 'General Expo Visitor'),
        ('UNKNOWN', 'Unknown'),
    )
    CONFIDENCE_BANDS = (
        ('LOW', 'Low'),
        ('MEDIUM', 'Medium'),
        ('HIGH', 'High'),
    )
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='intent_records')
    visitor = models.ForeignKey(Visitor, on_delete=models.CASCADE, related_name='intent_records')
    message_id = models.CharField(max_length=64, blank=True, default='')
    topic_intent = models.CharField(max_length=60, blank=True, default='general_knowledge')
    visitor_intent = models.CharField(max_length=50, choices=INTENT_CATEGORIES, default='UNCLEAR_INTENT')
    secondary_intent = models.CharField(max_length=50, blank=True, default='')
    visitor_role_hypothesis = models.CharField(max_length=40, choices=VISITOR_ROLE_CHOICES, default='UNKNOWN')
    confidence_score = models.FloatField(default=0.0)
    confidence_band = models.CharField(max_length=15, choices=CONFIDENCE_BANDS, default='LOW')
    supporting_evidence = models.JSONField(default=list, blank=True)
    business_relevance_score = models.FloatField(default=0.0)
    recommended_next_action = models.CharField(max_length=100, default='answer_and_clarify')
    needs_clarification = models.BooleanField(default=False)
    clarification_question = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.visitor_intent} ({self.confidence_score:.2f}) [{self.confidence_band}]"


class ExtractedBusinessField(BaseModel):
    """
    Append-on-correction provenanced extraction store.
    Preserves historical versions via version/is_current/superseded_by when visitors correct captured facts.
    """
    PROVENANCE_CHOICES = (
        ('CONFIRMED', 'Confirmed by Visitor'),
        ('INFERRED', 'Inferred by AI'),
        ('UNKNOWN', 'Unknown'),
        ('DECLINED', 'Declined by Visitor'),
    )
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='extracted_fields')
    visitor = models.ForeignKey(Visitor, on_delete=models.CASCADE, related_name='extracted_fields')
    field_name = models.CharField(max_length=100, db_index=True)
    field_value = models.TextField(blank=True, default='')
    provenance = models.CharField(max_length=20, choices=PROVENANCE_CHOICES, default='UNKNOWN')
    confidence = models.FloatField(default=0.0)
    verified_status = models.CharField(max_length=30, default='unverified')
    evidence_excerpt = models.TextField(blank=True, default='')
    source_message_id = models.CharField(max_length=64, blank=True, default='')
    version = models.PositiveIntegerField(default=1)
    is_current = models.BooleanField(default=True, db_index=True)
    superseded_by = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='superseded_fields',
    )

    class Meta:
        ordering = ['field_name', '-version']
        indexes = [
            models.Index(fields=['conversation', 'field_name', 'is_current']),
        ]

    def __str__(self):
        return f"{self.field_name} v{self.version}={self.field_value[:30]} [{self.provenance}] (current={self.is_current})"

