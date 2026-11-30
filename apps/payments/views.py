import hmac
import hashlib
import json
import uuid
from django.conf import settings
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.csrf import csrf_exempt
from apps.subscriptions.models import SubscriptionPlan, UserSubscription
from apps.payments.models import Payment
from apps.core.models import GeneratedDocument

@login_required
def checkout_view(request, plan_id):
    plan = get_object_or_404(SubscriptionPlan, id=plan_id)

    if plan.price_monthly == 0:
        # Assign Free plan
        sub, _ = UserSubscription.objects.get_or_create(user=request.user, defaults={'plan': plan})
        sub.plan = plan
        sub.status = 'active'
        sub.save()
        messages.success(request, "You are enrolled in the Free Forever tier.")
        return redirect('dashboard:index')

    if request.method == 'POST':
        # Simulate payment confirmation or process gateway
        tx_id = f"TXN_{uuid.uuid4().hex[:12].upper()}"
        payment = Payment.objects.create(
            user=request.user,
            plan=plan,
            amount=plan.price_monthly,
            currency='USD',
            payment_gateway='mock',
            transaction_id=tx_id,
            status='successful',
            notes=f"Subscription upgrade to {plan.name}"
        )

        # Update User Subscription
        sub, _ = UserSubscription.objects.get_or_create(user=request.user, defaults={'plan': plan})
        sub.plan = plan
        sub.status = 'active'
        sub.billing_cycle = 'monthly'
        sub.ai_credits_balance += plan.max_ai_credits_monthly if plan.max_ai_credits_monthly > 0 else 500
        sub.save()

        messages.success(request, f"Payment confirmed! Welcome to {plan.name} tier.")
        return redirect('payments:history')

    return render(request, 'user/checkout.html', {'plan': plan})

@login_required
def payment_verify_view(request):
    return redirect('payments:history')

@login_required
def payment_history_view(request):
    payments = Payment.objects.filter(user=request.user).order_by('-created_at')
    downloads = GeneratedDocument.objects.filter(user=request.user).select_related('resume', 'cover_letter').order_by('-created_at')
    return render(request, 'user/payment_history.html', {
        'payments': payments,
        'downloads': downloads,
    })

@csrf_exempt
def razorpay_webhook_view(request):
    """
    Verifies Razorpay webhook HMAC-SHA256 signatures when RAZORPAY_KEY_SECRET is configured,
    and ensures duplicate transaction webhook events are handled idempotently.
    """
    secret = getattr(settings, 'RAZORPAY_KEY_SECRET', '')
    sig = request.headers.get('X-Razorpay-Signature', '')

    if secret and sig:
        expected = hmac.new(secret.encode('utf-8'), request.body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, sig):
            return JsonResponse({'status': 'error', 'message': 'Invalid webhook signature'}, status=400)
    elif secret and request.body and not sig:
        return JsonResponse({'status': 'error', 'message': 'Missing signature header'}, status=400)

    try:
        payload = json.loads(request.body.decode('utf-8')) if request.body else {}
        tx_id = payload.get('payload', {}).get('payment', {}).get('entity', {}).get('id')
        if tx_id and Payment.objects.filter(transaction_id=tx_id, status='successful').exists():
            return JsonResponse({'status': 'duplicate_ignored'})
    except Exception:
        pass

    return JsonResponse({'status': 'verified'})
