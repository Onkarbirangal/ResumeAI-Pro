import json
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User
from apps.accounts.models import UserProfile, AdminProfile
from apps.subscriptions.models import SubscriptionPlan, UserSubscription
from apps.templates_manager.models import ResumeTemplate, TemplateCategory
from apps.resumes.models import (
    Resume, PersonalInformation, Education, Experience, Skill, Project
)
from apps.ats_analyzer.ats_engine import calculate_ats_metrics
from apps.ai_assistant.ai_service import call_ai_service
from apps.cover_letters.models import CoverLetter


class ResumeAIProSaasTestCase(TestCase):
    """
    Comprehensive SaaS test suite for ResumeAI Pro platform.
    Tests Public Marketing, User Onboarding, Resume Engine, Export Engines,
    Smart AI/ATS tools, and Admin Portal isolation and management.
    """

    def setUp(self):
        # 1. Seed Subscription Plan
        self.free_plan = SubscriptionPlan.objects.create(
            name='Free Plan',
            slug='free',
            price_monthly=0,
            price_yearly=0,
            max_resumes=3,
            max_ai_credits_monthly=10,
            features_list=['3 Resumes', '10 AI Credits', 'Basic Templates'],
            is_active=True
        )
        self.pro_plan = SubscriptionPlan.objects.create(
            name='Pro Plan',
            slug='pro',
            price_monthly=15,
            price_yearly=144,
            max_resumes=50,
            max_ai_credits_monthly=500,
            allow_docx_export=True,
            allow_all_templates=True,
            features_list=['Unlimited Resumes', 'All 60+ Templates', 'ReportLab PDF & DOCX'],
            is_active=True
        )

        # 2. Seed Template Category & Template
        self.category_prof = TemplateCategory.objects.create(
            name='Professional',
            slug='professional',
            description='Corporate and executive templates.',
            icon='bi-briefcase'
        )
        self.template_modern = ResumeTemplate.objects.create(
            name='Modern Professional',
            code='modern_professional',
            category=self.category_prof,
            description='Sleek executive template designed for corporate roles.',
            is_active=True,
            is_premium=False
        )

        # 3. Create Standard Candidate User
        self.user = User.objects.create_user(
            username='candidate@test.com',
            email='candidate@test.com',
            password='TestUser@123',
            first_name='Alex',
            last_name='Morgan'
        )
        self.user_subscription = UserSubscription.objects.create(
            user=self.user,
            plan=self.pro_plan,
            status='active',
            ai_credits_balance=100
        )

        # 4. Create Admin User
        self.admin_user = User.objects.create_superuser(
            username='admin@resumeaipro.com',
            email='admin@resumeaipro.com',
            password='AdminPassword@123',
            first_name='Admin',
            last_name='Architect'
        )
        self.admin_profile = AdminProfile.objects.create(
            user=self.admin_user,
            role='super_admin',
            is_active=True
        )

        self.client = Client()

    # ==========================================
    # 1. PUBLIC MARKETING WEBSITE TESTS
    # ==========================================
    def test_public_pages_render_successfully(self):
        """Verify all public marketing pages render with 200 OK and brand name."""
        routes = [
            'core:home',
            'core:features',
            'core:pricing',
            'core:about',
            'core:contact',
            'core:privacy',
            'core:terms',
        ]
        for route_name in routes:
            url = reverse(route_name)
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, f"Route {route_name} failed with status {response.status_code}")
            self.assertContains(response, "ResumeAI", msg_prefix=f"Route {route_name} missing branding")

    # ==========================================
    # 2. AUTHENTICATION & ONBOARDING TESTS
    # ==========================================
    def test_user_registration_and_onboarding(self):
        """Verify candidate registration, automatic free plan assignment, and onboarding completion."""
        reg_data = {
            'full_name': 'Jane Developer',
            'email': 'janedev@test.com',
            'password': 'SecurePassword@123',
            'confirm_password': 'SecurePassword@123',
            'terms_accepted': True,
        }
        response = self.client.post(reverse('accounts:register'), reg_data)
        self.assertIn(response.status_code, [302, 200])

        new_user = User.objects.filter(email='janedev@test.com').first()
        self.assertIsNotNone(new_user)
        self.assertEqual(new_user.first_name, 'Jane')
        self.assertEqual(new_user.last_name, 'Developer')

        # Check user profile and subscription automatically assigned
        self.assertTrue(hasattr(new_user, 'profile'))
        self.assertTrue(hasattr(new_user, 'subscription'))

        # Test onboarding completion
        self.client.login(username='janedev@test.com', password='SecurePassword@123')
        onboarding_data = {
            'career_level': 'experienced',
            'target_role': 'python_dev',
            'goal': 'apply_job',
            'template_id': self.template_modern.id,
        }
        ob_response = self.client.post(reverse('accounts:onboarding'), onboarding_data)
        self.assertIn(ob_response.status_code, [302, 200])

        new_user.profile.refresh_from_db()
        self.assertTrue(new_user.profile.onboarding_completed)
        self.assertEqual(new_user.profile.career_level, 'experienced')

    # ==========================================
    # 3. RESUME BUILDER & AUTOSAVE TESTS
    # ==========================================
    def test_resume_creation_and_autosave(self):
        """Test resume creation, JSON autosave API, and data retrieval API."""
        self.client.login(username='candidate@test.com', password='TestUser@123')

        # 1. Create a resume
        create_response = self.client.post(reverse('resumes:create'), {
            'title': 'Senior Python Architect Resume',
            'template_id': self.template_modern.id,
            'target_job_role': 'Python Developer',
            'language': 'en',
        })
        self.assertEqual(create_response.status_code, 302)

        resume = Resume.objects.filter(user=self.user, title='Senior Python Architect Resume').first()
        self.assertIsNotNone(resume)

        # 2. Autosave with comprehensive data payload
        autosave_payload = {
            'resume_id': resume.id,
            'title': 'Senior Full-Stack Django Architect',
            'personal_info': {
                'full_name': 'Alex Morgan',
                'professional_title': 'Senior Django & AI Engineer',
                'email': 'alex.morgan@test.com',
                'phone': '+1 (555) 234-5678',
                'location': 'San Francisco, CA',
                'summary': 'Senior software engineer with 8+ years crafting high-scale Python Django platforms.',
                'linkedin_url': 'https://linkedin.com/in/alexmorgan',
                'github_url': 'https://github.com/alexmorgan',
            },
            'educations': [
                {
                    'degree': 'B.S. in Computer Science',
                    'institution': 'UC Berkeley',
                    'location': 'Berkeley, CA',
                    'start_date': '2016-09-01',
                    'end_date': '2020-05-15',
                    'is_current': False,
                    'grade': '3.9 GPA'
                }
            ],
            'experiences': [
                {
                    'job_title': 'Lead Backend Engineer',
                    'company': 'Tech Corp',
                    'location': 'San Francisco, CA',
                    'start_date': '2020-06-01',
                    'end_date': '',
                    'is_current': True,
                    'responsibilities': 'Architected high-throughput microservices using Django, Celery and Redis.'
                }
            ],
            'skills': [
                {'name': 'Python', 'category': 'Languages', 'proficiency': 'Expert'},
                {'name': 'Django', 'category': 'Frameworks', 'proficiency': 'Expert'},
                {'name': 'PostgreSQL', 'category': 'Databases', 'proficiency': 'Advanced'},
            ],
            'projects': [
                {
                    'title': 'ResumeAI SaaS Platform',
                    'description': 'Full-stack enterprise AI resume builder with 60 templates and ATS checker.',
                    'technologies': 'Python, Django 5.2, ReportLab, OpenAI API',
                    'duration': '2024',
                    'github_url': 'https://github.com/example/resumeai'
                }
            ]
        }

        save_response = self.client.post(
            reverse('resumes:api_save'),
            data=json.dumps(autosave_payload),
            content_type='application/json'
        )
        self.assertEqual(save_response.status_code, 200)
        save_data = save_response.json()
        self.assertEqual(save_data.get('status'), 'success')
        self.assertIn('rendered_html', save_data)

        # Verify DB updates
        resume.refresh_from_db()
        self.assertEqual(resume.title, 'Senior Full-Stack Django Architect')
        self.assertEqual(resume.personal_info.full_name, 'Alex Morgan')
        self.assertEqual(resume.educations.count(), 1)
        self.assertEqual(resume.experiences.count(), 1)
        self.assertEqual(resume.skills.count(), 3)
        self.assertEqual(resume.projects.count(), 1)
        self.assertGreater(resume.completion_percentage, 50)

        # 3. Test Resume Data API
        data_response = self.client.get(reverse('resumes:api_data', kwargs={'resume_id': resume.id}))
        self.assertEqual(data_response.status_code, 200)
        json_data = data_response.json()
        self.assertEqual(json_data.get('status'), 'success')
        self.assertIn('Alex Morgan', json_data.get('rendered_html', ''))

    # ==========================================
    # 4. DOCUMENT EXPORT ENGINES (PDF & DOCX)
    # ==========================================
    def test_export_pdf_and_docx(self):
        """Verify ReportLab PDF generation and python-docx generation endpoints."""
        self.client.login(username='candidate@test.com', password='TestUser@123')

        resume = Resume.objects.create(
            user=self.user,
            title='Export Testing Resume',
            template=self.template_modern
        )
        PersonalInformation.objects.create(
            resume=resume,
            full_name='Jordan Lee',
            email='jordan.lee@example.com',
            phone='+1 555-0199',
            location='Austin, TX',
            summary='Experienced Cloud DevOps Architect specializing in Kubernetes and AWS.'
        )
        Experience.objects.create(
            resume=resume,
            job_title='Senior DevOps Engineer',
            company='Cloud Solutions Inc',
            location='Austin, TX',
            start_date='2021-01-01',
            is_current=True,
            responsibilities='Designed and maintained automated CI/CD pipelines across AWS infrastructure.'
        )
        Skill.objects.create(
            resume=resume,
            name='Kubernetes',
            category='Cloud & DevOps',
            proficiency='Expert'
        )

        # Test PDF export
        pdf_response = self.client.get(reverse('resumes:export_pdf', kwargs={'resume_id': resume.id}))
        self.assertEqual(pdf_response.status_code, 200)
        self.assertEqual(pdf_response['Content-Type'], 'application/pdf')
        self.assertTrue(len(pdf_response.content) > 100)
        # PDF files begin with %PDF
        self.assertTrue(pdf_response.content.startswith(b'%PDF'))

        # Test DOCX export
        docx_response = self.client.get(reverse('resumes:export_docx', kwargs={'resume_id': resume.id}))
        self.assertEqual(docx_response.status_code, 200)
        self.assertIn('application/vnd.openxmlformats-officedocument.wordprocessingml.document', docx_response['Content-Type'])
        self.assertTrue(len(docx_response.content) > 100)
        # DOCX files are zip archives starting with PK
        self.assertTrue(docx_response.content.startswith(b'PK'))

    # ==========================================
    # 5. RESUME DUPLICATION AND DELETION
    # ==========================================
    def test_resume_duplicate_and_delete(self):
        """Verify duplication copies sections and deletion cleans up properly."""
        self.client.login(username='candidate@test.com', password='TestUser@123')

        original = Resume.objects.create(
            user=self.user,
            title='Original Master Resume',
            template=self.template_modern
        )
        PersonalInformation.objects.create(
            resume=original,
            full_name='Taylor Swift',
            email='taylor@example.com'
        )

        # Duplicate
        dup_response = self.client.get(reverse('resumes:duplicate', kwargs={'resume_id': original.id}))
        self.assertEqual(dup_response.status_code, 302)
        duplicated = Resume.objects.filter(user=self.user, title__contains='Copy of Original Master Resume').first()
        self.assertIsNotNone(duplicated)
        self.assertEqual(duplicated.personal_info.full_name, 'Taylor Swift')

        # Delete
        del_response = self.client.post(reverse('resumes:delete', kwargs={'resume_id': original.id}))
        self.assertEqual(del_response.status_code, 302)
        self.assertFalse(Resume.objects.filter(id=original.id).exists())

    # ==========================================
    # 6. ATS ANALYZER AND SMART AI TOOLS
    # ==========================================
    def test_ats_analysis_engine(self):
        """Test the ATS keyword scoring, section detection, and formatting evaluation."""
        sample_resume_text = """
        ALEX MORGAN
        Senior Full Stack Python Developer
        Email: alex@example.com | Phone: 555-1234 | San Francisco, CA

        SUMMARY
        Accomplished Senior Python Developer with extensive experience in Django REST framework,
        PostgreSQL database optimization, Docker containerization, and AWS cloud architecture.

        WORK EXPERIENCE
        Senior Software Engineer | Tech Corp | 2021 - Present
        - Designed and deployed RESTful APIs using Python, Django, and Celery.
        - Improved database queries reducing latency by 45% using PostgreSQL indexing.
        - Automated CI/CD deployment pipelines using Docker, GitHub Actions, and AWS ECS.

        EDUCATION
        B.S. in Computer Science | University of California, Berkeley | 2017 - 2021

        SKILLS
        Languages: Python, JavaScript, SQL, HTML, CSS
        Frameworks: Django, Django REST Framework, Bootstrap
        Cloud & Tools: Docker, AWS, Git, PostgreSQL, Redis
        """

        analysis = calculate_ats_metrics(sample_resume_text)

        self.assertIn('overall_ats_score', analysis)
        self.assertGreaterEqual(analysis['overall_ats_score'], 50)
        self.assertIn('keyword_score', analysis)
        self.assertIn('readability_score', analysis)
        self.assertIn('improvement_checklist', analysis)
        self.assertTrue(len(analysis['identified_keywords']) > 0)

    def test_ai_service_fallback(self):
        """Verify intelligent heuristic fallback generates high-quality content without external API keys."""
        initial_credits = self.user.subscription.ai_credits_balance

        # Test professional summary generation
        summary = call_ai_service(
            user=self.user,
            prompt="Generate a professional summary for a Senior Django Developer with 7 years of experience",
            feature_type="summary_generation"
        )
        self.assertTrue(len(summary) > 50)
        self.assertIn("Python", summary)

        # Test skills suggestion
        skills = call_ai_service(
            user=self.user,
            prompt="Suggest key skills for Full Stack Web Developer",
            feature_type="skills_suggestion"
        )
        self.assertTrue(len(skills) > 20)
        self.assertIn("Django", skills)

        # Verify credit deduction
        self.user.subscription.refresh_from_db()
        self.assertEqual(self.user.subscription.ai_credits_balance, initial_credits - 2)

    # ==========================================
    # 7. ADMIN PORTAL SECURITY ISOLATION
    # ==========================================
    def test_admin_portal_security_and_isolation(self):
        """Ensure standard candidates cannot access admin portal, and superusers have full control."""
        # 1. Unauthenticated user must be redirected to admin login
        anon_response = self.client.get(reverse('admin_portal:dashboard'))
        self.assertEqual(anon_response.status_code, 302)
        self.assertIn('/admin-portal/login/', anon_response.url)

        # 2. Authenticated non-admin candidate must be blocked or redirected away
        self.client.login(username='candidate@test.com', password='TestUser@123')
        user_response = self.client.get(reverse('admin_portal:dashboard'))
        # Should be redirected to admin login or forbidden
        self.assertIn(user_response.status_code, [302, 403])

        # 3. Superuser/Admin has authorized access
        self.client.login(username='admin@resumeaipro.com', password='AdminPassword@123')

        dashboard_res = self.client.get(reverse('admin_portal:dashboard'))
        self.assertEqual(dashboard_res.status_code, 200)
        self.assertContains(dashboard_res, "Administrative Overview")

        users_res = self.client.get(reverse('admin_portal:users'))
        self.assertEqual(users_res.status_code, 200)

        templates_res = self.client.get(reverse('admin_portal:templates'))
        self.assertEqual(templates_res.status_code, 200)

        ai_res = self.client.get(reverse('admin_portal:ai_management'))
        self.assertEqual(ai_res.status_code, 200)

        # 4. Toggle User Status by Admin
        toggle_res = self.client.post(
            reverse('admin_portal:toggle_user_status', kwargs={'user_id': self.user.id})
        )
        self.assertEqual(toggle_res.status_code, 302)
        self.user.profile.refresh_from_db()
        self.assertTrue(self.user.profile.is_suspended)
