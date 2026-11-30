from django.db import models
from django.contrib.auth.models import User

class TimeStampedModel(models.Model):
    """Abstract base model with created and updated timestamps."""
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True

class GeneratedDocument(TimeStampedModel):
    """Tracks every PDF/DOCX generated for user resumes or cover letters."""
    DOCUMENT_TYPES = [
        ('pdf', 'PDF Document'),
        ('docx', 'Word Document (DOCX)'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='generated_documents')
    resume = models.ForeignKey('resumes.Resume', on_delete=models.CASCADE, null=True, blank=True, related_name='exports')
    cover_letter = models.ForeignKey('cover_letters.CoverLetter', on_delete=models.CASCADE, null=True, blank=True, related_name='exports')
    
    document_type = models.CharField(max_length=20, choices=DOCUMENT_TYPES, default='pdf')
    file = models.FileField(upload_to='exports/')
    file_name = models.CharField(max_length=255)
    file_size_kb = models.PositiveIntegerField(default=0)
    download_count = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.file_name} ({self.user.username})"
