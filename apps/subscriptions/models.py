from django.db import models
from django.contrib.auth.models import User
from apps.core.models import TimeStampedModel

class SubscriptionPlan(TimeStampedModel):
    PLAN_TYPE_CHOICES = [
        ('free', 'Free Forever'),
        ('pro', 'Pro Professional'),
        ('premium', 'Premium Enterprise'),
    ]

    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=100, unique=True)
    plan_type = models.CharField(max_length=30, choices=PLAN_TYPE_CHOICES, default='free')
    description = models.TextField(blank=True)
    
    price_monthly = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    price_yearly = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    
    # Feature limits
    max_resumes = models.IntegerField(default=2, help_text="-1 for unlimited")
    max_ai_credits_monthly = models.IntegerField(default=10, help_text="-1 for unlimited")
    max_ats_checks = models.IntegerField(default=3, help_text="-1 for unlimited")
    allow_docx_export = models.BooleanField(default=False)
    allow_all_templates = models.BooleanField(default=False)
    priority_support = models.BooleanField(default=False)
    
    features_list = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['display_order', 'price_monthly']

    def __str__(self):
        return f"{self.name} (${self.price_monthly}/mo)"

class UserSubscription(TimeStampedModel):
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('cancelled', 'Cancelled'),
        ('expired', 'Expired'),
    ]

    BILLING_CYCLE_CHOICES = [
        ('monthly', 'Monthly'),
        ('yearly', 'Yearly'),
        ('lifetime', 'Lifetime Free'),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='subscription')
    plan = models.ForeignKey(SubscriptionPlan, on_delete=models.PROTECT, related_name='subscriptions')
    billing_cycle = models.CharField(max_length=30, choices=BILLING_CYCLE_CHOICES, default='lifetime')
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='active')
    
    start_date = models.DateTimeField(auto_now_add=True)
    end_date = models.DateTimeField(null=True, blank=True)
    auto_renew = models.BooleanField(default=True)
    
    ai_credits_balance = models.IntegerField(default=10)
    ats_checks_used = models.IntegerField(default=0)
    resumes_created_count = models.IntegerField(default=0)

    def __str__(self):
        return f"{self.user.username} - {self.plan.name} ({self.get_status_display()})"

    @property
    def is_pro_or_higher(self):
        return self.status == 'active' and self.plan.plan_type in ['pro', 'premium']

class Coupon(TimeStampedModel):
    code = models.CharField(max_length=50, unique=True)
    discount_percentage = models.PositiveIntegerField(default=20)
    max_uses = models.PositiveIntegerField(default=100)
    current_uses = models.PositiveIntegerField(default=0)
    valid_until = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.code} ({self.discount_percentage}% OFF)"
