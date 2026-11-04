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

