from django.db import models
from django.contrib.auth.models import User
from apps.core.models import TimeStampedModel
from apps.subscriptions.models import SubscriptionPlan, UserSubscription

class Payment(TimeStampedModel):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('successful', 'Successful'),
        ('failed', 'Failed'),
        ('refunded', 'Refunded'),
    ]

    GATEWAY_CHOICES = [
        ('razorpay', 'Razorpay'),
        ('stripe', 'Stripe'),
        ('mock', 'Mock Gateway'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='payments')
    subscription = models.ForeignKey(UserSubscription, on_delete=models.SET_NULL, null=True, blank=True, related_name='payments')
    plan = models.ForeignKey(SubscriptionPlan, on_delete=models.SET_NULL, null=True, blank=True)
    
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=10, default='USD')
    payment_gateway = models.CharField(max_length=30, choices=GATEWAY_CHOICES, default='razorpay')
    
    transaction_id = models.CharField(max_length=150, unique=True)
    order_id = models.CharField(max_length=150, blank=True)
    signature = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='pending')
    receipt_url = models.URLField(blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', '-created_at'], name='pay_stat_created_idx'),
        ]

    def __str__(self):
        return f"Payment #{self.transaction_id} - ${self.amount} ({self.get_status_display()})"
