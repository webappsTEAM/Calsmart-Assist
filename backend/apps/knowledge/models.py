from django.db import models
from apps.core.models import BaseModel

class KnowledgeDocument(BaseModel):
    STATUS_CHOICES = (
        ('draft', 'Draft (Pending Verification)'),
        ('pending_approval', 'Pending Approval'),
        ('approved', 'Approved by Solution Lead'),
        ('published', 'Published (Active for RAG & AI Grounding)'),
        ('archived', 'Archived'),
    )
    SOURCE_TYPES = (
        ('txt', 'Text File / Notes'),
        ('pdf', 'Product Brochure PDF'),
        ('docx', 'Internal Specification DOCX'),
        ('xlsx', 'Pricing & Matrix XLSX'),
        ('pptx', 'Capability Deck PPTX'),
        ('website', 'Official Website Scrape'),
    )

    product = models.ForeignKey(
        'products.Product',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='knowledge_documents'
    )
    title = models.CharField(max_length=255)
    source_type = models.CharField(max_length=20, choices=SOURCE_TYPES, default='txt')
    file = models.FileField(upload_to='knowledge_docs/', blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    raw_text = models.TextField(blank=True, default='')
    uploaded_by = models.CharField(max_length=150, blank=True, default='Admin')
    approved_by = models.CharField(max_length=150, blank=True, default='')
    version = models.PositiveIntegerField(default=1)
    submitted_by = models.CharField(max_length=150, blank=True, default='')
    reviewed_by = models.CharField(max_length=150, blank=True, default='')
    review_notes = models.TextField(blank=True, default='')
    published_at = models.DateTimeField(null=True, blank=True)
    archived_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.title} [{self.source_type}] ({self.status})"


class KnowledgeRevision(BaseModel):
    document = models.ForeignKey(KnowledgeDocument, on_delete=models.CASCADE, related_name='revisions')
    version = models.PositiveIntegerField(default=1)
    action = models.CharField(max_length=40)
    actor = models.CharField(max_length=150)
    from_status = models.CharField(max_length=30, blank=True, default='')
    to_status = models.CharField(max_length=30)
    notes = models.TextField(blank=True, default='')
    content_checksum = models.CharField(max_length=64, blank=True, default='')

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.document.title} v{self.version}: {self.action}"

class KnowledgeChunk(BaseModel):
    document = models.ForeignKey(KnowledgeDocument, on_delete=models.CASCADE, related_name='chunks')
    chunk_index = models.PositiveIntegerField(default=0)
    chunk_text = models.TextField()
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['document', 'chunk_index']

    def __str__(self):
        return f"Chunk {self.chunk_index} for {self.document.title}"

