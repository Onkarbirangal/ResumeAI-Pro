from django.db import models
from django.contrib.auth.models import User
from apps.core.models import TimeStampedModel
from apps.resumes.models import Resume

class CoverLetter(TimeStampedModel):
    TONE_CHOICES = [
        ('professional', 'Professional & Formal'),
        ('enthusiastic', 'Enthusiastic & Passionate'),
        ('concise', 'Concise & Direct'),
        ('executive', 'Executive & Strategic'),
        ('fresher', 'Fresher & Growth-Oriented'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='cover_letters')
    resume = models.ForeignKey(Resume, on_delete=models.SET_NULL, null=True, blank=True, related_name='cover_letters')
    title = models.CharField(max_length=200, default='My Cover Letter')
    
    recipient_name = models.CharField(max_length=150, blank=True, default='Hiring Manager')
    recipient_title = models.CharField(max_length=150, blank=True)
    company_name = models.CharField(max_length=150, blank=True)
    job_title = models.CharField(max_length=150)
    job_description = models.TextField(blank=True)
    tone = models.CharField(max_length=50, choices=TONE_CHOICES, default='professional')
    
    content = models.TextField()

    class Meta:
        ordering = ['-updated_at']

    def __str__(self):
        return f"{self.title} - {self.job_title} ({self.user.username})"
