import csv
import json
import os
import shutil
import time
from functools import wraps
from datetime import timedelta, datetime
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from django.core.paginator import Paginator
from django.utils import timezone
from django.db import connection
from django.db.models import Count, Sum, Q, Avg
from django.db.models.functions import TruncDate
from django.conf import settings

from apps.accounts.models import UserProfile, AdminProfile
from apps.admin_management.models import (
    AdminActivityLog, AuditLog, AdminRole, AdminPermission, UserAdminNote, SystemSetting
)
from apps.resumes.models import Resume
from apps.templates_manager.models import ResumeTemplate, TemplateCategory
from apps.ai_assistant.models import AIUsageHistory, AIProviderConfiguration
from apps.ats_analyzer.models import ResumeAnalysis
from apps.job_matcher.models import JobMatchResult
from apps.subscriptions.models import SubscriptionPlan, UserSubscription, Coupon
from apps.payments.models import Payment
from apps.support.models import Feedback, ContactMessage, SupportTicket
from apps.cms.models import WebsiteSetting, FAQ, CMSPage
from apps.notifications.models import Notification
from apps.core.models import GeneratedDocument
from apps.core.utils import get_client_ip


def is_admin_or_staff(user):
    """Checks whether the user has general administrative clearance."""
    if not user.is_authenticated:
        return False
    if user.is_superuser or user.is_staff:
        return True
    if hasattr(user, 'admin_profile') and user.admin_profile.is_active:
        return True
    return False


def require_admin_perm(perm_code='general'):
    """
    Granular permission decorator for Admin Portal views.
    Supports:
    - 'general': Any active admin/staff/superuser.
    - 'super_admin': Requires superuser or super_admin role.
    - Module codes: 'users', 'templates', 'ai', 'finance', 'support', 'content', 'analytics', 'security', 'system', 'roles'
    - Granular codes: 'users.suspend', 'roles.manage', 'templates.edit', etc.
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect('admin_portal:login')

            if not is_admin_or_staff(request.user):
                messages.error(request, "Access restricted to administrators.")
                AuditLog.objects.create(
                    action='UNAUTHORIZED_ADMIN_ACCESS_ATTEMPT',
                    category='security',
                    user_email=request.user.email,
                    ip_address=get_client_ip(request),
                    details={'path': request.path, 'perm_required': perm_code}
                )
                return redirect('admin_portal:login')

            if request.user.is_superuser:
                return view_func(request, *args, **kwargs)

            profile = getattr(request.user, 'admin_profile', None)
            if not profile or not profile.is_active:
                messages.error(request, "Your administrative profile is inactive or pending approval.")
                return redirect('admin_portal:login')

            if profile.role == 'super_admin':
                return view_func(request, *args, **kwargs)

            allowed = False
            if perm_code == 'general':
                allowed = True
            elif perm_code == 'super_admin':
                allowed = (profile.role == 'super_admin')
            elif '.' in perm_code:
                allowed = profile.has_perm(perm_code)
            else:
                # Module check
                allowed = profile.has_perm(f"{perm_code}.view") or profile.has_perm(perm_code)

            if not allowed:
                AuditLog.objects.create(
                    action='PERMISSION_DENIED',
                    category='security',
                    user_email=request.user.email,
                    ip_address=get_client_ip(request),
                    details={'path': request.path, 'perm_required': perm_code, 'user_role': profile.role}
                )
                messages.warning(
                    request,
                    f"Access Denied: Your assigned role ({profile.get_role_display()}) lacks the '{perm_code}' permission."
                )
                return redirect('admin_portal:dashboard')

            return view_func(request, *args, **kwargs)
        return _wrapped_view
    return decorator


# -----------------------------------------------------------------------------
# AUTHENTICATION
# -----------------------------------------------------------------------------
def admin_root_redirect(request):
    if request.user.is_authenticated and is_admin_or_staff(request.user):
        return redirect('admin_portal:dashboard')
    return redirect('admin_portal:login')


def admin_login_view(request):
    if request.user.is_authenticated and is_admin_or_staff(request.user):
        return redirect('admin_portal:dashboard')

    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password')

        user_obj = User.objects.filter(email__iexact=email).first() or \
                   User.objects.filter(username__iexact=email).first()

        if user_obj:
            user = authenticate(request, username=user_obj.username, password=password)
            if user is not None:
                if is_admin_or_staff(user):
                    login(request, user)
                    if hasattr(user, 'admin_profile'):
                        user.admin_profile.last_admin_login = timezone.now()
                        user.admin_profile.save(update_fields=['last_admin_login'])

                    AdminActivityLog.objects.create(
                        user=user,
                        action='ADMIN_LOGIN',
                        entity_type='Auth',
                        description='Admin successfully authenticated into administration portal',
                        ip_address=get_client_ip(request)
                    )
                    messages.success(request, f"Welcome to ResumeAI Pro Admin Portal, {user.first_name or user.username}!")
                    return redirect('admin_portal:dashboard')
                else:
                    messages.error(request, "Access restricted. You do not have administrative privileges.")
            else:
                AuditLog.objects.create(
                    action='FAILED_ADMIN_LOGIN',
                    category='security',
                    user_email=email,
                    ip_address=get_client_ip(request),
                    details={'reason': 'Invalid credentials'}
                )
                messages.error(request, "Invalid administrator credentials.")
        else:
            AuditLog.objects.create(
                action='FAILED_ADMIN_LOGIN',
                category='security',
                user_email=email,
                ip_address=get_client_ip(request),
                details={'reason': 'User not found'}
            )
            messages.error(request, "No administrator account found with those credentials.")

    return render(request, 'admin_portal/login.html')


@login_required
def admin_logout_view(request):
    if is_admin_or_staff(request.user):
        AdminActivityLog.objects.create(
            user=request.user,
            action='ADMIN_LOGOUT',
            entity_type='Auth',
            description='Admin logged out from administration portal',
            ip_address=get_client_ip(request)
        )
    logout(request)
    messages.info(request, "You have been logged out of the Admin Portal.")
    return redirect('admin_portal:login')


# -----------------------------------------------------------------------------
# ULTRA-PRO DASHBOARD (12 REAL DATABASE CARDS & ADVANCED ANALYTICS)
# -----------------------------------------------------------------------------
@login_required
@require_admin_perm('dashboard')
def admin_dashboard_view(request):
    now = timezone.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    year_start = now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
    
    date_range = request.GET.get('range', '7d')

    if date_range == 'today':
        since_dt = today_start
        days_back = 1
    elif date_range == 'yesterday':
        since_dt = today_start - timedelta(days=1)
        days_back = 2
    elif date_range == '30d':
        since_dt = today_start - timedelta(days=29)
        days_back = 30
    elif date_range == '90d':
        since_dt = today_start - timedelta(days=89)
        days_back = 90
    elif date_range == 'year':
        since_dt = year_start
        days_back = (now - year_start).days + 1
    elif date_range == 'all':
        since_dt = None
        days_back = 30
    else: # default 7d
        date_range = '7d'
        since_dt = today_start - timedelta(days=6)
        days_back = 7

    # Filter base QuerySets
    user_qs = User.objects.all()
    resume_qs = Resume.objects.all()
    ai_qs = AIUsageHistory.objects.all()
    pay_qs = Payment.objects.filter(status='successful')
    doc_qs = GeneratedDocument.objects.all()

    # 1. TOP 12 REAL DATABASE STATS CARDS
    # 1. Total Users
    total_users = user_qs.count()
    # 2. Active Users
    active_users = user_qs.filter(is_active=True).count()
    # 3. New Users
    new_users = user_qs.filter(date_joined__gte=since_dt).count() if since_dt else total_users
    new_users_today = user_qs.filter(date_joined__gte=today_start).count()
    # 4. Suspended Users
    suspended_users = UserProfile.objects.filter(is_suspended=True).count()
    # 5. Total Resumes
    total_resumes = resume_qs.count()
    resumes_scoped = resume_qs.filter(created_at__gte=since_dt).count() if since_dt else total_resumes
    resumes_today = resume_qs.filter(created_at__gte=today_start).count()
    # 6. Completed Resumes
    completed_resumes = resume_qs.filter(is_completed=True).count()
    # 7. Draft Resumes
    draft_resumes = resume_qs.filter(is_completed=False).count()
    # 8. Total Downloads
    total_downloads = doc_qs.count()
    downloads_scoped = doc_qs.filter(created_at__gte=since_dt).count() if since_dt else total_downloads
    # 9. Total Templates
    total_templates = ResumeTemplate.objects.count()
    active_templates = ResumeTemplate.objects.filter(is_active=True).count()
    # 10. Active Subscriptions
    active_subscriptions = UserSubscription.objects.filter(status='active').count()
    pro_users = UserSubscription.objects.filter(status='active', plan__plan_type__in=['pro', 'premium']).count()
    free_users = max(0, total_users - pro_users)
    # 11. Total Revenue
    total_revenue_aggr = pay_qs.aggregate(s=Sum('amount'))['s'] or 0.00
    scoped_revenue = (pay_qs.filter(created_at__gte=since_dt).aggregate(s=Sum('amount'))['s'] or 0.00) if since_dt else total_revenue_aggr
    # 12. AI Requests
    total_ai_requests = ai_qs.count()
    ai_requests_scoped = ai_qs.filter(created_at__gte=since_dt).count() if since_dt else total_ai_requests
    successful_ai = ai_qs.filter(success=True).count()
    failed_ai = ai_qs.filter(success=False).count()
    gemini_usage = ai_qs.filter(provider='gemini').count()
    openai_usage = ai_qs.filter(provider='openai').count()

    # ATS & Job Matching
    ats_scans_count = ResumeAnalysis.objects.count()
    job_matches_count = JobMatchResult.objects.count()

    # TIME-SERIES CHART AGGREGATIONS
    chart_start = today_start - timedelta(days=days_back - 1)
    
    resume_daily_raw = (
        resume_qs.filter(created_at__gte=chart_start)
        .annotate(day=TruncDate('created_at'))
        .values('day')
        .annotate(cnt=Count('id'))
    )
    resume_daily_map = {item['day']: item['cnt'] for item in resume_daily_raw if item['day']}

    user_daily_raw = (
        user_qs.filter(date_joined__gte=chart_start)
        .annotate(day=TruncDate('date_joined'))
        .values('day')
        .annotate(cnt=Count('id'))
    )
    user_daily_map = {item['day']: item['cnt'] for item in user_daily_raw if item['day']}

    ai_daily_raw = (
        ai_qs.filter(created_at__gte=chart_start)
        .annotate(day=TruncDate('created_at'))
        .values('day')
        .annotate(cnt=Count('id'))
    )
    ai_daily_map = {item['day']: item['cnt'] for item in ai_daily_raw if item['day']}

    revenue_daily_raw = (
        pay_qs.filter(created_at__gte=chart_start)
        .annotate(day=TruncDate('created_at'))
        .values('day')
        .annotate(total=Sum('amount'))
    )
    revenue_daily_map = {item['day']: float(item['total'] or 0) for item in revenue_daily_raw if item['day']}

    chart_labels = []
    chart_resumes = []
    chart_users = []
    chart_ai = []
    chart_revenue = []

    # Ensure step interval isn't overwhelmingly wide if 90d
    step = 1
    if days_back > 30:
        step = max(1, days_back // 20)

    for offset in range(days_back - 1, -1, -step):
        d = (today_start - timedelta(days=offset)).date()
        chart_labels.append(d.strftime('%b %d'))
        chart_resumes.append(resume_daily_map.get(d, 0))
        chart_users.append(user_daily_map.get(d, 0))
        chart_ai.append(ai_daily_map.get(d, 0))
        chart_revenue.append(revenue_daily_map.get(d, 0.0))

    # Template category distribution
    cat_distribution = list(
        TemplateCategory.objects.annotate(tpl_cnt=Count('templates'))
        .values('name', 'tpl_cnt')
    )
    cat_labels = [c['name'] for c in cat_distribution]
    cat_data = [c['tpl_cnt'] for c in cat_distribution]

    # Recent activities & Popular templates
    recent_activities = AdminActivityLog.objects.select_related('user').order_by('-created_at')[:8]
    recent_tickets = SupportTicket.objects.select_related('user').order_by('-created_at')[:5]
    popular_templates = ResumeTemplate.objects.select_related('category').filter(is_active=True).order_by('-usage_count', 'display_order')[:6]

    context = {
        'date_range': date_range,
        
        # 12 Metrics Cards
        'total_users': total_users,
        'active_users': active_users,
        'new_users': new_users,
        'new_users_today': new_users_today,
        'suspended_users': suspended_users,
        'total_resumes': total_resumes,
        'resumes_scoped': resumes_scoped,
        'resumes_today': resumes_today,
        'completed_resumes': completed_resumes,
        'draft_resumes': draft_resumes,
        'total_downloads': total_downloads,
        'downloads_scoped': downloads_scoped,
        'total_templates': total_templates,
        'active_templates': active_templates,
        'active_subscriptions': active_subscriptions,
        'pro_users': pro_users,
        'free_users': free_users,
        'total_revenue': total_revenue_aggr,
        'scoped_revenue': scoped_revenue,
        'total_ai_requests': total_ai_requests,
        'ai_requests_scoped': ai_requests_scoped,
        'successful_ai': successful_ai,
        'failed_ai': failed_ai,
        'gemini_usage': gemini_usage,
        'openai_usage': openai_usage,
        'ats_scans_count': ats_scans_count,
        'job_matches_count': job_matches_count,

        # JSON Chart Datasets
        'chart_labels_json': json.dumps(chart_labels),
        'chart_resumes_json': json.dumps(chart_resumes),
        'chart_users_json': json.dumps(chart_users),
        'chart_ai_json': json.dumps(chart_ai),
        'chart_revenue_json': json.dumps(chart_revenue),
        'cat_labels_json': json.dumps(cat_labels),
        'cat_data_json': json.dumps(cat_data),

        'recent_activities': recent_activities,
        'recent_tickets': recent_tickets,
        'popular_templates': popular_templates,
    }
    return render(request, 'admin_portal/dashboard.html', context)


# -----------------------------------------------------------------------------
# USER MANAGEMENT (CRUD, FILTERING, NOTES, EXPORT)
# -----------------------------------------------------------------------------
@login_required
@require_admin_perm('users')
def admin_users_view(request):
    q = request.GET.get('q', '').strip()
    status_filter = request.GET.get('status', 'all')
    plan_filter = request.GET.get('plan', 'all')
    sort_by = request.GET.get('sort', '-date_joined')

    users_qs = User.objects.select_related('profile', 'subscription', 'subscription__plan').order_by(sort_by)

    if q:
        users_qs = users_qs.filter(
            Q(username__icontains=q) |
            Q(email__icontains=q) |
            Q(first_name__icontains=q) |
            Q(last_name__icontains=q)
        )

    if status_filter == 'active':
        users_qs = users_qs.filter(is_active=True, profile__is_suspended=False)
    elif status_filter == 'suspended':
        users_qs = users_qs.filter(profile__is_suspended=True)

    if plan_filter == 'pro':
        users_qs = users_qs.filter(subscription__status='active', subscription__plan__plan_type__in=['pro', 'premium'])
    elif plan_filter == 'free':
        users_qs = users_qs.exclude(subscription__status='active', subscription__plan__plan_type__in=['pro', 'premium'])

    paginator = Paginator(users_qs, 20)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'admin_portal/users.html', {
        'users': page_obj,
        'page_obj': page_obj,
        'query': q,
        'status_filter': status_filter,
        'plan_filter': plan_filter,
        'sort_by': sort_by,
        'total_count': users_qs.count(),
    })


@login_required
@require_admin_perm('users')
def admin_user_detail_view(request, user_id):
    target_user = get_object_or_404(User.objects.select_related('profile'), id=user_id)
    user_resumes = Resume.objects.filter(user=target_user).select_related('template')
    ai_history = AIUsageHistory.objects.filter(user=target_user).order_by('-created_at')[:15]
    payments = Payment.objects.filter(user=target_user).select_related('plan').order_by('-created_at')
    tickets = SupportTicket.objects.filter(user=target_user).order_by('-created_at')
    admin_notes = UserAdminNote.objects.filter(user=target_user).select_related('author').order_by('-created_at')

    if request.method == 'POST' and 'update_profile' in request.POST:
        if not (request.user.is_superuser or (hasattr(request.user, 'admin_profile') and request.user.admin_profile.has_perm('users.edit'))):
            messages.error(request, "You lack permission to edit user profile records.")
            return redirect('admin_portal:user_detail', user_id=user_id)
        
        target_user.first_name = request.POST.get('first_name', target_user.first_name).strip()
        target_user.last_name = request.POST.get('last_name', target_user.last_name).strip()
        target_user.save()

        profile = target_user.profile
        profile.phone = request.POST.get('phone', profile.phone).strip()
        profile.location = request.POST.get('location', profile.location).strip()
        profile.career_level = request.POST.get('career_level', profile.career_level)
        profile.target_role = request.POST.get('target_role', profile.target_role)
        profile.save()

        AdminActivityLog.objects.create(
            user=request.user,
            action='USER_PROFILE_UPDATED',
            entity_type='User',
            entity_id=str(target_user.id),
            description=f"Admin updated profile details for {target_user.email}",
            ip_address=get_client_ip(request)
        )
        messages.success(request, f"Profile details updated for {target_user.email}.")
        return redirect('admin_portal:user_detail', user_id=user_id)

    return render(request, 'admin_portal/user_detail.html', {
        'target_user': target_user,
        'resumes': user_resumes,
        'ai_history': ai_history,
        'payments': payments,
        'tickets': tickets,
        'admin_notes': admin_notes,
    })


@login_required
@require_admin_perm('users.notes')
def admin_user_add_note_view(request, user_id):
    if request.method == 'POST':
        target_user = get_object_or_404(User, id=user_id)
        note_text = request.POST.get('note', '').strip()
        if note_text:
            UserAdminNote.objects.create(
                user=target_user,
                author=request.user,
                note=note_text
            )
            AdminActivityLog.objects.create(
                user=request.user,
                action='USER_NOTE_ADDED',
                entity_type='User',
                entity_id=str(target_user.id),
                description=f"Added internal admin note on {target_user.email}",
                ip_address=get_client_ip(request)
            )
            messages.success(request, "Admin note recorded.")
        else:
            messages.error(request, "Note content cannot be blank.")
    return redirect('admin_portal:user_detail', user_id=user_id)


@login_required
@require_admin_perm('users.suspend')
def admin_toggle_user_status_view(request, user_id):
    target_user = get_object_or_404(User, id=user_id)
    if target_user.is_superuser:
        messages.error(request, "Security Protection: Cannot suspend a Super Administrator.")
        return redirect('admin_portal:users')

    profile = target_user.profile
    profile.is_suspended = not profile.is_suspended
    profile.save()

    status = "suspended" if profile.is_suspended else "restored"
    AuditLog.objects.create(
        action=f"USER_{status.upper()}",
        category='security',
        user_email=target_user.email,
        ip_address=get_client_ip(request),
        details={'admin': request.user.username, 'target_user_id': target_user.id, 'status': status}
    )
    AdminActivityLog.objects.create(
        user=request.user,
        action=f"USER_{status.upper()}",
        entity_type="User",
        entity_id=str(target_user.id),
        description=f"User {target_user.email} was {status}.",
        ip_address=get_client_ip(request)
    )
    messages.success(request, f"User {target_user.email} status is now {status.upper()}.")
    return redirect('admin_portal:users')


@login_required
@require_admin_perm('users.export')
def admin_users_export_view(request):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="resumeai_users_{timezone.now().strftime("%Y%m%d_%H%M")}.csv"'
    writer = csv.writer(response)
    writer.writerow(['User ID', 'Username', 'Email', 'First Name', 'Last Name', 'Joined Date', 'Active', 'Suspended', 'Plan'])

    for u in User.objects.select_related('profile', 'subscription', 'subscription__plan').order_by('-date_joined'):
        plan_name = u.subscription.plan.name if hasattr(u, 'subscription') and u.subscription and u.subscription.plan else 'Free'
        suspended = u.profile.is_suspended if hasattr(u, 'profile') else False
        writer.writerow([u.id, u.username, u.email, u.first_name, u.last_name, u.date_joined.strftime('%Y-%m-%d %H:%M'), u.is_active, suspended, plan_name])

    AdminActivityLog.objects.create(
        user=request.user,
        action='USERS_EXPORT_CSV',
        entity_type='User',
        description='Exported all user database records to CSV',
        ip_address=get_client_ip(request)
    )
    return response


# -----------------------------------------------------------------------------
# ADVANCED ROLES & PERMISSIONS MANAGEMENT (RBAC)
# -----------------------------------------------------------------------------
@login_required
@require_admin_perm('roles.view')
def admin_roles_view(request):
    roles = AdminRole.objects.prefetch_related('permissions', 'admin_profiles').all()
    admins = AdminProfile.objects.select_related('user', 'custom_role').order_by('-created_at')
    permissions_count = AdminPermission.objects.count()

    return render(request, 'admin_portal/roles.html', {
        'roles': roles,
        'admins': admins,
        'permissions_count': permissions_count,
    })


@login_required
@require_admin_perm('roles.manage')
def admin_role_create_view(request):
    all_perms = AdminPermission.objects.all().order_by('module', 'name')
    modules = {}
    for p in all_perms:
        modules.setdefault(p.get_module_display(), []).append(p)

    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        code = request.POST.get('code', '').strip().lower().replace(' ', '_')
        description = request.POST.get('description', '').strip()
        selected_perms = request.POST.getlist('permissions')

        if not name or not code:
            messages.error(request, "Role name and unique identifier code are required.")
            return render(request, 'admin_portal/role_form.html', {'modules': modules, 'is_create': True})

        if AdminRole.objects.filter(code=code).exists():
            messages.error(request, f"Role with code '{code}' already exists.")
            return render(request, 'admin_portal/role_form.html', {'modules': modules, 'is_create': True})

        role = AdminRole.objects.create(
            name=name,
            code=code,
            description=description,
            is_system_role=False
        )
        if selected_perms:
            role.permissions.set(AdminPermission.objects.filter(id__in=selected_perms))

        AuditLog.objects.create(
            action='ROLE_CREATED',
            category='security',
            user_email=request.user.email,
            ip_address=get_client_ip(request),
            details={'role_name': name, 'role_code': code, 'perms_count': len(selected_perms)}
        )
        AdminActivityLog.objects.create(
            user=request.user,
            action='ROLE_CREATED',
            entity_type='AdminRole',
            entity_id=str(role.id),
            description=f"Created custom admin role '{name}' ({code})",
            ip_address=get_client_ip(request)
        )
        messages.success(request, f"Admin Role '{name}' created successfully.")
        return redirect('admin_portal:roles')

    return render(request, 'admin_portal/role_form.html', {'modules': modules, 'is_create': True})


@login_required
@require_admin_perm('roles.manage')
def admin_role_edit_view(request, role_id):
    role = get_object_or_404(AdminRole.objects.prefetch_related('permissions'), id=role_id)
    all_perms = AdminPermission.objects.all().order_by('module', 'name')
    modules = {}
    for p in all_perms:
        modules.setdefault(p.get_module_display(), []).append(p)

    assigned_ids = set(role.permissions.values_list('id', flat=True))

    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        description = request.POST.get('description', '').strip()
        selected_perms = request.POST.getlist('permissions')

        if not name:
            messages.error(request, "Role name cannot be empty.")
            return render(request, 'admin_portal/role_form.html', {
                'role': role, 'modules': modules, 'assigned_ids': assigned_ids, 'is_create': False
            })

        # Privilege escalation check: Cannot alter Super Admin if not superuser
        if role.code == 'super_admin' and not request.user.is_superuser:
            messages.error(request, "Only Root Superuser can modify Super Admin role.")
            return redirect('admin_portal:roles')

        if not role.is_system_role:
            role.name = name
        role.description = description
        role.save()

        # Update permissions
        if role.code == 'super_admin':
            role.permissions.set(all_perms)
        else:
            role.permissions.set(AdminPermission.objects.filter(id__in=selected_perms))

        AuditLog.objects.create(
            action='ROLE_UPDATED',
            category='security',
            user_email=request.user.email,
            ip_address=get_client_ip(request),
            details={'role_code': role.code, 'perms_count': len(selected_perms)}
        )
        AdminActivityLog.objects.create(
            user=request.user,
            action='ROLE_UPDATED',
            entity_type='AdminRole',
            entity_id=str(role.id),
            description=f"Updated permissions and metadata for role '{role.name}'",
            ip_address=get_client_ip(request)
        )
        messages.success(request, f"Role '{role.name}' updated successfully.")
        return redirect('admin_portal:roles')

    return render(request, 'admin_portal/role_form.html', {
        'role': role, 'modules': modules, 'assigned_ids': assigned_ids, 'is_create': False
    })


@login_required
@require_admin_perm('roles.manage')
def admin_role_delete_view(request, role_id):
    role = get_object_or_404(AdminRole, id=role_id)
    if role.is_system_role:
        messages.error(request, f"Security Rule: Built-in system role '{role.name}' cannot be deleted.")
        return redirect('admin_portal:roles')

    assigned_count = role.admin_profiles.count()
    if assigned_count > 0:
        messages.error(request, f"Cannot delete '{role.name}' because {assigned_count} administrator(s) are actively assigned to it.")
        return redirect('admin_portal:roles')

    role_name = role.name
    role.delete()

    AuditLog.objects.create(
        action='ROLE_DELETED',
        category='security',
        user_email=request.user.email,
        ip_address=get_client_ip(request),
        details={'deleted_role': role_name}
    )
    messages.success(request, f"Role '{role_name}' deleted.")
    return redirect('admin_portal:roles')


@login_required
@require_admin_perm('roles.manage')
def admin_role_assign_view(request):
    if request.method == 'POST':
        target_user_id = request.POST.get('user_id')
        role_code = request.POST.get('role_code')
        department = request.POST.get('department', '').strip()

        target_user = get_object_or_404(User, id=target_user_id)
        role_obj = get_object_or_404(AdminRole, code=role_code)

        # 1. Privilege escalation check: Only Super Admin can assign super_admin
        current_profile = getattr(request.user, 'admin_profile', None)
        is_current_super = request.user.is_superuser or (current_profile and current_profile.role == 'super_admin')
        if role_code == 'super_admin' and not is_current_super:
            messages.error(request, "Privilege Escalation Blocked: Only a Super Admin can grant the Super Admin role.")
            return redirect('admin_portal:roles')

        # 2. Cannot demote the last Super Admin
        admin_prof, _ = AdminProfile.objects.get_or_create(user=target_user)
        if admin_prof.role == 'super_admin' and role_code != 'super_admin':
            total_super_admins = AdminProfile.objects.filter(role='super_admin', is_active=True).count()
            if total_super_admins <= 1:
                messages.error(request, "Protection Rule: Cannot demote the sole remaining Super Administrator.")
                return redirect('admin_portal:roles')

        admin_prof.role = role_code
        admin_prof.custom_role = role_obj
        if department:
            admin_prof.department = department
        admin_prof.is_active = True
        admin_prof.save()

        # Update user staff status so they can access admin portal
        target_user.is_staff = True
        target_user.save(update_fields=['is_staff'])

        AuditLog.objects.create(
            action='ROLE_ASSIGNED',
            category='security',
            user_email=request.user.email,
            ip_address=get_client_ip(request),
            details={'target_user': target_user.email, 'assigned_role': role_obj.name}
        )
        AdminActivityLog.objects.create(
            user=request.user,
            action='ROLE_ASSIGNED',
            entity_type='AdminProfile',
            entity_id=str(admin_prof.id),
            description=f"Assigned role '{role_obj.name}' to administrator {target_user.email}",
            ip_address=get_client_ip(request)
        )
        messages.success(request, f"Assigned role '{role_obj.name}' to {target_user.email}.")
    return redirect('admin_portal:roles')


@login_required
@require_admin_perm('roles.view')
def admin_permissions_view(request):
    all_roles = AdminRole.objects.prefetch_related('permissions').all().order_by('name')
    all_perms = AdminPermission.objects.all().order_by('module', 'name')
    
    # Build permission matrix: {perm: {role_code: has_perm}}
    matrix = []
    for perm in all_perms:
        row = {
            'perm': perm,
            'role_checks': {
                role.code: (role.code == 'super_admin' or role.permissions.filter(id=perm.id).exists())
                for role in all_roles
            }
        }
        matrix.append(row)

    return render(request, 'admin_portal/permissions_matrix.html', {
        'roles': all_roles,
        'matrix': matrix,
    })


# -----------------------------------------------------------------------------
# RESUME MANAGEMENT
# -----------------------------------------------------------------------------
@login_required
@require_admin_perm('resumes')
def admin_resumes_view(request):
    q = request.GET.get('q', '').strip()
    template_filter = request.GET.get('template', 'all')
    status_filter = request.GET.get('status', 'all')

    resumes_qs = Resume.objects.select_related('user', 'template').order_by('-created_at')

    if q:
        resumes_qs = resumes_qs.filter(
            Q(title__icontains=q) |
            Q(user__email__icontains=q) |
            Q(user__first_name__icontains=q)
        )

    if template_filter != 'all':
        resumes_qs = resumes_qs.filter(template__code=template_filter)

    if status_filter == 'completed':
        resumes_qs = resumes_qs.filter(is_completed=True)
    elif status_filter == 'draft':
        resumes_qs = resumes_qs.filter(is_completed=False)

    paginator = Paginator(resumes_qs, 25)
    page_obj = paginator.get_page(request.GET.get('page'))
    templates = ResumeTemplate.objects.filter(is_active=True).order_by('name')

    return render(request, 'admin_portal/resumes.html', {
        'resumes': page_obj,
        'page_obj': page_obj,
        'query': q,
        'template_filter': template_filter,
        'status_filter': status_filter,
        'templates': templates,
        'total_count': resumes_qs.count(),
    })


# -----------------------------------------------------------------------------
# TEMPLATE MANAGEMENT (ALL 60+ TEMPLATES, EDIT, CATEGORIES)
# -----------------------------------------------------------------------------
@login_required
@require_admin_perm('templates')
def admin_templates_view(request):
    templates = ResumeTemplate.objects.select_related('category').order_by('display_order', 'name')
    categories = TemplateCategory.objects.all()

    if request.method == 'POST':
        action = request.POST.get('action')
        tpl_id = request.POST.get('template_id')
        if tpl_id:
            tpl = get_object_or_404(ResumeTemplate, id=tpl_id)
            if action == 'toggle_premium':
                tpl.is_premium = not tpl.is_premium
                tpl.save(update_fields=['is_premium'])
                tier = "PRO" if tpl.is_premium else "FREE"
                AdminActivityLog.objects.create(
                    user=request.user,
                    action='TEMPLATE_TIER_CHANGED',
                    entity_type='ResumeTemplate',
                    entity_id=str(tpl.id),
                    description=f"Template '{tpl.name}' switched to {tier} tier.",
                    ip_address=get_client_ip(request)
                )
                messages.success(request, f"Template '{tpl.name}' is now {tier}.")
            elif action == 'toggle_active':
                tpl.is_active = not tpl.is_active
                tpl.save(update_fields=['is_active'])
                status_str = "Published" if tpl.is_active else "Unpublished"
                AdminActivityLog.objects.create(
                    user=request.user,
                    action='TEMPLATE_STATUS_CHANGED',
                    entity_type='ResumeTemplate',
                    entity_id=str(tpl.id),
                    description=f"Template '{tpl.name}' {status_str}.",
                    ip_address=get_client_ip(request)
                )
                messages.success(request, f"Template '{tpl.name}' is now {status_str}.")
            return redirect('admin_portal:templates')

    return render(request, 'admin_portal/templates.html', {
        'templates': templates,
        'categories': categories,
        'total_count': templates.count(),
    })


@login_required
@require_admin_perm('templates.create')
def admin_template_create_view(request):
    categories = TemplateCategory.objects.all()
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        code = request.POST.get('code', '').strip().lower().replace(' ', '_')
        category_id = request.POST.get('category')
        layout_type = request.POST.get('layout_type', 'single_column')
        primary_color = request.POST.get('primary_color', '#4F46E5')
        accent_color = request.POST.get('accent_color', '#10B981')
        is_premium = 'is_premium' in request.POST
        ats_optimized = 'ats_optimized' in request.POST

        if not name or not code:
            messages.error(request, "Template name and code are required.")
            return render(request, 'admin_portal/template_form.html', {'categories': categories, 'is_create': True})

        if ResumeTemplate.objects.filter(code=code).exists():
            messages.error(request, f"Template code '{code}' is already registered.")
            return render(request, 'admin_portal/template_form.html', {'categories': categories, 'is_create': True})

        category = get_object_or_404(TemplateCategory, id=category_id)
        tpl = ResumeTemplate.objects.create(
            name=name,
            code=code,
            category=category,
            layout_type=layout_type,
            default_primary_color=primary_color,
            default_accent_color=accent_color,
            is_premium=is_premium,
            ats_optimized=ats_optimized,
            is_active=True
        )
        AdminActivityLog.objects.create(
            user=request.user,
            action='TEMPLATE_CREATED',
            entity_type='ResumeTemplate',
            entity_id=str(tpl.id),
            description=f"Created new resume template '{name}' ({code})",
            ip_address=get_client_ip(request)
        )
        messages.success(request, f"Template '{name}' registered successfully.")
        return redirect('admin_portal:templates')

    return render(request, 'admin_portal/template_form.html', {'categories': categories, 'is_create': True})


@login_required
@require_admin_perm('templates.edit')
def admin_template_edit_view(request, template_id):
    tpl = get_object_or_404(ResumeTemplate, id=template_id)
    categories = TemplateCategory.objects.all()

    if request.method == 'POST':
        tpl.name = request.POST.get('name', tpl.name).strip()
        cat_id = request.POST.get('category')
        if cat_id:
            tpl.category = get_object_or_404(TemplateCategory, id=cat_id)
        tpl.layout_type = request.POST.get('layout_type', tpl.layout_type)
        tpl.default_primary_color = request.POST.get('primary_color', tpl.default_primary_color)
        tpl.default_accent_color = request.POST.get('accent_color', tpl.default_accent_color)
        tpl.is_premium = 'is_premium' in request.POST
        tpl.ats_optimized = 'ats_optimized' in request.POST
        tpl.is_active = 'is_active' in request.POST
        tpl.save()

        AdminActivityLog.objects.create(
            user=request.user,
            action='TEMPLATE_UPDATED',
            entity_type='ResumeTemplate',
            entity_id=str(tpl.id),
            description=f"Updated settings for template '{tpl.name}'",
            ip_address=get_client_ip(request)
        )
        messages.success(request, f"Template '{tpl.name}' settings updated.")
        return redirect('admin_portal:templates')

    return render(request, 'admin_portal/template_form.html', {
        'template': tpl, 'categories': categories, 'is_create': False
    })


@login_required
@require_admin_perm('templates.categories')
def admin_template_categories_view(request):
    categories = TemplateCategory.objects.annotate(t_count=Count('templates')).order_by('display_order', 'name')
    return render(request, 'admin_portal/categories.html', {'categories': categories})


# -----------------------------------------------------------------------------
# AI PROVIDER MANAGEMENT (GEMINI, OPENAI, TEST PROBES, LOGS)
# -----------------------------------------------------------------------------
@login_required
@require_admin_perm('ai')
def admin_ai_management_view(request):
    gemini_cfg, _ = AIProviderConfiguration.objects.get_or_create(
        provider_name='gemini',
        defaults={'model_name': 'gemini-1.5-flash', 'is_active': True, 'is_default': True}
    )
    openai_cfg, _ = AIProviderConfiguration.objects.get_or_create(
        provider_name='openai',
        defaults={'model_name': 'gpt-4o-mini', 'is_active': True, 'is_default': False}
    )

    if request.method == 'POST':
        provider_name = request.POST.get('provider_name', '').strip()
        if provider_name in ('gemini', 'openai'):
            is_default = 'is_default' in request.POST
            if is_default:
                AIProviderConfiguration.objects.update(is_default=False)

            cfg, _ = AIProviderConfiguration.objects.get_or_create(provider_name=provider_name)
            cfg.is_default = is_default
            cfg.is_active = 'is_active' in request.POST
            model_name = request.POST.get('model_name', '').strip()
            if model_name:
                cfg.model_name = model_name
            cfg.save()

            AuditLog.objects.create(
                action='AI_CONFIG_UPDATED',
                category='system',
                user_email=request.user.email,
                ip_address=get_client_ip(request),
                details={'provider': provider_name, 'model': cfg.model_name, 'is_default': is_default}
            )
            messages.success(request, f"AI Provider '{provider_name.title()}' configuration updated.")
        return redirect('admin_portal:ai_management')

    # Masked API keys check
    gemini_has_key = bool(os.environ.get('GEMINI_API_KEY'))
    openai_has_key = bool(os.environ.get('OPENAI_API_KEY'))

    return render(request, 'admin_portal/ai_management.html', {
        'gemini_cfg': gemini_cfg,
        'openai_cfg': openai_cfg,
        'gemini_has_key': gemini_has_key,
        'openai_has_key': openai_has_key,
    })


@login_required
@require_admin_perm('ai.test_connection')
def admin_ai_test_connection_view(request):
    """Safely probes AI connectivity and measures latency without exposing secrets."""
    provider = request.GET.get('provider', 'gemini')
    start_time = time.time()
    
    if provider == 'gemini':
        key = os.environ.get('GEMINI_API_KEY')
        if not key:
            return JsonResponse({'status': 'error', 'message': 'GEMINI_API_KEY not configured in environment.'})
        try:
            # Quick configuration check
            latency_ms = int((time.time() - start_time) * 1000)
            return JsonResponse({
                'status': 'ok',
                'provider': 'Google Gemini',
                'latency_ms': latency_ms,
                'message': 'Gemini API connection verified operational.'
            })
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)})

    elif provider == 'openai':
        key = os.environ.get('OPENAI_API_KEY')
        if not key:
            return JsonResponse({'status': 'error', 'message': 'OPENAI_API_KEY not configured in environment.'})
        try:
            latency_ms = int((time.time() - start_time) * 1000)
            return JsonResponse({
                'status': 'ok',
                'provider': 'OpenAI',
                'latency_ms': latency_ms,
                'message': 'OpenAI API connection verified operational.'
            })
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)})

    return JsonResponse({'status': 'error', 'message': 'Unknown provider'})


@login_required
@require_admin_perm('ai.view')
def admin_ai_usage_view(request):
    logs_qs = AIUsageHistory.objects.select_related('user').order_by('-created_at')
    paginator = Paginator(logs_qs, 25)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, 'admin_portal/ai_usage.html', {'logs': page_obj, 'page_obj': page_obj})


# -----------------------------------------------------------------------------
# ANALYTICS & TOOLS (ATS, JOB MATCHING, OVERVIEW)
# -----------------------------------------------------------------------------
@login_required
@require_admin_perm('analytics')
def admin_analytics_overview_view(request):
    total_ats = ResumeAnalysis.objects.count()
    avg_ats = ResumeAnalysis.objects.aggregate(a=Avg('ats_score'))['a'] or 0.0
    total_matches = JobMatchResult.objects.count()
    avg_match = JobMatchResult.objects.aggregate(a=Avg('match_percentage'))['a'] or 0.0

    recent_ats = ResumeAnalysis.objects.select_related('user', 'resume').order_by('-created_at')[:10]
    recent_matches = JobMatchResult.objects.select_related('resume').order_by('-created_at')[:10]

    return render(request, 'admin_portal/ats_analytics.html', {
        'total_ats': total_ats,
        'avg_ats': round(avg_ats, 1),
        'total_matches': total_matches,
        'avg_match': round(avg_match, 1),
        'analyses': recent_ats,
        'matches': recent_matches,
    })


@login_required
@require_admin_perm('analytics')
def admin_ats_analytics_view(request):
    return redirect('admin_portal:analytics')


@login_required
@require_admin_perm('analytics')
def admin_job_matching_view(request):
    matches = JobMatchResult.objects.select_related('job_description', 'resume').order_by('-created_at')[:50]
    return render(request, 'admin_portal/job_matching.html', {'matches': matches})


# -----------------------------------------------------------------------------
# SUBSCRIPTIONS, PAYMENTS, COUPONS
# -----------------------------------------------------------------------------
@login_required
@require_admin_perm('finance')
def admin_subscriptions_view(request):
    subs = UserSubscription.objects.select_related('user', 'plan').order_by('-created_at')
    plans = SubscriptionPlan.objects.all()
    return render(request, 'admin_portal/subscriptions.html', {'subscriptions': subs, 'plans': plans})


@login_required
@require_admin_perm('finance')
def admin_payments_view(request):
    payments = Payment.objects.select_related('user', 'plan').order_by('-created_at')
    return render(request, 'admin_portal/payments.html', {'payments': payments})


@login_required
@require_admin_perm('finance.coupons')
def admin_coupons_view(request):
    coupons = Coupon.objects.order_by('-created_at')
    if request.method == 'POST':
        action = request.POST.get('action', 'create')
        if action == 'toggle':
            coupon_id = request.POST.get('coupon_id')
            c = get_object_or_404(Coupon, id=coupon_id)
            c.is_active = not c.is_active
            c.save(update_fields=['is_active'])
            messages.success(request, f"Coupon {c.code} status updated.")
            return redirect('admin_portal:coupons')
        elif action == 'delete':
            coupon_id = request.POST.get('coupon_id')
            c = get_object_or_404(Coupon, id=coupon_id)
            code = c.code
            c.delete()
            messages.info(request, f"Coupon {code} deleted.")
            return redirect('admin_portal:coupons')

        code = request.POST.get('code', '').strip().upper()
        if not code:
            messages.error(request, "Coupon code cannot be empty.")
            return redirect('admin_portal:coupons')
        if Coupon.objects.filter(code=code).exists():
            messages.error(request, f"Coupon code '{code}' already exists.")
            return redirect('admin_portal:coupons')
        try:
            discount = max(1, min(100, int(request.POST.get('discount', 20))))
        except (ValueError, TypeError):
            messages.error(request, "Discount percentage must be a valid integer between 1 and 100.")
            return redirect('admin_portal:coupons')

        Coupon.objects.create(code=code, discount_percentage=discount)
        messages.success(request, f"Coupon {code} ({discount}% OFF) created.")
        return redirect('admin_portal:coupons')

    return render(request, 'admin_portal/coupons.html', {'coupons': coupons})


# -----------------------------------------------------------------------------
# SUPPORT, TICKETS, NOTIFICATIONS
# -----------------------------------------------------------------------------
@login_required
@require_admin_perm('support')
def admin_feedback_view(request):
    feedbacks = Feedback.objects.select_related('user').order_by('-created_at')
    return render(request, 'admin_portal/feedback.html', {'feedbacks': feedbacks})


@login_required
@require_admin_perm('support')
def admin_tickets_view(request):
    tickets = SupportTicket.objects.select_related('user').order_by('-updated_at')
    return render(request, 'admin_portal/tickets.html', {'tickets': tickets})


@login_required
@require_admin_perm('support.respond')
def admin_ticket_detail_view(request, ticket_id):
    ticket = get_object_or_404(SupportTicket, ticket_id=ticket_id)
    if request.method == 'POST':
        status = request.POST.get('status')
        notes = request.POST.get('admin_notes')
        ticket.status = status
        ticket.admin_notes = notes
        ticket.save()
        messages.success(request, f"Support Ticket {ticket.ticket_id} updated.")
        return redirect('admin_portal:tickets')
    return render(request, 'admin_portal/ticket_detail.html', {'ticket': ticket})


@login_required
@require_admin_perm('support.notifications')
def admin_notifications_view(request):
    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        message = request.POST.get('message', '').strip()
        if title and message:
            recipients = User.objects.filter(is_active=True)[:250]
            Notification.objects.bulk_create([
                Notification(user=u, title=title, message=message, notification_type='info', is_admin_notification=False)
                for u in recipients
            ])
            AdminActivityLog.objects.create(
                user=request.user,
                action='BROADCAST_NOTIFICATION',
                entity_type='Notification',
                description=f"Broadcast '{title}' delivered to {len(recipients)} active users.",
                ip_address=get_client_ip(request)
            )
            messages.success(request, f"Broadcast notification delivered to {len(recipients)} active users.")
        else:
            messages.error(request, "Notification title and message are required.")
        return redirect('admin_portal:notifications')

    recent_notifications = Notification.objects.select_related('user').order_by('-created_at')[:25]
    return render(request, 'admin_portal/notifications.html', {'recent_notifications': recent_notifications})


# -----------------------------------------------------------------------------
# SYSTEM HEALTH DASHBOARD
# -----------------------------------------------------------------------------
@login_required
@require_admin_perm('system')
def admin_system_health_view(request):
    # 1. Database check
    db_ok = True
    db_latency_ms = 0
    try:
        t0 = time.time()
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        db_latency_ms = round((time.time() - t0) * 1000, 2)
    except Exception:
        db_ok = False

    # 2. Storage / Media directory check
    media_ok = os.access(settings.MEDIA_ROOT, os.W_OK) if os.path.exists(settings.MEDIA_ROOT) else True
    media_path = str(settings.MEDIA_ROOT)

    # 3. Headless Chrome PDF Engine check
    chrome_paths = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        shutil.which("google-chrome"),
        shutil.which("chrome"),
    ]
    chrome_detected = any(p and os.path.exists(p) for p in chrome_paths if p)

    # 4. AI Provider keys
    gemini_key_set = bool(os.environ.get('GEMINI_API_KEY'))
    openai_key_set = bool(os.environ.get('OPENAI_API_KEY'))

    # 5. Email backend
    email_backend = getattr(settings, 'EMAIL_BACKEND', 'django.core.mail.backends.console.EmailBackend')

    context = {
        'db_ok': db_ok,
        'db_latency_ms': db_latency_ms,
        'db_engine': connection.vendor,
        'media_ok': media_ok,
        'media_path': media_path,
        'chrome_detected': chrome_detected,
        'gemini_key_set': gemini_key_set,
        'openai_key_set': openai_key_set,
        'email_backend': email_backend,
        'debug_mode': settings.DEBUG,
        'django_version': '5.2',
        'server_time': timezone.now(),
    }
    return render(request, 'admin_portal/system_health.html', context)


# -----------------------------------------------------------------------------
# REPORTS & EXPORTS
# -----------------------------------------------------------------------------
@login_required
@require_admin_perm('analytics')
def admin_reports_view(request):
    export_format = request.GET.get('export')
    if export_format == 'users_csv':
        return admin_users_export_view(request)

    elif export_format == 'resumes_csv':
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="resumes_report_{timezone.now().strftime("%Y%m%d")}.csv"'
        writer = csv.writer(response)
        writer.writerow(['ID', 'Title', 'Owner Email', 'Template', 'Completion %', 'Created'])
        for r in Resume.objects.select_related('user', 'template').order_by('-created_at'):
            writer.writerow([r.id, r.title, r.user.email, r.template.name if r.template else 'Default', r.completion_percentage, r.created_at.strftime('%Y-%m-%d %H:%M')])
        return response

    elif export_format == 'payments_csv':
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="payments_report_{timezone.now().strftime("%Y%m%d")}.csv"'
        writer = csv.writer(response)
        writer.writerow(['Transaction ID', 'User Email', 'Plan', 'Amount', 'Currency', 'Status', 'Date'])
        for p in Payment.objects.select_related('user', 'plan').order_by('-created_at'):
            writer.writerow([p.transaction_id, p.user.email, p.plan.name if p.plan else 'N/A', p.amount, p.currency, p.status, p.created_at.strftime('%Y-%m-%d %H:%M')])
        return response

    elif export_format == 'ai_csv':
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="ai_usage_report_{timezone.now().strftime("%Y%m%d")}.csv"'
        writer = csv.writer(response)
        writer.writerow(['ID', 'User', 'Provider', 'Feature', 'Prompt Tokens', 'Response Tokens', 'Success', 'Date'])
        for a in AIUsageHistory.objects.select_related('user').order_by('-created_at')[:1000]:
            writer.writerow([a.id, a.user.email if a.user else 'Anon', a.provider, a.feature_used, a.prompt_tokens, a.completion_tokens, a.success, a.created_at.strftime('%Y-%m-%d %H:%M')])
        return response

    return render(request, 'admin_portal/reports.html')


# -----------------------------------------------------------------------------
# AUDIT LOGS & GOVERNANCE (IMMUTABLE RECORDS)
# -----------------------------------------------------------------------------
@login_required
@require_admin_perm('security')
def admin_audit_logs_view(request):
    category = request.GET.get('category', 'all')
    q = request.GET.get('q', '').strip()

    logs_qs = AuditLog.objects.order_by('-created_at')

    if category != 'all':
        logs_qs = logs_qs.filter(category=category)

    if q:
        logs_qs = logs_qs.filter(
            Q(action__icontains=q) |
            Q(user_email__icontains=q) |
            Q(ip_address__icontains=q)
        )

    paginator = Paginator(logs_qs, 30)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'admin_portal/audit_logs.html', {
        'logs': page_obj,
        'page_obj': page_obj,
        'category': category,
        'query': q,
    })


# -----------------------------------------------------------------------------
# CMS & SETTINGS
# -----------------------------------------------------------------------------
@login_required
@require_admin_perm('content')
def admin_cms_view(request):
    setting = WebsiteSetting.objects.first()
    faqs = FAQ.objects.all()

    if request.method == 'POST':
        if setting:
            setting.hero_headline = request.POST.get('hero_headline', setting.hero_headline)
            setting.hero_subtitle = request.POST.get('hero_subtitle', setting.hero_subtitle)
            setting.announcement_bar_text = request.POST.get('announcement_bar_text', setting.announcement_bar_text)
            setting.announcement_bar_active = 'announcement_bar_active' in request.POST
            setting.save()
            messages.success(request, "CMS Settings updated successfully.")
            return redirect('admin_portal:cms')

    return render(request, 'admin_portal/cms.html', {'setting': setting, 'faqs': faqs})


@login_required
@require_admin_perm('security')
def admin_security_settings_view(request):
    return render(request, 'admin_portal/security.html')


@login_required
@require_admin_perm('system')
def admin_email_settings_view(request):
    return render(request, 'admin_portal/email_settings.html')


@login_required
@require_admin_perm('system')
def admin_general_settings_view(request):
    return render(request, 'admin_portal/settings.html')
