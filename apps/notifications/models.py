from django.db import models
from django.contrib.auth.models import User
from apps.core.models import TimeStampedModel

class Notification(TimeStampedModel):
    TYPE_CHOICES = [
        ('info', 'Information'),
        ('success', 'Success'),
        ('warning', 'Warning'),
        ('danger', 'Urgent / Alert'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True, related_name='notifications', help_text="Null for system-wide notifications")
    is_admin_notification = models.BooleanField(default=False)
    title = models.CharField(max_length=200)
    message = models.TextField()
    notification_type = models.CharField(max_length=30, choices=TYPE_CHOICES, default='info')
    link_url = models.CharField(max_length=255, blank=True)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        target = "Admin" if self.is_admin_notification else (self.user.username if self.user else "Everyone")
        return f"[{target}] {self.title}"
