from django.urls import path
from . import views

app_name = 'admin_portal'

urlpatterns = [
    path('', views.admin_root_redirect, name='index'),
    path('login/', views.admin_login_view, name='login'),
    path('logout/', views.admin_logout_view, name='logout'),
    path('dashboard/', views.admin_dashboard_view, name='dashboard'),
    
    # User Management
    path('users/', views.admin_users_view, name='users'),
    path('users/export/', views.admin_users_export_view, name='users_export'),
    path('users/<int:user_id>/', views.admin_user_detail_view, name='user_detail'),
    path('users/<int:user_id>/toggle-status/', views.admin_toggle_user_status_view, name='toggle_user_status'),
    path('users/<int:user_id>/add-note/', views.admin_user_add_note_view, name='user_add_note'),
    
    # Roles & Permissions Management (RBAC)
    path('roles/', views.admin_roles_view, name='roles'),
    path('roles/create/', views.admin_role_create_view, name='role_create'),
    path('roles/<int:role_id>/edit/', views.admin_role_edit_view, name='role_edit'),
    path('roles/<int:role_id>/delete/', views.admin_role_delete_view, name='role_delete'),
    path('roles/assign/', views.admin_role_assign_view, name='role_assign'),
    path('permissions/', views.admin_permissions_view, name='permissions'),
    
    # Resumes & Templates
    path('resumes/', views.admin_resumes_view, name='resumes'),
    path('templates/', views.admin_templates_view, name='templates'),
    path('templates/create/', views.admin_template_create_view, name='template_create'),
    path('templates/<int:template_id>/edit/', views.admin_template_edit_view, name='template_edit'),
    path('templates/categories/', views.admin_template_categories_view, name='template_categories'),
    
    # AI Management
    path('ai-management/', views.admin_ai_management_view, name='ai_management'),
    path('ai-test-connection/', views.admin_ai_test_connection_view, name='ai_test_connection'),
    path('ai-usage/', views.admin_ai_usage_view, name='ai_usage'),
    
    # Analytics & Tools
    path('analytics/', views.admin_analytics_overview_view, name='analytics'),
    path('ats-analytics/', views.admin_ats_analytics_view, name='ats_analytics'),
    path('job-matching/', views.admin_job_matching_view, name='job_matching'),
    
    # Subscriptions & Billing
    path('subscriptions/', views.admin_subscriptions_view, name='subscriptions'),
    path('payments/', views.admin_payments_view, name='payments'),
    path('coupons/', views.admin_coupons_view, name='coupons'),
    
    # Support & Feedback
    path('feedback/', views.admin_feedback_view, name='feedback'),
    path('tickets/', views.admin_tickets_view, name='tickets'),
    path('tickets/<str:ticket_id>/', views.admin_ticket_detail_view, name='ticket_detail'),
    path('notifications/', views.admin_notifications_view, name='notifications'),
    
    # System, Reports & Governance
    path('reports/', views.admin_reports_view, name='reports'),
    path('audit-logs/', views.admin_audit_logs_view, name='audit_logs'),
    path('system-health/', views.admin_system_health_view, name='system_health'),
    path('cms/', views.admin_cms_view, name='cms'),
    path('email-settings/', views.admin_email_settings_view, name='email_settings'),
    path('security/', views.admin_security_settings_view, name='security'),
    path('settings/', views.admin_general_settings_view, name='settings'),
]
