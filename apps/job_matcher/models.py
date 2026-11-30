from django.db import models
from django.contrib.auth.models import User
from apps.core.models import TimeStampedModel
from apps.resumes.models import Resume

class JobDescription(TimeStampedModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='job_descriptions')
    title = models.CharField(max_length=200)
    company = models.CharField(max_length=200, blank=True)
    description_text = models.TextField()

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} at {self.company or 'Target Company'}"

class JobMatchResult(TimeStampedModel):
    job_description = models.ForeignKey(JobDescription, on_delete=models.CASCADE, related_name='match_results')
    resume = models.ForeignKey(Resume, on_delete=models.CASCADE, related_name='job_matches')
    
    match_percentage = models.PositiveIntegerField(default=0)
    matched_skills = models.JSONField(default=list, blank=True)
    missing_skills = models.JSONField(default=list, blank=True)
    recommended_keywords = models.JSONField(default=list, blank=True)
    improvement_suggestions = models.JSONField(default=list, blank=True)
    tailored_summary = models.TextField(blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.resume.title} vs {self.job_description.title}: {self.match_percentage}%"
