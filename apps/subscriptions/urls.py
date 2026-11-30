from django.urls import path
from . import views

app_name = 'subscriptions'

urlpatterns = [
    path('', views.plans_view, name='plans'),
    path('manage/', views.manage_subscription_view, name='manage'),
    path('api/apply-coupon/', views.apply_coupon_api, name='api_coupon'),
]
