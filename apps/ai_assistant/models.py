from django.db import models
from django.contrib.auth.models import User
from apps.core.models import TimeStampedModel

class AIProviderConfiguration(TimeStampedModel):
    PROVIDER_CHOICES = [
        ('gemini', 'Google Gemini API'),
        ('openai', 'OpenAI API'),
    ]

    provider_name = models.CharField(max_length=50, choices=PROVIDER_CHOICES, unique=True)
    is_default = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    api_key_masked = models.CharField(max_length=50, blank=True, help_text="e.g. AIzaSy...xxxx")
    model_name = models.CharField(max_length=100, default='gemini-1.5-flash')
    daily_request_limit = models.PositiveIntegerField(default=1000)
    current_day_requests = models.PositiveIntegerField(default=0)
    total_requests = models.PositiveIntegerField(default=0)

    def __str__(self):
        status = "Active" if self.is_active else "Inactive"
        return f"{self.get_provider_name_display()} ({status})"

class AIUsageHistory(TimeStampedModel):
    FEATURE_CHOICES = [
        ('summary_generation', 'Professional Summary'),
        ('objective_generation', 'Career Objective'),
        ('content_improvement', 'Content Improvement'),
        ('grammar_correction', 'Grammar Correction'),
        ('bullet_points', 'Bullet Points Generation'),
        ('project_description', 'Project Description Improvement'),
        ('skills_suggestion', 'Skills Suggestion'),
        ('cover_letter', 'Cover Letter Generation'),
        ('job_matching', 'Job Description Matching'),
        ('ats_optimization', 'ATS Optimization'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='ai_usage_records')
    feature_type = models.CharField(max_length=60, choices=FEATURE_CHOICES)
    provider = models.CharField(max_length=50, default='gemini')
    tokens_used = models.PositiveIntegerField(default=0)
    cost_estimate = models.DecimalField(max_digits=10, decimal_places=4, default=0.0000)
    prompt_summary = models.CharField(max_length=255, blank=True)
    success = models.BooleanField(default=True)
    error_message = models.TextField(blank=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', '-created_at'], name='ai_user_created_idx'),
            models.Index(fields=['provider', 'success'], name='ai_prov_succ_idx'),
        ]

    def __str__(self):
        return f"{self.user.username} - {self.get_feature_type_display()} ({'Success' if self.success else 'Failed'})"
