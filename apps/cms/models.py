from django.db import models
from apps.core.models import TimeStampedModel

class WebsiteSetting(TimeStampedModel):
    site_name = models.CharField(max_length=100, default='ResumeAI Pro')
    tagline = models.CharField(max_length=255, default='Build Your Future. Create Your Perfect Resume with AI.')
    contact_email = models.EmailField(default='support@resumeaipro.com')
    contact_phone = models.CharField(max_length=30, default='+1 (800) 555-0199')
    contact_address = models.TextField(default='100 Tech Innovators Way, Suite 400, San Francisco, CA')
    meta_description = models.TextField(default='Create modern, ATS-friendly resumes in minutes with ResumeAI Pro. 60+ templates, instant AI content improvements, ATS scoring and job matching.')
    maintenance_mode = models.BooleanField(default=False)
    announcement_bar_text = models.CharField(max_length=255, blank=True, default='🎉 Welcome to ResumeAI Pro! Get 50+ free ATS-friendly templates today.')
    announcement_bar_active = models.BooleanField(default=True)
    
    hero_headline = models.CharField(max_length=255, default='Create Your Professional Resume with the Power of AI')
    hero_subtitle = models.TextField(default='Build beautiful, ATS-friendly resumes, improve your content with AI and prepare for your dream career.')

    def __str__(self):
        return f"{self.site_name} Settings"

class FAQ(TimeStampedModel):
    CATEGORY_CHOICES = [
        ('general', 'General'),
        ('templates', 'Resume Templates'),
        ('ai', 'AI & Writing Assistant'),
        ('ats', 'ATS Checker & Scoring'),
        ('pricing', 'Pricing & Subscriptions'),
    ]

    question = models.CharField(max_length=255)
    answer = models.TextField()
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES, default='general')
    display_order = models.PositiveIntegerField(default=0)
    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ['category', 'display_order', 'question']

    def __str__(self):
        return self.question

class CMSPage(TimeStampedModel):
    title = models.CharField(max_length=150)
    slug = models.SlugField(max_length=150, unique=True)
    content = models.TextField()
    meta_title = models.CharField(max_length=200, blank=True)
    meta_description = models.TextField(blank=True)
    is_published = models.BooleanField(default=True)

    def __str__(self):
        return self.title
