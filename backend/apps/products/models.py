from django.db import models
from apps.core.models import BaseModel

class Product(BaseModel):
    STATUS_CHOICES = (
        ('draft', 'Draft (Internal Review)'),
        ('approved', 'Approved for Exhibition & AI Matching'),
        ('archived', 'Archived'),
    )
    MATURITY_CHOICES = (
        ('ga', 'General Availability (Production Ready)'),
        ('beta', 'Beta / Pilot Deployment'),
        ('planned', 'Planned / Roadmap Capability'),
    )

    name = models.CharField(max_length=255, unique=True)
    slug = models.SlugField(max_length=255, unique=True)
    category = models.CharField(max_length=150, default='Enterprise Operations')
    tagline = models.CharField(max_length=255, blank=True, default='')
    description = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='approved')
    maturity = models.CharField(max_length=20, choices=MATURITY_CHOICES, default='ga')
    industries = models.JSONField(default=list, blank=True)
    supported_problems = models.JSONField(default=list, blank=True)
    client_references = models.JSONField(default=list, blank=True)
    website_url = models.URLField(blank=True, null=True)
    demo_url = models.URLField(blank=True, null=True)
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['display_order', 'name']

    def __str__(self):
        return f"{self.name} ({self.status})"

class ProductCapability(BaseModel):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='capabilities')
    name = models.CharField(max_length=255)
    description = models.TextField()
    is_verified = models.BooleanField(default=True)
    limitations = models.TextField(blank=True, default='')
    source_reference = models.CharField(max_length=255, blank=True, default='Official CALDIM Documentation')

    def __str__(self):
        return f"{self.product.name} - {self.name}"

class CapabilityEvidence(BaseModel):
    """DATA-01 evidence: one exact passage of a product document supporting a capability.

    Prepared records are proposals only. A capability becomes eligible for product
    chat and recommendations only after an administrator approves its evidence,
    and only while the passage still appears verbatim in the same unchanged,
    approved or published document of the same product.
    """
    STATUS_CHOICES = (
        ('proposed', 'Proposed (awaiting administrator review)'),
        ('approved', 'Approved by administrator'),
        ('rejected', 'Rejected by administrator'),
    )
    capability = models.ForeignKey(ProductCapability, on_delete=models.CASCADE, related_name='evidence')
    document = models.ForeignKey('knowledge.KnowledgeDocument', on_delete=models.PROTECT, related_name='capability_evidence')
    section = models.CharField(max_length=255, blank=True, default='')
    excerpt = models.TextField()
    limitations = models.TextField(blank=True, default='')
    document_checksum = models.CharField(max_length=64)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='proposed')
    prepared_by = models.CharField(max_length=150, blank=True, default='')
    reviewed_by = models.CharField(max_length=150, blank=True, default='')
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_notes = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['capability__product__display_order', 'capability__name', 'created_at']

    def __str__(self):
        return f"{self.capability} <- {self.document_id} ({self.status})"


class ProductDocumentApplicability(BaseModel):
    """Explicit, administrator-approved use of a shared document for another product."""
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='shared_documents')
    document = models.ForeignKey('knowledge.KnowledgeDocument', on_delete=models.CASCADE, related_name='product_applicability')
    approved_by = models.CharField(max_length=150)
    approved_at = models.DateTimeField()
    notes = models.TextField(blank=True, default='')

    class Meta:
        constraints = [models.UniqueConstraint(fields=['product', 'document'], name='unique_product_document_applicability')]


class ProductMedia(BaseModel):
    MEDIA_TYPES = (
        ('image', 'Screenshot / Graphic'),
        ('video', 'Product Demonstration Video'),
        ('demo', 'Interactive Walkthrough'),
        ('brochure', 'Approved Brochure PDF'),
    )
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='media')
    media_type = models.CharField(max_length=20, choices=MEDIA_TYPES, default='image')
    title = models.CharField(max_length=255)
    url = models.CharField(max_length=500)
    thumbnail_url = models.CharField(max_length=500, blank=True, default='')
    is_approved = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.product.name} [{self.media_type}] {self.title}"

