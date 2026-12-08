from django.db import models
from apps.core.models import BaseModel


class VoiceQuota(models.Model):
    # A single locked row serializes reservations across workers and windows.
    name = models.CharField(max_length=32, primary_key=True)
    counters = models.JSONField(default=dict)


class VoiceReservation(models.Model):
    request_id = models.UUIDField(primary_key=True)
    session_id = models.UUIDField()
    kind = models.CharField(max_length=8)
    units = models.PositiveIntegerField()
    fingerprint = models.CharField(max_length=64, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)



class SpeechVocabularyTerm(BaseModel):
    """Administrator-managed speech spelling and correction configuration.

    Product names themselves come from the published catalog; a 'product' row only adds
    aliases to one and is ignored while no published product has that name.
    """
    KIND_CHOICES = (('company', 'Company name'), ('product', 'Product name'), ('term', 'Business term'))

    canonical = models.CharField(max_length=80)
    kind = models.CharField(max_length=10, choices=KIND_CHOICES, default='term')
    # Approved pronunciations and abbreviations: always rewritten to the canonical spelling.
    aliases = models.JSONField(default=list, blank=True)
    # Common mis-hearings that are also ordinary words: rewritten only with context.
    alternatives = models.JSONField(default=list, blank=True)
    # Words showing the ordinary meaning was intended; the transcript is then left alone.
    ordinary_cues = models.JSONField(default=list, blank=True)
    # Optional: published product a business term belongs to.
    product_name = models.CharField(max_length=255, blank=True, default='')
    language = models.CharField(max_length=8, default='any')
    enabled = models.BooleanField(default=True)

    class Meta:
        ordering = ['kind', 'canonical']
        constraints = [models.UniqueConstraint(fields=['canonical', 'language'], name='unique_speech_term_language')]

    def __str__(self):
        return f'{self.canonical} ({self.kind}, {self.language})'
