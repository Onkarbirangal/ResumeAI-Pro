from django.db import models
from django.contrib.auth.models import User
from apps.core.models import TimeStampedModel

class AdminPermission(TimeStampedModel):
    MODULE_CHOICES = [
        ('dashboard', 'Dashboard & Overview'),
        ('users', 'User Management'),
        ('roles', 'Roles & Permissions'),
        ('resumes', 'Resume Management'),
        ('templates', 'Template Management'),
        ('ai', 'AI Management'),
        ('finance', 'Subscriptions & Payments'),
        ('support', 'Support & Feedback'),
        ('content', 'CMS & Content'),
        ('analytics', 'Analytics & Reports'),
        ('security', 'Security & Audit Logs'),
        ('system', 'System Settings & Health'),
    ]

    name = models.CharField(max_length=150)
    codename = models.CharField(max_length=100, unique=True, db_index=True)
    module = models.CharField(max_length=50, choices=MODULE_CHOICES, db_index=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ['module', 'codename']
        verbose_name = 'Admin Permission'
        verbose_name_plural = 'Admin Permissions'

    def __str__(self):
        return f"{self.get_module_display()} - {self.name} ({self.codename})"


class AdminRole(TimeStampedModel):
    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=50, unique=True, db_index=True)
    description = models.TextField(blank=True)
    is_system_role = models.BooleanField(default=False)
    permissions = models.ManyToManyField(AdminPermission, blank=True, related_name='roles')

    class Meta:
        ordering = ['name']
        verbose_name = 'Admin Role'
        verbose_name_plural = 'Admin Roles'

    def __str__(self):
        return self.name

    def has_permission(self, codename):
        if self.code == 'super_admin':
            return True
        return self.permissions.filter(codename=codename).exists()


class UserAdminNote(TimeStampedModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='admin_notes')
    author = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='authored_admin_notes')
    note = models.TextField()

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Note on {self.user.username} by {self.author.username if self.author else 'System'}"


class SystemSetting(TimeStampedModel):
    key = models.CharField(max_length=100, unique=True, db_index=True)
    value = models.TextField(blank=True)
    description = models.CharField(max_length=255, blank=True)
    is_secret = models.BooleanField(default=False)
    updated_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='updated_settings')

    class Meta:
        ordering = ['key']

    def __str__(self):
        return self.key


class AdminActivityLog(TimeStampedModel):
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='admin_activities')
    action = models.CharField(max_length=150)
    entity_type = models.CharField(max_length=100)
    entity_id = models.CharField(max_length=100, blank=True)
    description = models.TextField(blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    status = models.CharField(max_length=50, default='success')

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        actor = self.user.username if self.user else "System"
        return f"{actor}: {self.action} on {self.entity_type} ({self.created_at.strftime('%Y-%m-%d %H:%M')})"


class AuditLog(TimeStampedModel):
    action = models.CharField(max_length=150)
    category = models.CharField(max_length=100)  # security, auth, billing, system
    user_email = models.CharField(max_length=150, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    details = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.category.upper()}] {self.action} ({self.user_email or 'Anonymous'})"
