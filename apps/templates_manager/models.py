from django.db import models
from django.contrib.auth.models import User
from apps.core.models import TimeStampedModel

class TemplateCategory(TimeStampedModel):
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=50, default='bi-briefcase')
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name_plural = "Template Categories"
        ordering = ['display_order', 'name']

    def __str__(self):
        return self.name

class ResumeTemplate(TimeStampedModel):
    LAYOUT_CHOICES = [
        ('single_column', 'Single Column'),
        ('two_column_left', 'Two Column (Left Sidebar)'),
        ('two_column_right', 'Two Column (Right Sidebar)'),
        ('compact_grid', 'Compact Grid'),
        ('modern_header', 'Modern Banner Header'),
        ('minimal_clean', 'Minimal Clean'),
        ('executive_split', 'Executive Split'),
    ]

    name = models.CharField(max_length=150)
    code = models.SlugField(max_length=150, unique=True, help_text="Unique template identifier (e.g. modern_pro, ats_classic)")
    category = models.ForeignKey(TemplateCategory, on_delete=models.CASCADE, related_name='templates')
    is_premium = models.BooleanField(default=False)
    thumbnail = models.CharField(max_length=255, blank=True, help_text="Path or SVG/CSS identifier for preview")
    description = models.TextField(blank=True)
    layout_type = models.CharField(max_length=50, choices=LAYOUT_CHOICES, default='single_column')
    default_primary_color = models.CharField(max_length=20, default='#4F46E5')
    default_secondary_color = models.CharField(max_length=20, default='#7C3AED')
    default_font_family = models.CharField(max_length=50, default="'Inter', sans-serif")
    popular = models.BooleanField(default=False)
    ats_optimized = models.BooleanField(default=False)
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    usage_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['display_order', 'name']

    def __str__(self):
        badge = " [PRO]" if self.is_premium else " [FREE]"
        return f"{self.name}{badge} ({self.category.name})"

class TemplateFavorite(TimeStampedModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='favorite_templates')
    template = models.ForeignKey(ResumeTemplate, on_delete=models.CASCADE, related_name='favorited_by')

    class Meta:
        unique_together = ('user', 'template')

    def __str__(self):
        return f"{self.user.username} favorited {self.template.name}"
