from django.conf import settings
from apps.cms.models import WebsiteSetting
from apps.notifications.models import Notification

def global_context(request):
    """Inject global context variables into templates."""
    context = {
        'site_name': 'ResumeAI Pro',
        'site_tagline': 'Build Your Future. Create Your Perfect Resume with AI.',
        'unread_notifications_count': 0,
        'is_admin_user': False,
    }

    try:
        cms_setting = WebsiteSetting.objects.first()
        if cms_setting:
            context['site_name'] = cms_setting.site_name or 'ResumeAI Pro'
            context['site_tagline'] = cms_setting.tagline or context['site_tagline']
            context['cms_setting'] = cms_setting
    except Exception:
        pass

    if request.user.is_authenticated:
        try:
            # Check if user has admin privileges
            if hasattr(request.user, 'admin_profile') and request.user.admin_profile.is_active:
                context['is_admin_user'] = True
            elif request.user.is_staff or request.user.is_superuser:
                context['is_admin_user'] = True

            # Unread notifications
            context['unread_notifications_count'] = Notification.objects.filter(
                user=request.user, is_read=False, is_admin_notification=False
            ).count()
        except Exception:
            pass

    return context
