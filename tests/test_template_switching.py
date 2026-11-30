import json
from django.test import TestCase, Client
from django.contrib.auth.models import User
from apps.resumes.models import (
    Resume, PersonalInformation, Experience, Education, Skill,
    Project, Internship, Certification, Achievement, Language, AdditionalSection
)
from apps.templates_manager.models import ResumeTemplate, TemplateCategory
from apps.subscriptions.models import SubscriptionPlan, UserSubscription

class TemplateSwitchingAndSaveTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username='tester', password='password123', email='tester@example.com')
        self.other_user = User.objects.create_user(username='attacker', password='password123', email='attacker@example.com')

        self.category = TemplateCategory.objects.create(name='Tech', slug='tech', is_active=True, display_order=1)
        self.free_template_1 = ResumeTemplate.objects.create(
            name='Modern Clean',
            code='modern_clean_test',
            category=self.category,
            is_premium=False,
            is_active=True,
            ats_optimized=True,
            layout_type='single_column',
            display_order=1
        )
        self.free_template_2 = ResumeTemplate.objects.create(
            name='Tech Minimal',
            code='tech_minimal_test',
            category=self.category,
            is_premium=False,
            is_active=True,
            ats_optimized=True,
            layout_type='two_column_left',
            display_order=2
        )
        self.pro_template = ResumeTemplate.objects.create(
            name='Executive Luxury',
            code='exec_luxury_test',
            category=self.category,
            is_premium=True,
            is_active=True,
            ats_optimized=True,
            layout_type='executive_split',
            display_order=3
        )

        self.resume = Resume.objects.create(
            user=self.user,
            title='Software Engineer Resume',
            template=self.free_template_1,
            target_job_role='Backend Engineer'
        )
        PersonalInformation.objects.create(
            resume=self.resume,
            full_name='Jane Doe',
            email='jane@example.com',
            summary='Experienced software engineer with 5 years experience.'
        )
        Experience.objects.create(
            resume=self.resume,
            job_title='Senior Developer',
            company='Tech Corp',
            responsibilities='Engineered resilient cloud infrastructure.'
        )
        Education.objects.create(
            resume=self.resume,
            degree='B.S. in Computer Science',
            institution='State University'
        )
        Skill.objects.create(
            resume=self.resume,
            name='Python',
            category='technical'
        )

    def test_switch_template_api_success(self):
        self.client.login(username='tester', password='password123')
        response = self.client.post(
            f'/resumes/{self.resume.id}/switch-template/',
            data=json.dumps({'template_id': self.free_template_2.id, 'template_code': self.free_template_2.code}),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data.get('success') or data.get('status') == 'success')
        self.assertEqual(data.get('template_id'), self.free_template_2.id)
        self.assertIn('rendered_html', data)

        # Confirm database update
        self.resume.refresh_from_db()
        self.assertEqual(self.resume.template.id, self.free_template_2.id)

        # Confirm resume content was preserved
        self.assertEqual(self.resume.personal_info.full_name, 'Jane Doe')
        self.assertEqual(self.resume.experiences.count(), 1)
        self.assertEqual(self.resume.skills.first().name, 'Python')

    def test_switch_template_api_alias_change_template(self):
        self.client.login(username='tester', password='password123')
        response = self.client.post(
            f'/resumes/{self.resume.id}/change-template/',
            data=json.dumps({'template_id': self.free_template_2.id}),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data.get('template_id'), self.free_template_2.id)
        self.resume.refresh_from_db()
        self.assertEqual(self.resume.template.id, self.free_template_2.id)

    def test_switch_template_unauthorized_user(self):
        # User attacker cannot switch User tester's resume template
        self.client.login(username='attacker', password='password123')
        response = self.client.post(
            f'/resumes/{self.resume.id}/switch-template/',
            data=json.dumps({'template_id': self.free_template_2.id}),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 404)
        self.resume.refresh_from_db()
        self.assertEqual(self.resume.template.id, self.free_template_1.id)

    def test_switch_template_pro_denied_for_free_user(self):
        self.client.login(username='tester', password='password123')
        response = self.client.post(
            f'/resumes/{self.resume.id}/switch-template/',
            data=json.dumps({'template_id': self.pro_template.id}),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 403)
        data = response.json()
        self.assertTrue(data.get('upgrade_required'))
        self.resume.refresh_from_db()
        self.assertEqual(self.resume.template.id, self.free_template_1.id)

    def test_switch_template_pro_allowed_for_pro_user(self):
        pro_plan = SubscriptionPlan.objects.create(name='Pro Plan', plan_type='pro', allow_all_templates=True, max_resumes=10)
        UserSubscription.objects.create(user=self.user, plan=pro_plan, status='active')

        self.client.login(username='tester', password='password123')
        response = self.client.post(
            f'/resumes/{self.resume.id}/switch-template/',
            data=json.dumps({'template_id': self.pro_template.id}),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
        self.resume.refresh_from_db()
        self.assertEqual(self.resume.template.id, self.pro_template.id)

    def test_autosave_preserves_and_updates_template(self):
        self.client.login(username='tester', password='password123')
        payload = {
            'resume_id': self.resume.id,
            'title': 'Updated Title',
            'template_code': self.free_template_2.code,
            'personal_info': {
                'full_name': 'Jane Doe Updated',
                'email': 'jane@example.com'
            }
        }
        response = self.client.post(
            '/resumes/api/save/',
            data=json.dumps(payload),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
        self.resume.refresh_from_db()
        self.assertEqual(self.resume.template.id, self.free_template_2.id)
        self.assertEqual(self.resume.title, 'Updated Title')
        self.assertEqual(self.resume.personal_info.full_name, 'Jane Doe Updated')

    def test_page_reload_and_pdf_export_use_saved_template(self):
        self.resume.template = self.free_template_2
        self.resume.save()

        self.client.login(username='tester', password='password123')
        # Check builder page reload
        edit_page = self.client.get(f'/resumes/{self.resume.id}/edit/')
        self.assertEqual(edit_page.status_code, 200)
        self.assertEqual(edit_page.context['resume'].template.id, self.free_template_2.id)
        self.assertContains(edit_page, 'Tech Minimal')

        # Check PDF export
        pdf_res = self.client.get(f'/resumes/{self.resume.id}/export/pdf/')
        self.assertEqual(pdf_res.status_code, 200)
        self.assertEqual(pdf_res['Content-Type'], 'application/pdf')
