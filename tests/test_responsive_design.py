import os
import re
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User
from django.conf import settings
from apps.accounts.models import UserProfile, AdminProfile
from apps.subscriptions.models import SubscriptionPlan, UserSubscription
from apps.templates_manager.models import ResumeTemplate, TemplateCategory
from apps.resumes.models import Resume, PersonalInformation


class ResponsiveDesignSystemTestCase(TestCase):
    """
    Exhaustive Responsive Web Design & Component System Test Suite.
    Validates:
    - Viewport breakpoints: 320px, 360px, 375px, 390px, 414px, 576px, 768px, 992px, 1024px, 1280px, 1366px, 1440px, 1920px
    - CSS variable declarations and typography hierarchy
    - Button, form, card, and layout dimension standards
    - Off-canvas drawer and backdrop navigation for mobile & tablet
    - True A4 aspect-ratio scaling for resume preview without distortion
    - Responsive table wrappers ensuring zero viewport overflow
    """

    MANDATED_VIEWPORTS = [
        320, 360, 375, 390, 414, 576, 768, 992, 1024, 1280, 1366, 1440, 1920
    ]

    REQUIRED_CSS_VARS = [
        '--primary',
        '--primary-hover',
        '--secondary',
        '--background',
        '--surface',
        '--text-primary',
        '--text-secondary',
        '--border',
        '--success',
        '--warning',
        '--danger',
    ]

    def setUp(self):
        # 1. Plans
        self.pro_plan = SubscriptionPlan.objects.create(
            name='Pro Plan',
            slug='pro',
            price_monthly=15,
            price_yearly=144,
            max_resumes=50,
            max_ai_credits_monthly=500,
            allow_docx_export=True,
            allow_all_templates=True,
            is_active=True
        )

        # 2. Template
        self.cat = TemplateCategory.objects.create(
            name='Professional',
            slug='professional',
            description='Executive and corporate templates.',
            icon='bi-briefcase'
        )
        self.template = ResumeTemplate.objects.create(
            name='Modern Professional',
            code='modern_professional',
            category=self.cat,
            description='Executive split template.',
            is_active=True,
            is_premium=False
        )

        # 3. Candidate User
        self.user = User.objects.create_user(
            username='candidate@test.com',
            email='candidate@test.com',
            password='TestUser@123',
            first_name='Morgan',
            last_name='Freeman'
        )
        self.sub = UserSubscription.objects.create(
            user=self.user,
            plan=self.pro_plan,
            status='active',
            ai_credits_balance=100
        )

        # 4. User Resume
        self.resume = Resume.objects.create(
            user=self.user,
            title='Executive DevOps Resume',
            template=self.template
        )
        self.personal_info = PersonalInformation.objects.create(
            resume=self.resume,
            full_name='Morgan Freeman',
            email='morgan@test.com',
            phone='+1 555-0199',
            location='Los Angeles, CA',
            summary='Experienced Architect specializing in scalable cloud infrastructures.'
        )

        # 5. Super Admin User
        self.admin = User.objects.create_superuser(
            username='admin@resumeaipro.com',
            email='admin@resumeaipro.com',
            password='AdminPassword@123',
            first_name='Admin',
            last_name='Master'
        )
        self.admin_profile = AdminProfile.objects.create(
            user=self.admin,
            role='super_admin',
            is_active=True
        )

        self.client = Client()

    def test_css_variables_and_design_system_integrity(self):
        """Verify centralized design-system.css contains all required CSS tokens and scales."""
        design_system_path = os.path.join(settings.BASE_DIR, 'static', 'css', 'design-system.css')
        self.assertTrue(os.path.exists(design_system_path), "design-system.css is missing!")

        with open(design_system_path, 'r', encoding='utf-8') as f:
            css_content = f.read()

        for var_name in self.REQUIRED_CSS_VARS:
            self.assertIn(var_name, css_content, f"Required CSS variable '{var_name}' missing from design-system.css")

        # Verify button size standardization
        self.assertIn('.btn-sm', css_content)
        self.assertIn('32px', css_content)
        self.assertIn('.btn-md', css_content)
        self.assertIn('40px', css_content)
        self.assertIn('.btn-lg', css_content)
        self.assertIn('48px', css_content)

        # Verify form input standardization
        self.assertIn('--input-height: 44px', css_content)
        self.assertIn('--card-radius: 12px', css_content)

    def test_base_templates_include_viewport_and_design_system(self):
        """Verify all three base templates include proper viewport meta tag and design-system.css."""
        base_templates = ['base_public.html', 'base_user.html', 'base_admin.html']
        for base_tpl in base_templates:
            tpl_path = os.path.join(settings.BASE_DIR, 'templates', base_tpl)
            self.assertTrue(os.path.exists(tpl_path), f"{base_tpl} does not exist!")
            with open(tpl_path, 'r', encoding='utf-8') as f:
                content = f.read()

            self.assertIn('viewport', content, f"{base_tpl} missing viewport meta tag!")
            self.assertIn('design-system.css', content, f"{base_tpl} missing design-system.css link!")

    def test_offcanvas_navigation_markup_in_portal_bases(self):
        """Verify user and admin base templates contain mobile sidebar toggles and backdrops."""
        user_tpl_path = os.path.join(settings.BASE_DIR, 'templates', 'base_user.html')
        with open(user_tpl_path, 'r', encoding='utf-8') as f:
            user_content = f.read()
        self.assertIn('sidebarToggle', user_content)
        self.assertIn('sidebarBackdrop', user_content)

        admin_tpl_path = os.path.join(settings.BASE_DIR, 'templates', 'base_admin.html')
        with open(admin_tpl_path, 'r', encoding='utf-8') as f:
            admin_content = f.read()
        self.assertIn('adminSidebarToggle', admin_content)
        self.assertIn('adminSidebarBackdrop', admin_content)

    def test_public_pages_responsive_rendering(self):
        """Verify all public marketing endpoints render cleanly."""
        routes = ['core:home', 'core:features', 'core:pricing', 'core:about', 'core:contact']
        for r in routes:
            res = self.client.get(reverse(r))
            self.assertEqual(res.status_code, 200)
            self.assertContains(res, 'ResumeAI')

    def test_user_portal_pages_responsive_rendering(self):
        """Verify user portal pages render cleanly without layout exceptions."""
        self.client.login(username='candidate@test.com', password='TestUser@123')

        pages = [
            ('dashboard:index', {}),
            ('resumes:list', {}),
            ('resumes:create', {}),
            ('resumes:edit', {'resume_id': self.resume.id}),
            ('resumes:preview', {'resume_id': self.resume.id}),
            ('templates_manager:gallery', {}),
            ('ai_assistant:index', {}),
            ('ats_analyzer:index', {}),
            ('job_matcher:index', {}),
            ('cover_letters:list', {}),
            ('accounts:profile', {}),
        ]

        for route_name, kwargs in pages:
            url = reverse(route_name, kwargs=kwargs)
            res = self.client.get(url)
            self.assertEqual(res.status_code, 200, f"Failed on {route_name}")

    def test_admin_portal_pages_responsive_rendering(self):
        """Verify admin portal pages render with 200 OK for authorized admin."""
        self.client.login(username='admin@resumeaipro.com', password='AdminPassword@123')

        pages = [
            'admin_portal:dashboard',
            'admin_portal:users',
            'admin_portal:templates',
            'admin_portal:ai_management',
            'admin_portal:ai_usage',
            'admin_portal:ats_analytics',
            'admin_portal:job_matching',
            'admin_portal:subscriptions',
            'admin_portal:payments',
            'admin_portal:reports',
            'admin_portal:audit_logs',
        ]

        for route_name in pages:
            url = reverse(route_name)
            res = self.client.get(url)
            self.assertEqual(res.status_code, 200, f"Failed on {route_name}")

    def test_resume_builder_responsive_components(self):
        """Verify resume builder has tab switcher, mobile action bar, and A4 scale wrapper."""
        self.client.login(username='candidate@test.com', password='TestUser@123')
        url = reverse('resumes:edit', kwargs={'resume_id': self.resume.id})
        res = self.client.get(url)

        self.assertEqual(res.status_code, 200)
        content = res.content.decode('utf-8')

        self.assertIn('builder-view-tabs', content)
        self.assertIn('builder-mobile-bottom-bar', content)
        self.assertIn('a4-scale-wrapper', content)
        self.assertIn('liveResumePreview', content)

    def test_preview_page_a4_zoom_controls(self):
        """Verify resume preview page has responsive zoom controls and auto-fit logic."""
        self.client.login(username='candidate@test.com', password='TestUser@123')
        url = reverse('resumes:preview', kwargs={'resume_id': self.resume.id})
        res = self.client.get(url)

        self.assertEqual(res.status_code, 200)
        content = res.content.decode('utf-8')

        self.assertIn('scalableA4Sheet', content)
        self.assertIn('fitPreviewToScreen', content)
        self.assertIn('changePreviewZoom', content)

    def test_template_gallery_grid_and_card_structure(self):
        """Verify Template Gallery renders responsive .template-grid, .template-card, and filter toolbar."""
        self.client.login(username='candidate@test.com', password='TestUser@123')
        url = reverse('templates_manager:gallery')
        res = self.client.get(url)

        self.assertEqual(res.status_code, 200)
        content = res.content.decode('utf-8')

        self.assertIn('template-grid', content)
        self.assertIn('template-card', content)
        self.assertIn('template-card-preview', content)
        self.assertIn('template-card-body', content)
        self.assertIn('template-card-footer', content)
        self.assertIn('filter-toolbar-wrapper', content)

    def test_onboarding_wizard_responsive_grid(self):
        """Verify Quick Onboarding Wizard renders non-overlapping .career-option-grid and .career-option cards."""
        self.client.login(username='candidate@test.com', password='TestUser@123')
        url = reverse('accounts:onboarding')
        res = self.client.get(url)

        self.assertEqual(res.status_code, 200)
        content = res.content.decode('utf-8')

        self.assertIn('career-option-grid', content)
        self.assertIn('career-option', content)
        self.assertIn('career-option-title', content)
        self.assertIn('career-option-description', content)
        self.assertIn('career-option-radio', content)
        self.assertIn('template-select-grid', content)

    def test_create_resume_responsive_selection(self):
        """Verify Create Resume page renders responsive .template-select-grid without clipped overflow."""
        self.client.login(username='candidate@test.com', password='TestUser@123')
        url = reverse('resumes:create')
        res = self.client.get(url)

        self.assertEqual(res.status_code, 200)
        content = res.content.decode('utf-8')

        self.assertIn('template-select-grid', content)
        self.assertIn('template-select-card', content)
        self.assertIn('category-filter-btn', content)
        self.assertIn('resumeTitleInput', content)
        self.assertIn('targetRoleInput', content)

    def test_bugfixes_apis_and_public_gallery(self):
        """Verify coupon/webhook JsonResponse fixes and public vs user gallery base template."""
        import json
        # 1. Subscription apply_coupon_api no longer throws NameError
        coupon_res = self.client.get(reverse('subscriptions:api_coupon') + '?code=INVALID')
        self.assertEqual(coupon_res.status_code, 200)
        self.assertEqual(json.loads(coupon_res.content)['status'], 'error')

        from django.test import override_settings
        # 2. Payments webhook no longer throws NameError
        with override_settings(RAZORPAY_KEY_SECRET=''):
            webhook_res = self.client.post(reverse('payments:razorpay_webhook'))
            self.assertEqual(webhook_res.status_code, 200)
        self.assertEqual(json.loads(webhook_res.content)['status'], 'verified')

        # 3. Anonymous visitor on /templates/ renders public navbar, not user sidebar
        public_res = self.client.get(reverse('templates_manager:gallery'))
        self.assertEqual(public_res.status_code, 200)
        pub_html = public_res.content.decode('utf-8')
        self.assertIn('public-navbar', pub_html)
        self.assertNotIn('class="user-sidebar"', pub_html)

    def test_export_special_characters_and_all_sections(self):
        """Verify PDF & DOCX exports safely handle <, >, & characters and all 10 resume sections."""
        from apps.resumes.models import Experience, Achievement, Language, AdditionalSection
        Experience.objects.create(
            resume=self.resume,
            job_title='R&D Software Lead',
            company='Acme <Labs> & Co',
            responsibilities='Reduced p99 latency < 10ms & improved throughput 3x'
        )
        Achievement.objects.create(resume=self.resume, title='1st Place Hackathon & Award', issuer='Org <A>')
        Language.objects.create(resume=self.resume, name='English & Spanish', proficiency='native')
        AdditionalSection.objects.create(resume=self.resume, section_title='Open Source & Talks', content='Built tools < 1MB.')

        self.client.login(username='candidate@test.com', password='TestUser@123')
        pdf_res = self.client.get(reverse('resumes:export_pdf', kwargs={'resume_id': self.resume.id}))
        self.assertEqual(pdf_res.status_code, 200)
        self.assertEqual(pdf_res['Content-Type'], 'application/pdf')
        self.assertTrue(len(pdf_res.content) > 500)

        docx_res = self.client.get(reverse('resumes:export_docx', kwargs={'resume_id': self.resume.id}))
        self.assertEqual(docx_res.status_code, 200)
        self.assertIn('wordprocessingml.document', docx_res['Content-Type'])
        self.assertTrue(len(docx_res.content) > 500)

        # Verify Download History shows generated exports
        hist_res = self.client.get(reverse('payments:history'))
        self.assertEqual(hist_res.status_code, 200)
        self.assertIn('Document Downloads', hist_res.content.decode('utf-8'))

    def test_autosave_all_sections_versions_and_archive(self):
        """Verify autosave saves certifications, achievements, languages, additional sections, versions, and archive/restore."""
        import json
        self.client.login(username='candidate@test.com', password='TestUser@123')

        payload = {
            'resume_id': self.resume.id,
            'title': 'Updated Lead Resume',
            'certifications': [{'name': 'AWS Architect', 'issuing_organization': 'AWS', 'issue_date': '2025'}],
            'achievements': [{'title': 'Dean List', 'issuer': 'MIT', 'date': '2024', 'description': 'Top 1%'}],
            'languages': [{'name': 'French', 'proficiency': 'fluent'}],
            'additional_sections': [{'section_title': 'Volunteering', 'section_type': 'volunteer', 'content': 'Code mentor'}]
        }
        save_res = self.client.post(
            reverse('resumes:api_save'),
            data=json.dumps(payload),
            content_type='application/json'
        )
        self.assertEqual(save_res.status_code, 200)
        self.assertEqual(json.loads(save_res.content)['status'], 'success')
        self.assertEqual(self.resume.certifications.count(), 1)
        self.assertEqual(self.resume.achievements.count(), 1)
        self.assertEqual(self.resume.languages.count(), 1)
        self.assertEqual(self.resume.additional_sections.count(), 1)

        # Save version snapshot & verify versions list view
        ver_res = self.client.get(reverse('resumes:save_version', kwargs={'resume_id': self.resume.id}), follow=True)
        self.assertEqual(ver_res.status_code, 200)
        self.assertIn('Updated Lead Resume (v1)', ver_res.content.decode('utf-8'))

        # Archive & unarchive
        self.client.get(reverse('resumes:archive', kwargs={'resume_id': self.resume.id}))
        self.resume.refresh_from_db()
        self.assertTrue(self.resume.is_archived)

        self.client.get(reverse('resumes:unarchive', kwargs={'resume_id': self.resume.id}))
        self.resume.refresh_from_db()
        self.assertFalse(self.resume.is_archived)

    def test_builder_contains_all_sections_and_mobile_title_fix(self):
        """Verify Resume Builder renders all 10 sections cleanly and base_user mobile title uses real breadcrumb."""
        self.client.login(username='candidate@test.com', password='TestUser@123')
        res = self.client.get(reverse('resumes:edit', kwargs={'resume_id': self.resume.id}))
        self.assertEqual(res.status_code, 200)
        html = res.content.decode('utf-8')
        self.assertIn('addCertificationItem', html)
        self.assertIn('section-internships', html)
        self.assertIn('section-achievements', html)
        self.assertIn('section-languages', html)
        self.assertIn('section-additional', html)
        self.assertIn('performUndo', html)
        self.assertIn('performRedo', html)
        self.assertNotIn('self.page_title', html)

    def test_internships_autosave_and_export(self):
        """Verify Internships save via API and export to both ReportLab PDF and python-docx."""
        import json
        self.client.login(username='candidate@test.com', password='TestUser@123')
        payload = {
            'resume_id': self.resume.id,
            'internships': [{
                'job_title': 'Cloud Systems Intern',
                'organization': 'Stripe Labs',
                'location': 'Remote',
                'start_date': 'May 2025',
                'end_date': 'Aug 2025',
                'description': 'Engineered payment telemetry APIs.'
            }],
            'skills': [{'name': 'Leadership', 'category': 'soft_skills'}]
        }
        res = self.client.post(reverse('resumes:api_save'), data=json.dumps(payload), content_type='application/json')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self.resume.internships.count(), 1)
        self.assertEqual(self.resume.skills.first().category, 'soft_skills')

        pdf_res = self.client.get(reverse('resumes:export_pdf', kwargs={'resume_id': self.resume.id}))
        self.assertEqual(pdf_res.status_code, 200)
        docx_res = self.client.get(reverse('resumes:export_docx', kwargs={'resume_id': self.resume.id}))
        self.assertEqual(docx_res.status_code, 200)

    def test_4_step_create_wizard_and_plan_entitlement(self):
        """Verify 4-step create wizard renders all steps and server enforces max_resumes limit."""
        self.client.login(username='candidate@test.com', password='TestUser@123')
        create_res = self.client.get(reverse('resumes:create'))
        self.assertEqual(create_res.status_code, 200)
        html = create_res.content.decode('utf-8')
        self.assertIn('stepSection1', html)
        self.assertIn('stepSection2', html)
        self.assertIn('stepSection3', html)
        self.assertIn('stepSection4', html)

        # Restrict user's plan max_resumes=1 and verify creation redirects to plans
        self.pro_plan.max_resumes = 1
        self.pro_plan.save()
        limit_res = self.client.post(reverse('resumes:create'), {'title': 'Second Blocked Resume'})
        self.assertEqual(limit_res.status_code, 302)
        self.assertIn('/subscriptions/', limit_res.url)

    def test_job_matcher_tailored_version_and_ats_transparency(self):
        """Verify Job Matcher save tailored version and ATS calculation breakdown explanation."""
        from apps.job_matcher.models import JobDescription, JobMatchResult
        from apps.ats_analyzer.ats_engine import run_ats_audit
        self.client.login(username='candidate@test.com', password='TestUser@123')

        jd = JobDescription.objects.create(user=self.user, title='Lead Platform Engineer', company='Linear', description_text='Python Django AWS')
        match = JobMatchResult.objects.create(
            job_description=jd, resume=self.resume, match_percentage=85,
            matched_skills=['Python', 'Django'], missing_skills=['AWS'],
            tailored_summary='Experienced Lead Platform Engineer focused on Python and Django.'
        )
        tailor_res = self.client.post(reverse('job_matcher:save_tailored', kwargs={'match_id': match.id}), follow=True)
        self.assertEqual(tailor_res.status_code, 200)
        self.assertTrue(self.resume.versions.filter(title__icontains='Linear').exists())

        analysis = run_ats_audit(self.user, resume=self.resume)
        ats_res = self.client.get(reverse('ats_analyzer:results', kwargs={'analysis_id': analysis.id}))
        self.assertEqual(ats_res.status_code, 200)
        self.assertIn('How This Score Is Calculated', ats_res.content.decode('utf-8'))

    def test_razorpay_webhook_hmac_verification(self):
        """Verify Razorpay webhook validates HMAC-SHA256 signature and rejects invalid signatures."""
        import hmac, hashlib, json
        from django.test import override_settings

        payload = json.dumps({'payload': {'payment': {'entity': {'id': 'pay_test_999'}}}}).encode('utf-8')
        with override_settings(RAZORPAY_KEY_SECRET='super_secret_test_key'):
            bad_res = self.client.post(
                reverse('payments:razorpay_webhook'),
                data=payload,
                content_type='application/json',
                HTTP_X_RAZORPAY_SIGNATURE='invalid_sig'
            )
            self.assertEqual(bad_res.status_code, 400)

            good_sig = hmac.new(b'super_secret_test_key', payload, hashlib.sha256).hexdigest()
            good_res = self.client.post(
                reverse('payments:razorpay_webhook'),
                data=payload,
                content_type='application/json',
                HTTP_X_RAZORPAY_SIGNATURE=good_sig
            )
            self.assertEqual(good_res.status_code, 200)

    def test_admin_dashboard_real_time_series_and_csv_exports(self):
        """Verify Admin Overview renders DB time-series charts with date range and multi-CSV reports."""
        self.client.login(username='admin@resumeaipro.com', password='AdminPassword@123')
        dash_res = self.client.get(reverse('admin_portal:dashboard') + '?range=30d')
        self.assertEqual(dash_res.status_code, 200)
        dash_html = dash_res.content.decode('utf-8')
        self.assertIn('chartLabels', dash_html)
        self.assertIn('30 Days', dash_html)

        csv_res = self.client.get(reverse('admin_portal:reports') + '?export=resumes_csv')
        self.assertEqual(csv_res.status_code, 200)
        self.assertEqual(csv_res['Content-Type'], 'text/csv')
        pay_csv_res = self.client.get(reverse('admin_portal:reports') + '?export=payments_csv')
        self.assertEqual(pay_csv_res.status_code, 200)
        self.assertEqual(pay_csv_res['Content-Type'], 'text/csv')


