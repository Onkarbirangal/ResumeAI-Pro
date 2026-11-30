from django.shortcuts import render, redirect
from django.contrib import messages
from apps.templates_manager.models import ResumeTemplate, TemplateCategory
from apps.subscriptions.models import SubscriptionPlan
from apps.cms.models import FAQ, WebsiteSetting, CMSPage
from apps.support.models import ContactMessage
from apps.core.utils import get_client_ip

def home_view(request):
    featured_templates = ResumeTemplate.objects.filter(is_active=True).order_by('display_order')[:9]
    categories = TemplateCategory.objects.filter(is_active=True)
    plans = SubscriptionPlan.objects.filter(is_active=True).order_by('display_order')
    faqs = FAQ.objects.filter(is_published=True).order_by('display_order')[:6]
    setting = WebsiteSetting.objects.first()

    context = {
        'featured_templates': featured_templates,
        'categories': categories,
        'plans': plans,
        'faqs': faqs,
        'setting': setting,
    }
    return render(request, 'public/home.html', context)

def features_view(request):
    return render(request, 'public/features.html')

def pricing_view(request):
    plans = SubscriptionPlan.objects.filter(is_active=True).order_by('display_order')
    faqs = FAQ.objects.filter(category='pricing', is_published=True)
    return render(request, 'public/pricing.html', {'plans': plans, 'faqs': faqs})

def about_view(request):
    return render(request, 'public/about.html')

def contact_view(request):
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        subject = request.POST.get('subject', '').strip()
        message = request.POST.get('message', '').strip()

        if name and email and message:
            ContactMessage.objects.create(
                name=name,
                email=email,
                subject=subject or 'General Inquiry',
                message=message
            )
            messages.success(request, "Thank you! Your message has been received. Our team will get back to you shortly.")
            return redirect('core:contact')
        else:
            messages.error(request, "Please fill in all required fields.")

    return render(request, 'public/contact.html')

def privacy_policy_view(request):
    page = CMSPage.objects.filter(slug='privacy-policy', is_published=True).first()
    return render(request, 'public/privacy.html', {'page': page})

def terms_view(request):
    page = CMSPage.objects.filter(slug='terms-of-service', is_published=True).first()
    return render(request, 'public/terms.html', {'page': page})

def custom_403_view(request, exception=None):
    return render(request, 'errors/403.html', status=403)

def custom_404_view(request, exception=None):
    return render(request, 'errors/404.html', status=404)

def custom_500_view(request):
    return render(request, 'errors/500.html', status=500)
