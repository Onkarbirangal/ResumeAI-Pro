from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from apps.resumes.models import Resume
from apps.templates_manager.models import ResumeTemplate
from apps.ats_analyzer.models import ResumeAnalysis
from apps.ai_assistant.models import AIUsageHistory
from apps.notifications.models import Notification

@login_required
def dashboard_view(request):
    user = request.user
    
    # 1. Resumes stats
    resumes = Resume.objects.filter(user=user, is_archived=False).order_by('-updated_at')
    total_resumes = resumes.count()
    completed_resumes = resumes.filter(is_completed=True).count()
    draft_resumes = resumes.filter(is_completed=False).count()

    # 2. Subscription & credits
    sub = getattr(user, 'subscription', None)
    ai_credits = sub.ai_credits_balance if sub else 10
    ats_checks_count = ResumeAnalysis.objects.filter(user=user).count()

    # 3. Recent resumes (up to 4)
    recent_resumes = resumes[:4]

    # 4. Recent activities
    recent_ai_activity = AIUsageHistory.objects.filter(user=user).order_by('-created_at')[:4]
    
    # 5. Popular templates recommendations
    popular_templates = ResumeTemplate.objects.filter(popular=True, is_active=True).order_by('display_order')[:4]

    # 6. Unread notifications
    unread_notifications = Notification.objects.filter(user=user, is_read=False, is_admin_notification=False)[:3]

    context = {
        'total_resumes': total_resumes,
        'completed_resumes': completed_resumes,
        'draft_resumes': draft_resumes,
        'ai_credits': ai_credits,
        'ats_checks_count': ats_checks_count,
        'recent_resumes': recent_resumes,
        'recent_ai_activity': recent_ai_activity,
        'popular_templates': popular_templates,
        'unread_notifications': unread_notifications,
    }
    return render(request, 'user/dashboard.html', context)
