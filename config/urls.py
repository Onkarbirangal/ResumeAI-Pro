from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    # Standard Django admin (for superuser emergency access)
    path('django-admin/', admin.site.urls),

    # 1. Public Marketing Website
    path('', include('apps.core.urls')),

    # 2. User Authentication & Onboarding
    path('accounts/', include('apps.accounts.urls')),

    # 3. User Portal & Dashboard
    path('dashboard/', include('apps.dashboard.urls')),
    path('resumes/', include('apps.resumes.urls')),
    path('templates/', include('apps.templates_manager.urls')),
    path('ai/', include('apps.ai_assistant.urls')),
    path('ats/', include('apps.ats_analyzer.urls')),
    path('job-matching/', include('apps.job_matcher.urls')),
    path('cover-letters/', include('apps.cover_letters.urls')),
    path('import/', include('apps.resume_import.urls')),
    path('subscriptions/', include('apps.subscriptions.urls')),
    path('payments/', include('apps.payments.urls')),
    path('notifications/', include('apps.notifications.urls')),
    path('support/', include('apps.support.urls')),

    # 4. Independent Admin Portal
    path('admin-portal/', include('apps.admin_portal.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

# Custom error handlers
handler403 = 'apps.core.views.custom_403_view'
handler404 = 'apps.core.views.custom_404_view'
handler500 = 'apps.core.views.custom_500_view'
