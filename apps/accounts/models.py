from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver
from apps.core.models import TimeStampedModel

CAREER_LEVEL_CHOICES = [
    ('student', 'Student'),
    ('fresher', 'Fresher / Entry-Level'),
    ('internship', 'Internship Seeker'),
    ('experienced', 'Experienced (1-5 years)'),
    ('senior', 'Senior Professional (5+ years)'),
]

TARGET_ROLE_CHOICES = [
    ('python_dev', 'Python Developer'),
    ('django_dev', 'Django Developer'),
    ('fullstack_dev', 'Full Stack Developer'),
    ('software_eng', 'Software Engineer'),
    ('java_dev', 'Java Developer'),
    ('data_analyst', 'Data Analyst'),
    ('data_scientist', 'Data Scientist'),
    ('frontend_dev', 'Frontend Developer'),
    ('backend_dev', 'Backend Developer'),
    ('ai_ml_eng', 'AI/ML Engineer'),
    ('devops_eng', 'DevOps Engineer'),
    ('ui_ux_designer', 'UI/UX Designer'),
    ('product_manager', 'Product Manager'),
    ('other', 'Other'),
]

ADMIN_ROLE_CHOICES = [
    ('super_admin', 'Super Admin'),
    ('admin', 'Admin'),
    ('user_manager', 'User Manager'),
    ('template_manager', 'Template Manager'),
    ('ai_manager', 'AI Manager'),
    ('finance_manager', 'Finance Manager'),
    ('support_agent', 'Support Agent'),
    ('content_manager', 'Content Manager'),
    ('analyst', 'Analyst'),
]

class UserProfile(TimeStampedModel):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    phone = models.CharField(max_length=20, blank=True)
    location = models.CharField(max_length=150, blank=True)
    address = models.TextField(blank=True)
    profile_picture = models.ImageField(upload_to='profiles/', blank=True, null=True)
    career_level = models.CharField(max_length=50, choices=CAREER_LEVEL_CHOICES, default='fresher')
    target_role = models.CharField(max_length=50, choices=TARGET_ROLE_CHOICES, default='software_eng')
    onboarding_completed = models.BooleanField(default=False)
    bio = models.TextField(blank=True)
    website = models.URLField(blank=True)
    linkedin = models.URLField(blank=True)
    github = models.URLField(blank=True)
    is_suspended = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.user.username}'s Profile"

    @property
    def display_name(self):
        if self.user.first_name:
            return f"{self.user.first_name} {self.user.last_name}".strip()
        return self.user.username

class AdminProfile(TimeStampedModel):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='admin_profile')
    role = models.CharField(max_length=30, choices=ADMIN_ROLE_CHOICES, default='admin')
    custom_role = models.ForeignKey('admin_management.AdminRole', on_delete=models.SET_NULL, null=True, blank=True, related_name='admin_profiles')
    department = models.CharField(max_length=100, blank=True)
    is_active = models.BooleanField(default=True)
    last_admin_login = models.DateTimeField(null=True, blank=True)
    permissions_note = models.TextField(blank=True)

    def __str__(self):
        role_label = self.custom_role.name if self.custom_role else self.get_role_display()
        return f"{self.user.username} ({role_label})"

    def has_perm(self, perm_codename):
        if not self.is_active:
            return False
        if self.user.is_superuser or self.role == 'super_admin':
            return True
        if self.custom_role:
            if self.custom_role.has_permission(perm_codename):
                return True
        module = perm_codename.split('.')[0] if '.' in perm_codename else perm_codename
        if self.role == 'admin':
            return module in ['dashboard', 'users', 'templates', 'resumes', 'content', 'analytics', 'support']
        elif self.role == 'user_manager':
            return module in ['dashboard', 'users', 'resumes']
        elif self.role == 'template_manager':
            return module in ['dashboard', 'templates', 'resumes']
        elif self.role == 'ai_manager':
            return module in ['dashboard', 'ai', 'analytics']
        elif self.role == 'finance_manager':
            return module in ['dashboard', 'finance', 'analytics']
        elif self.role == 'support_agent':
            return module in ['dashboard', 'support', 'users']
        elif self.role == 'content_manager':
            return module in ['dashboard', 'content', 'templates']
        elif self.role == 'analyst':
            return module in ['dashboard', 'analytics', 'resumes', 'reports']
        return False

    def can_manage_users(self):
        return self.has_perm('users.view') or self.has_perm('users')

    def can_manage_templates(self):
        return self.has_perm('templates.view') or self.has_perm('templates')

    def can_manage_cms(self):
        return self.has_perm('content.view') or self.has_perm('content')

    def can_manage_ai(self):
        return self.has_perm('ai.view') or self.has_perm('ai')

    def can_manage_finance(self):
        return self.has_perm('finance.view') or self.has_perm('finance')

    def can_manage_support(self):
        return self.has_perm('support.view') or self.has_perm('support')

    def can_view_analytics(self):
        return self.has_perm('analytics.view') or self.has_perm('analytics')

    def can_manage_roles(self):
        return self.user.is_superuser or self.role == 'super_admin' or self.has_perm('roles.manage')

class NotificationPreference(TimeStampedModel):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='notification_preference')
    email_notifications = models.BooleanField(default=True)
    marketing_emails = models.BooleanField(default=False)
    security_alerts = models.BooleanField(default=True)
    resume_download_alerts = models.BooleanField(default=True)

    def __str__(self):
        return f"Preferences for {self.user.username}"

@receiver(post_save, sender=User)
def create_or_update_user_profile(sender, instance, created, **kwargs):
    if created:
        UserProfile.objects.create(user=instance)
        NotificationPreference.objects.create(user=instance)
