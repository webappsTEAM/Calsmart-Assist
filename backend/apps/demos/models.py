from django.db import models
from apps.core.models import BaseModel
from apps.conversations.models import Conversation
from apps.visitors.models import Visitor
from apps.products.models import Product

class DemoRequest(BaseModel):
    STATUS_CHOICES = (
        ('pending', 'Pending Scheduling'),
        ('scheduled', 'Demo Scheduled'),
        ('completed', 'Demonstration Completed'),
        ('cancelled', 'Cancelled'),
    )
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='demo_requests')
    visitor = models.ForeignKey(Visitor, on_delete=models.CASCADE, related_name='demo_requests')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='demo_requests')
    preferred_time = models.CharField(max_length=150, blank=True, default='')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    notes = models.TextField(blank=True, default='')

    def __str__(self):
        return f"Demo: {self.product.name} for {self.visitor.full_name} ({self.status})"

