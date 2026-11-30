from django.urls import path
from . import views

app_name = 'payments'

urlpatterns = [
    path('checkout/<int:plan_id>/', views.checkout_view, name='checkout'),
    path('verify/', views.payment_verify_view, name='verify'),
    path('history/', views.payment_history_view, name='history'),
    path('webhook/razorpay/', views.razorpay_webhook_view, name='razorpay_webhook'),
]
