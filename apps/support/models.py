from django.db import models
from django.contrib.auth.models import User
from apps.core.models import TimeStampedModel

class Feedback(TimeStampedModel):
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='feedbacks')
    name = models.CharField(max_length=150, blank=True)
    email = models.EmailField(blank=True)
    rating = models.PositiveSmallIntegerField(default=5)  # 1-5
    category = models.CharField(max_length=100, default='General Experience')
    message = models.TextField()

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Feedback ({self.rating} stars) from {self.name or 'Anonymous'}"

class ContactMessage(TimeStampedModel):
    name = models.CharField(max_length=150)
    email = models.EmailField()
    subject = models.CharField(max_length=200)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    replied = models.BooleanField(default=False)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.subject} - {self.name}"

class SupportTicket(TimeStampedModel):
    PRIORITY_CHOICES = [
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('urgent', 'Urgent'),
    ]

    STATUS_CHOICES = [
        ('open', 'Open'),
        ('in_progress', 'In Progress'),
        ('resolved', 'Resolved'),
        ('closed', 'Closed'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='support_tickets')
    ticket_id = models.CharField(max_length=50, unique=True)
    subject = models.CharField(max_length=200)
    priority = models.CharField(max_length=30, choices=PRIORITY_CHOICES, default='medium')
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='open')
    message = models.TextField()
    admin_notes = models.TextField(blank=True)

    class Meta:
        ordering = ['-updated_at']

    def __str__(self):
        return f"[{self.ticket_id}] {self.subject} ({self.get_status_display()})"
