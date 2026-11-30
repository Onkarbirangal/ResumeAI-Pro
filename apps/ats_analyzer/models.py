from django.db import models
from django.contrib.auth.models import User
from apps.core.models import TimeStampedModel
from apps.resumes.models import Resume

class ResumeAnalysis(TimeStampedModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='ats_analyses')
    resume = models.ForeignKey(Resume, on_delete=models.CASCADE, null=True, blank=True, related_name='ats_analyses')
    uploaded_file_name = models.CharField(max_length=255, blank=True)
    
    # Scores (0 - 100)
    overall_ats_score = models.PositiveIntegerField(default=0)
    keyword_score = models.PositiveIntegerField(default=0)
    skills_score = models.PositiveIntegerField(default=0)
    experience_score = models.PositiveIntegerField(default=0)
    education_score = models.PositiveIntegerField(default=0)
    readability_score = models.PositiveIntegerField(default=0)
    
    # Detailed JSON analyses
    identified_keywords = models.JSONField(default=list, blank=True)
    missing_keywords = models.JSONField(default=list, blank=True)
    formatting_issues = models.JSONField(default=list, blank=True)
    improvement_checklist = models.JSONField(default=list, blank=True)
    section_breakdown = models.JSONField(default=dict, blank=True)
    raw_extracted_text = models.TextField(blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        target = self.resume.title if self.resume else (self.uploaded_file_name or "Uploaded Resume")
        return f"ATS Check for {target}: {self.overall_ats_score}% ({self.user.username})"
