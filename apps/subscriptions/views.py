from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from apps.subscriptions.models import SubscriptionPlan, UserSubscription, Coupon

def plans_view(request):
    plans = SubscriptionPlan.objects.filter(is_active=True).order_by('display_order')
    user_sub = getattr(request.user, 'subscription', None) if request.user.is_authenticated else None
    return render(request, 'user/plans.html', {'plans': plans, 'user_sub': user_sub})

@login_required
def manage_subscription_view(request):
    sub = getattr(request.user, 'subscription', None)
    if not sub:
        free_plan = SubscriptionPlan.objects.filter(slug='free').first()
        sub = UserSubscription.objects.create(user=request.user, plan=free_plan, status='active')

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'cancel':
            sub.status = 'cancelled'
            sub.auto_renew = False
            sub.save()
            messages.info(request, "Your subscription cancellation request has been processed. You retain plan access until the end of your billing cycle.")
            return redirect('subscriptions:manage')

    return render(request, 'user/subscription.html', {'subscription': sub})

def apply_coupon_api(request):
    code = request.GET.get('code', '').strip().upper()
    coupon = Coupon.objects.filter(code=code, is_active=True).first()
    if coupon:
        return JsonResponse({'status': 'success', 'discount': coupon.discount_percentage})
    return JsonResponse({'status': 'error', 'message': 'Invalid or expired coupon.'})
