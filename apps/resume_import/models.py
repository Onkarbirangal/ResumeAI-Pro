from django.db import models
from django.contrib.auth.models import User
from apps.core.models import TimeStampedModel

class ResumeImport(TimeStampedModel):
    STATUS_CHOICES = [
        ('pending', 'Pending Parsing'),
        ('parsed', 'Successfully Parsed'),
        ('failed', 'Parsing Failed'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='resume_imports')
    original_file = models.FileField(upload_to='resume_imports/')
    original_file_name = models.CharField(max_length=255)
    file_type = models.CharField(max_length=20)  # pdf, docx, txt
    file_size_kb = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='pending')
    parsed_data = models.JSONField(default=dict, blank=True)
    raw_text = models.TextField(blank=True)
    error_message = models.TextField(blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.original_file_name} ({self.get_status_display()})"
