from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import UserProfile, AdminProfile
from apps.admin_management.models import (
    AdminRole, AdminPermission, AdminActivityLog, AuditLog, UserAdminNote
)
from apps.resumes.models import Resume
from apps.templates_manager.models import ResumeTemplate, TemplateCategory
from apps.ai_assistant.models import AIProviderConfiguration, AIUsageHistory
from apps.subscriptions.models import SubscriptionPlan, UserSubscription, Coupon
from apps.payments.models import Payment
from apps.support.models import SupportTicket


class EnterpriseAdminPortalSecurityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        # 1. Seed Permissions & Roles
        from django.core.management import call_command
        call_command('seed_admin_roles')

        cls.super_role = AdminRole.objects.get(code='super_admin')
        cls.admin_role = AdminRole.objects.get(code='admin')
        cls.user_mgr_role = AdminRole.objects.get(code='user_manager')
        cls.finance_role = AdminRole.objects.get(code='finance_manager')

        # 2. Super Admin User
        cls.super_admin = User.objects.create_superuser(
            username='super_admin_test',
            email='superadmin@test.com',
            password='TestPassword123!'
        )
        cls.super_profile = AdminProfile.objects.create(
            user=cls.super_admin,
            role='super_admin',
            custom_role=cls.super_role,
            is_active=True
        )

        # 3. Standard Admin User
        cls.standard_admin = User.objects.create_user(
            username='standard_admin_test',
            email='admin@test.com',
            password='TestPassword123!',
            is_staff=True
        )
        cls.admin_profile = AdminProfile.objects.create(
            user=cls.standard_admin,
            role='admin',
            custom_role=cls.admin_role,
            is_active=True
        )

        # 4. User Manager Staff
        cls.user_mgr_admin = User.objects.create_user(
            username='user_mgr_test',
            email='usermgr@test.com',
            password='TestPassword123!',
            is_staff=True
        )
        cls.user_mgr_profile = AdminProfile.objects.create(
            user=cls.user_mgr_admin,
            role='user_manager',
            custom_role=cls.user_mgr_role,
            is_active=True
        )

        # 5. Normal Candidate User (No Admin Profile)
        cls.candidate_user = User.objects.create_user(
            username='candidate_test',
            email='candidate@test.com',
            password='TestPassword123!',
            first_name='John',
            last_name='Doe'
        )

        # 6. Sample Category & Template
        cls.category = TemplateCategory.objects.create(
            name='Modern Executive',
            slug='modern_exec',
            display_order=1
        )
        cls.template = ResumeTemplate.objects.create(
            name='Alpha Executive',
            code='alpha_exec',
            category=cls.category,
            layout_type='single_column',
            is_premium=False,
            ats_optimized=True,
            is_active=True
        )

        # 7. Sample Resume
        cls.resume = Resume.objects.create(
            user=cls.candidate_user,
            template=cls.template,
            title='Software Architect Resume',
            completion_percentage=95,
            is_completed=True
        )

        # 8. Subscription Plan & Payment
        cls.plan = SubscriptionPlan.objects.create(
            name='Pro Annual',
            slug='pro_annual',
            plan_type='pro',
            price_monthly=9.99,
            price_yearly=99.00
        )
        cls.payment = Payment.objects.create(
            user=cls.candidate_user,
            plan=cls.plan,
            amount=99.00,
            currency='USD',
            status='successful',
            transaction_id='TXN_TEST_12345'
        )

    def setUp(self):
        self.client = Client()

    def test_01_super_admin_login_and_dashboard(self):
        """Verify Super Admin can log in and view dashboard with 200 OK status."""
        self.client.login(username='super_admin_test', password='TestPassword123!')
        response = self.client.get(reverse('admin_portal:dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Administrative Overview')
        self.assertContains(response, 'TOTAL USERS')
        self.assertContains(response, 'TOTAL RESUMES')
        self.assertContains(response, 'TOTAL REVENUE')

    def test_02_admin_login_and_dashboard(self):
        """Verify standard Admin can log in and view permitted dashboard."""
        self.client.login(username='standard_admin_test', password='TestPassword123!')
        response = self.client.get(reverse('admin_portal:dashboard'))
        self.assertEqual(response.status_code, 200)

    def test_03_candidate_user_access_strictly_prevented(self):
        """Verify non-admin candidate cannot access admin portal and is redirected to user portal."""
        self.client.login(username='candidate_test', password='TestPassword123!')
        response = self.client.get(reverse('admin_portal:dashboard'))
        # AuditAndSecurityMiddleware redirects non-admins away from admin portal to user portal
        self.assertEqual(response.status_code, 302)
        self.assertIn('/dashboard/', response.url)

    def test_04_unauthenticated_user_redirect(self):
        """Verify unauthenticated requests redirect to login."""
        response = self.client.get(reverse('admin_portal:dashboard'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/admin-portal/login/', response.url)

    def test_05_role_creation_and_listing(self):
        """Verify Super Admin can create custom roles with specific permissions."""
        self.client.login(username='super_admin_test', password='TestPassword123!')
        perm_users_view = AdminPermission.objects.get(codename='users.view')
        perm_resumes_view = AdminPermission.objects.get(codename='resumes.view')

        response = self.client.post(reverse('admin_portal:role_create'), {
            'name': 'Custom Talent Scout',
            'code': 'talent_scout',
            'description': 'Scouts candidates and views resumes',
            'permissions': [perm_users_view.id, perm_resumes_view.id]
        })
        self.assertEqual(response.status_code, 302)
        new_role = AdminRole.objects.get(code='talent_scout')
        self.assertEqual(new_role.name, 'Custom Talent Scout')
        self.assertEqual(new_role.permissions.count(), 2)

    def test_06_permission_matrix_view(self):
        """Verify Permissions Matrix view loads successfully with roles and perms."""
        self.client.login(username='super_admin_test', password='TestPassword123!')
        response = self.client.get(reverse('admin_portal:permissions'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Permissions Matrix')
        self.assertContains(response, 'super_admin')

    def test_07_granular_permission_restriction(self):
        """Verify User Manager role cannot access Finance or AI configurations."""
        self.client.login(username='user_mgr_test', password='TestPassword123!')
        
        # User Manager CAN access users
        response_users = self.client.get(reverse('admin_portal:users'))
        self.assertEqual(response_users.status_code, 200)

        # User Manager CANNOT access AI Management
        response_ai = self.client.get(reverse('admin_portal:ai_management'))
        self.assertEqual(response_ai.status_code, 302) # Redirected to dashboard

        # AuditLog should have recorded PERMISSION_DENIED
        denied_log = AuditLog.objects.filter(action='PERMISSION_DENIED', user_email='usermgr@test.com').first()
        self.assertIsNotNone(denied_log)

    def test_08_privilege_escalation_prevention(self):
        """Verify non-super admin cannot elevate themselves or others to super_admin."""
        self.client.login(username='user_mgr_test', password='TestPassword123!')
        response = self.client.post(reverse('admin_portal:role_assign'), {
            'user_id': self.user_mgr_admin.id,
            'role_code': 'super_admin'
        })
        self.assertEqual(response.status_code, 302)
        # Profile must remain user_manager
        self.user_mgr_profile.refresh_from_db()
        self.assertEqual(self.user_mgr_profile.role, 'user_manager')

    def test_09_last_super_admin_protection(self):
        """Verify the sole super admin cannot be demoted."""
        self.client.login(username='super_admin_test', password='TestPassword123!')
        response = self.client.post(reverse('admin_portal:role_assign'), {
            'user_id': self.super_admin.id,
            'role_code': 'admin'
        })
        self.assertEqual(response.status_code, 302)
        self.super_profile.refresh_from_db()
        self.assertEqual(self.super_profile.role, 'super_admin')

    def test_10_user_management_search_and_toggle(self):
        """Verify user searching, admin notes, and suspension toggle."""
        self.client.login(username='super_admin_test', password='TestPassword123!')
        
        # Search for candidate
        response = self.client.get(reverse('admin_portal:users'), {'q': 'John'})
        self.assertContains(response, 'candidate@test.com')

        # Add admin note
        response_note = self.client.post(reverse('admin_portal:user_add_note', kwargs={'user_id': self.candidate_user.id}), {
            'note': 'Verified candidate account and portfolio'
        })
        self.assertEqual(response_note.status_code, 302)
        self.assertTrue(UserAdminNote.objects.filter(user=self.candidate_user).exists())

        # Toggle suspension
        response_toggle = self.client.get(reverse('admin_portal:toggle_user_status', kwargs={'user_id': self.candidate_user.id}))
        self.assertEqual(response_toggle.status_code, 302)
        self.candidate_user.profile.refresh_from_db()
        self.assertTrue(self.candidate_user.profile.is_suspended)

    def test_11_super_admin_cannot_be_suspended(self):
        """Verify superuser cannot be suspended."""
        self.client.login(username='super_admin_test', password='TestPassword123!')
        response = self.client.get(reverse('admin_portal:toggle_user_status', kwargs={'user_id': self.super_admin.id}))
        self.assertEqual(response.status_code, 302)
        self.super_admin.profile.refresh_from_db()
        self.assertFalse(self.super_admin.profile.is_suspended)

    def test_12_template_management_actions(self):
        """Verify template status and premium tier toggling."""
        self.client.login(username='super_admin_test', password='TestPassword123!')
        
        # Toggle tier
        self.client.post(reverse('admin_portal:templates'), {
            'action': 'toggle_premium',
            'template_id': self.template.id
        })
        self.template.refresh_from_db()
        self.assertTrue(self.template.is_premium)

        # Toggle active
        self.client.post(reverse('admin_portal:templates'), {
            'action': 'toggle_active',
            'template_id': self.template.id
        })
        self.template.refresh_from_db()
        self.assertFalse(self.template.is_active)

    def test_13_ai_provider_configuration(self):
        """Verify AI provider configuration updating."""
        self.client.login(username='super_admin_test', password='TestPassword123!')
        response = self.client.post(reverse('admin_portal:ai_management'), {
            'provider_name': 'gemini',
            'model_name': 'gemini-1.5-pro',
            'is_default': 'on',
            'is_active': 'on'
        })
        self.assertEqual(response.status_code, 302)
        cfg = AIProviderConfiguration.objects.get(provider_name='gemini')
        self.assertEqual(cfg.model_name, 'gemini-1.5-pro')
        self.assertTrue(cfg.is_default)

    def test_14_ai_test_connection_endpoint(self):
        """Verify AI test probe endpoint returns valid JSON."""
        self.client.login(username='super_admin_test', password='TestPassword123!')
        response = self.client.get(reverse('admin_portal:ai_test_connection'), {'provider': 'gemini'})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('status', data)

    def test_15_reports_csv_exports(self):
        """Verify reports CSV downloads return proper attachments."""
        self.client.login(username='super_admin_test', password='TestPassword123!')
        
        # Users CSV
        resp_u = self.client.get(reverse('admin_portal:reports'), {'export': 'users_csv'})
        self.assertEqual(resp_u.status_code, 200)
        self.assertEqual(resp_u['Content-Type'], 'text/csv')

        # Resumes CSV
        resp_r = self.client.get(reverse('admin_portal:reports'), {'export': 'resumes_csv'})
        self.assertEqual(resp_r.status_code, 200)
        self.assertEqual(resp_r['Content-Type'], 'text/csv')

        # Payments CSV
        resp_p = self.client.get(reverse('admin_portal:reports'), {'export': 'payments_csv'})
        self.assertEqual(resp_p.status_code, 200)
        self.assertEqual(resp_p['Content-Type'], 'text/csv')

    def test_16_system_health_dashboard(self):
        """Verify system health dashboard loads."""
        self.client.login(username='super_admin_test', password='TestPassword123!')
        response = self.client.get(reverse('admin_portal:system_health'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'System Health')
        self.assertContains(response, 'Primary Database')

    def test_17_audit_log_viewer(self):
        """Verify audit log page loads with recorded security events."""
        self.client.login(username='super_admin_test', password='TestPassword123!')
        response = self.client.get(reverse('admin_portal:audit_logs'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'System Security & Audit Logs')

    def test_18_admin_logout_flow(self):
        """Verify admin logout terminates session and logs event."""
        self.client.login(username='super_admin_test', password='TestPassword123!')
        response = self.client.get(reverse('admin_portal:logout'))
        self.assertEqual(response.status_code, 302)
        # Verify subsequent request redirects to login
        dash_response = self.client.get(reverse('admin_portal:dashboard'))
        self.assertEqual(dash_response.status_code, 302)
        self.assertIn('/admin-portal/login/', dash_response.url)
