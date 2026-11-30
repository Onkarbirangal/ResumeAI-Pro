from django.core.management.base import BaseCommand
from apps.admin_management.models import AdminPermission, AdminRole

DEFAULT_PERMISSIONS = [
    # Dashboard
    ('dashboard.view', 'View Dashboard & Metrics', 'dashboard', 'Access main admin dashboard and top statistics'),
    
    # User Management
    ('users.view', 'View User Accounts', 'users', 'View users list and basic user details'),
    ('users.edit', 'Edit User Profiles', 'users', 'Modify permitted user profile fields'),
    ('users.suspend', 'Suspend & Activate Users', 'users', 'Toggle user active/suspended state'),
    ('users.export', 'Export Users CSV', 'users', 'Export user database records to CSV'),
    ('users.notes', 'Manage Admin Notes', 'users', 'Add and view admin notes on user records'),
    
    # Roles & Permissions
    ('roles.view', 'View Roles & Staff', 'roles', 'View list of admin roles and staff members'),
    ('roles.manage', 'Manage Admin Roles', 'roles', 'Create, update, and delete non-system roles'),
    ('permissions.manage', 'Assign Role Permissions', 'roles', 'Assign and revoke granular permissions on roles'),
    
    # Resumes
    ('resumes.view', 'View Resumes', 'resumes', 'Browse and search user resume records'),
    ('resumes.download', 'Download User Resumes', 'resumes', 'Download PDF/DOCX copies of user resumes'),
    ('resumes.export', 'Export Resumes CSV', 'resumes', 'Export resume metadata records to CSV'),
    
    # Templates
    ('templates.view', 'View Templates', 'templates', 'Browse and inspect resume templates gallery'),
    ('templates.create', 'Add New Templates', 'templates', 'Create and register new resume templates'),
    ('templates.edit', 'Edit Template Details', 'templates', 'Modify template styles, colors, and layouts'),
    ('templates.toggle_status', 'Publish / Unpublish Templates', 'templates', 'Toggle template active/inactive visibility'),
    ('templates.toggle_tier', 'Configure Free / Pro Tier', 'templates', 'Switch template between Free and Pro/Premium access'),
    ('templates.categories', 'Manage Template Categories', 'templates', 'Create and organize template categories'),
    
    # AI Management
    ('ai.view', 'View AI Analytics & Logs', 'ai', 'View AI request history, usage counts, and token analytics'),
    ('ai.manage_providers', 'Configure AI Providers', 'ai', 'Configure Gemini & OpenAI model settings'),
    ('ai.test_connection', 'Test AI Connection', 'ai', 'Send test probe to verify AI provider connectivity'),
    
    # Subscriptions & Finance
    ('finance.view', 'View Subscriptions & Payments', 'finance', 'View active plans, subscriptions, and transactions'),
    ('finance.manage_plans', 'Manage Subscription Plans', 'finance', 'Create and update subscription pricing and features'),
    ('finance.coupons', 'Manage Coupons & Discounts', 'finance', 'Create, toggle, and delete promo discount coupons'),
    ('finance.export', 'Export Payments CSV', 'finance', 'Export payment and transaction records to CSV'),
    
    # Support & Feedback
    ('support.view', 'View Support Tickets & Feedback', 'support', 'View user feedback and support tickets'),
    ('support.respond', 'Reply & Update Tickets', 'support', 'Update ticket statuses, assign agents, and add internal notes'),
    ('support.notifications', 'Send Broadcast Notifications', 'support', 'Send in-app notifications and announcements to users'),
    
    # CMS & Content
    ('content.view', 'View CMS Content', 'content', 'Inspect public site content and FAQs'),
    ('content.manage', 'Manage CMS Pages & FAQs', 'content', 'Update hero texts, announcement banners, and FAQs'),
    
    # Analytics & Reports
    ('analytics.view', 'View Advanced Analytics', 'analytics', 'View ATS scoring, Job Matcher, and platform metrics'),
    ('analytics.export', 'Export Reports', 'analytics', 'Export aggregated system and business reports'),
    
    # Security & Audit
    ('security.view_logs', 'View Audit & Activity Logs', 'security', 'View security events and administrator audit logs'),
    ('security.manage_settings', 'Manage Security Settings', 'security', 'Configure authentication and security policies'),
    
    # System
    ('system.view_health', 'View System Health', 'system', 'Inspect server connectivity, database, and engine health'),
    ('system.manage_settings', 'Manage General Settings', 'system', 'Configure general platform settings and branding'),
]

DEFAULT_ROLES = {
    'super_admin': {
        'name': 'Super Admin',
        'description': 'Full platform control with unrestricted permissions across all modules and security settings.',
        'is_system_role': True,
        'permissions': '__all__',
    },
    'admin': {
        'name': 'Admin',
        'description': 'Standard administrator with full access to user, template, content, support, and analytics modules.',
        'is_system_role': True,
        'permissions': [
            'dashboard.view', 'users.view', 'users.edit', 'users.suspend', 'users.export', 'users.notes',
            'resumes.view', 'resumes.download', 'resumes.export',
            'templates.view', 'templates.edit', 'templates.toggle_status', 'templates.toggle_tier', 'templates.categories',
            'support.view', 'support.respond', 'support.notifications',
            'content.view', 'content.manage',
            'analytics.view', 'analytics.export',
            'finance.view', 'system.view_health',
        ],
    },
    'user_manager': {
        'name': 'User Manager',
        'description': 'Manages user accounts, profile details, suspensions, and administrative user notes.',
        'is_system_role': True,
        'permissions': [
            'dashboard.view', 'users.view', 'users.edit', 'users.suspend', 'users.export', 'users.notes',
            'resumes.view', 'analytics.view',
        ],
    },
    'template_manager': {
        'name': 'Template Manager',
        'description': 'Manages all 60+ resume templates, visual styles, categories, and Free/Pro tier status.',
        'is_system_role': True,
        'permissions': [
            'dashboard.view', 'templates.view', 'templates.create', 'templates.edit',
            'templates.toggle_status', 'templates.toggle_tier', 'templates.categories',
            'resumes.view',
        ],
    },
    'ai_manager': {
        'name': 'AI Manager',
        'description': 'Monitors AI engine requests, token costs, failure rates, and configures approved models.',
        'is_system_role': True,
        'permissions': [
            'dashboard.view', 'ai.view', 'ai.manage_providers', 'ai.test_connection',
            'analytics.view',
        ],
    },
    'finance_manager': {
        'name': 'Finance Manager',
        'description': 'Oversees subscription plans, user subscriptions, payments, transactions, and discount coupons.',
        'is_system_role': True,
        'permissions': [
            'dashboard.view', 'finance.view', 'finance.manage_plans', 'finance.coupons', 'finance.export',
            'analytics.view',
        ],
    },
    'support_agent': {
        'name': 'Support Agent',
        'description': 'Handles user inquiries, updates ticket statuses, reviews feedback, and sends notifications.',
        'is_system_role': True,
        'permissions': [
            'dashboard.view', 'support.view', 'support.respond', 'support.notifications',
            'users.view',
        ],
    },
    'content_manager': {
        'name': 'Content Manager',
        'description': 'Manages marketing CMS copy, announcement banners, FAQs, and template showcase content.',
        'is_system_role': True,
        'permissions': [
            'dashboard.view', 'content.view', 'content.manage',
            'templates.view',
        ],
    },
    'analyst': {
        'name': 'Analyst',
        'description': 'Read-only analyst role with access to dashboard KPIs, platform metrics, and report exports.',
        'is_system_role': True,
        'permissions': [
            'dashboard.view', 'analytics.view', 'analytics.export',
            'users.view', 'resumes.view', 'finance.view',
        ],
    },
}

class Command(BaseCommand):
    help = 'Seeds default granular permissions and the 9 required admin roles.'

    def handle(self, *args, **options):
        # 1. Seed Permissions
        perm_objs = {}
        for codename, name, module, desc in DEFAULT_PERMISSIONS:
            p, created = AdminPermission.objects.update_or_create(
                codename=codename,
                defaults={'name': name, 'module': module, 'description': desc}
            )
            perm_objs[codename] = p
            status = 'Created' if created else 'Updated'
            self.stdout.write(f"Permission: [{module}] {name} ({codename}) -> {status}")

        # 2. Seed Roles
        for code, data in DEFAULT_ROLES.items():
            role, created = AdminRole.objects.update_or_create(
                code=code,
                defaults={
                    'name': data['name'],
                    'description': data['description'],
                    'is_system_role': data['is_system_role'],
                }
            )
            if data['permissions'] == '__all__':
                role.permissions.set(perm_objs.values())
            else:
                assigned = [perm_objs[c] for c in data['permissions'] if c in perm_objs]
                role.permissions.set(assigned)
            role.save()
            status = 'Created' if created else 'Updated'
            self.stdout.write(f"Role: {role.name} ({code}) with {role.permissions.count()} perms -> {status}")

        self.stdout.write(self.style.SUCCESS("Successfully seeded all 9 admin roles and permissions."))
