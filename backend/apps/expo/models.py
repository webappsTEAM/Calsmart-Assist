from django.db import models
from apps.core.models import BaseModel

class ExpoEvent(BaseModel):
    name = models.CharField(max_length=255, default='PSG Alumni Expo 2026')
    slug = models.SlugField(unique=True, default='psg-alumni-expo-2026')
    description = models.TextField(blank=True, default='CALDIM AI Business Consulting & Product Showcase at PSG Alumni Expo')
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    settings = models.JSONField(default=dict, blank=True)

    def __str__(self):
        return self.name

class ExpoEventDay(BaseModel):
    event = models.ForeignKey(ExpoEvent, on_delete=models.CASCADE, related_name='days')
    day_number = models.PositiveSmallIntegerField(default=1) # Day 1 to Day 5
    date = models.DateField(null=True, blank=True)
    theme = models.CharField(max_length=255, blank=True, default='Industrial Automation & Smart Operations')
    is_current = models.BooleanField(default=False)

    class Meta:
        ordering = ['day_number']
        unique_together = ('event', 'day_number')

    def __str__(self):
        return f"{self.event.name} - Day {self.day_number}"

