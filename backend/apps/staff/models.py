from django.db import models
from django.contrib.auth.models import User
from apps.core.models import BaseModel
from apps.visitors.models import Visitor

class StaffAssignment(BaseModel):
    ROLE_CHOICES = (
        ('admin', 'Exhibition Administrator'),
        ('manager', 'Solutions Manager'),
        ('sales', 'Business Development Executive'),
    )
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='staff_profile')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='sales')
    phone = models.CharField(max_length=20, blank=True, default='')

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} ({self.role})"

class FollowUpTask(BaseModel):
    PRIORITY_CHOICES = (
        ('high', 'High Priority'),
        ('medium', 'Medium Priority'),
        ('low', 'Low Priority'),
    )
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
    )
    visitor = models.ForeignKey(Visitor, on_delete=models.CASCADE, related_name='follow_up_tasks')
    assigned_to = models.ForeignKey(StaffAssignment, on_delete=models.SET_NULL, null=True, blank=True, related_name='tasks')
    task_type = models.CharField(max_length=50, default='technical_discussion')
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='medium')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    due_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True, default='')

    def __str__(self):
        return f"Task for {self.visitor.full_name}: {self.task_type} [{self.status}]"

