from django.test import TestCase
from django.contrib.auth.models import User
from apps.resumes.models import (
    Resume, PersonalInformation, Experience, Education, Skill
)
from apps.templates_manager.models import ResumeTemplate
from apps.resumes.export_engine import generate_pdf_resume, generate_docx_resume, get_resume_render_context


class AllSixtyTemplatesTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        from django.core.management import call_command
        call_command('seed_templates')
        call_command('seed_admin_roles')

        cls.user = User.objects.create_user(
            username='template_tester',
            email='tester@test.com',
            password='Password123!'
        )
        first_tpl = ResumeTemplate.objects.first()
        cls.resume = Resume.objects.create(
            user=cls.user,
            title='Comprehensive Verification Resume',
            template=first_tpl,
            target_job_role='Principal Cloud Architect',
            primary_color='#2563EB',
            accent_color='#1E40AF',
            completion_percentage=100,
            is_completed=True
        )

        PersonalInformation.objects.create(
            resume=cls.resume,
            full_name='Arthur Pendelton',
            email='arthur.pendelton@example.com',
            phone='+1 (555) 019-2834',
            location='San Francisco, CA',
            summary='Distinguished Principal Architect and Systems Engineer with 12+ years of enterprise experience.'
        )

        Experience.objects.create(
            resume=cls.resume,
            job_title='Principal Architect',
            company='OmniCloud Technologies',
            location='San Francisco, CA',
            start_date='Jan 2021',
            end_date='Present',
            responsibilities='Architected enterprise distributed platforms processing billions of events.'
        )

        Education.objects.create(
            resume=cls.resume,
            degree='M.S. Computer Science',
            institution='Stanford University',
            location='Stanford, CA',
            start_date='2013',
            end_date='2015'
        )

        Skill.objects.create(
            resume=cls.resume,
            name='Python Architecture',
            proficiency='expert'
        )

    def test_all_60_templates_persistence_and_rendering(self):
        templates = list(ResumeTemplate.objects.all().order_by('display_order', 'id'))
        self.assertGreaterEqual(len(templates), 60, "Expected at least 60 resume templates in database")
        
        passed_count = 0
        for i, tpl in enumerate(templates, 1):
            with self.subTest(template=tpl.code):
                # 1. Apply template
                self.resume.template = tpl
                self.resume.save(update_fields=['template'])
                
                # 2. Reload and verify database persistence
                self.resume.refresh_from_db()
                self.assertEqual(self.resume.template_id, tpl.id)
                
                # 3. Live preview context
                ctx = get_resume_render_context(self.resume)
                self.assertEqual(ctx['template'].id, tpl.id)
                self.assertIn('resume', ctx)
                
                # 4. Generate PDF buffer
                pdf_buf = generate_pdf_resume(self.resume)
                pdf_size = pdf_buf.getbuffer().nbytes
                self.assertGreater(pdf_size, 1000)
                pdf_bytes = pdf_buf.getvalue()
                self.assertTrue(pdf_bytes.startswith(b'%PDF-'))
                
                # 5. Generate DOCX buffer
                docx_buf = generate_docx_resume(self.resume)
                docx_size = docx_buf.getbuffer().nbytes
                self.assertGreater(docx_size, 1000)
                
                passed_count += 1
        
        print(f"\n[PASS] Successfully verified all {passed_count} templates for Persistence, Live Preview, PDF Generation & DOCX Export.")
