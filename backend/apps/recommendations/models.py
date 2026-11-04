from django.db import models
from apps.core.models import BaseModel
from apps.conversations.models import Conversation
from apps.products.models import Product

class ProductRecommendation(BaseModel):
    FIT_CHOICES = (
        ('direct_fit', 'Direct Fit (Matches Verified Features)'),
        ('fit_with_customization', 'Fit with Customization / Phased Extension'),
        ('partial_fit', 'Partial Fit (Addresses Subset of Problems)'),
        ('future_planned', 'Future / Roadmap Capability'),
        ('no_appropriate_fit', 'No Appropriate CALDIM Fit'),
    )
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='recommendations')
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True, blank=True, related_name='recommendation_records')
    product_name = models.CharField(max_length=255)
    fit_classification = models.CharField(max_length=40, choices=FIT_CHOICES, default='direct_fit')
    rationale = models.TextField()
    evidence_points = models.JSONField(default=list, blank=True)
    gaps = models.JSONField(default=list, blank=True)
    requires_staff_review = models.BooleanField(default=False)
    confidence_score = models.FloatField(default=0.90)

    def __str__(self):
        return f"{self.product_name} - {self.fit_classification} (Conv: {self.conversation.id})"

class ExternalSolution(BaseModel):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='external_solutions')
    name = models.CharField(max_length=255)
    description = models.TextField()
    source_url = models.URLField(blank=True, null=True)
    source_date = models.CharField(max_length=50, blank=True, default='')
    estimated_cost_range = models.CharField(max_length=150, blank=True, default='')
    tradeoffs = models.JSONField(default=list, blank=True)

    def __str__(self):
        return self.name

class SolutionComparison(BaseModel):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='comparisons')
    traditional_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0.0)
    caldim_solution_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0.0)
    annual_savings = models.DecimalField(max_digits=12, decimal_places=2, default=0.0)
    estimated_roi_months = models.PositiveSmallIntegerField(default=6)
    tco_breakdown = models.JSONField(default=dict, blank=True) # setup, licensing, hosting, integration, support, training
    assumptions = models.JSONField(default=list, blank=True)

    def __str__(self):
        return f"Comparison for Conv {self.conversation.id}: Savings ₹{self.annual_savings}"

