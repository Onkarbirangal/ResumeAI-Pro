import json
from django.test import TestCase, Client
from django.contrib.auth.models import User
from apps.resumes.models import (
    Resume, PersonalInformation, Experience, Education, Skill,
    Project, Internship, Certification, Achievement, Language, AdditionalSection
)
from apps.templates_manager.models import ResumeTemplate, TemplateCategory
from apps.resumes.export_engine import generate_pdf_resume

class ResumePdfGenerationAndDownloadTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username='pdf_user', password='password123', email='pdf@example.com')
        self.other_user = User.objects.create_user(username='other_user', password='password123', email='other@example.com')

        self.category = TemplateCategory.objects.create(name='Executive', slug='executive', is_active=True, display_order=1)

        # Create templates covering key layout choices
        self.tpl_single = ResumeTemplate.objects.create(
            name='ATS Standard Single',
            code='ats_single_pdf',
            category=self.category,
            is_premium=False,
            is_active=True,
            ats_optimized=True,
            layout_type='single_column',
            default_primary_color='#2563EB',
            default_secondary_color='#1E40AF',
            display_order=1
        )
        self.tpl_two_col = ResumeTemplate.objects.create(
            name='Modern Two Column',
            code='modern_twocol_pdf',
            category=self.category,
            is_premium=False,
            is_active=True,
            ats_optimized=True,
            layout_type='two_column_left',
            default_primary_color='#4F46E5',
            default_secondary_color='#7C3AED',
            display_order=2
        )
        self.tpl_banner = ResumeTemplate.objects.create(
            name='Executive Banner Header',
            code='exec_banner_pdf',
            category=self.category,
            is_premium=False,
            is_active=True,
            ats_optimized=True,
            layout_type='modern_header',
            default_primary_color='#0F172A',
            default_secondary_color='#334155',
            display_order=3
        )

        self.resume = Resume.objects.create(
            user=self.user,
            title='Staff Software Architect',
            template=self.tpl_single,
            target_job_role='Principal Cloud Architect',
            primary_color='#2563EB',
            accent_color='#1E40AF'
        )

        PersonalInformation.objects.create(
            resume=self.resume,
            full_name='Dr. Marcus Vance',
            email='m.vance@example.com',
            phone='+1 (555) 234-5678',
            location='Austin, TX',
            linkedin_url='https://linkedin.com/in/mvance',
            github_url='https://github.com/mvance',
            summary='Senior engineering leader with 12+ years of experience scaling distributed systems to 50M DAU.'
        )

        Experience.objects.create(
            resume=self.resume,
            job_title='Principal Architect',
            company='Global Cloud Corp',
            location='Austin, TX',
            start_date='Jan 2020',
            end_date='Present',
            responsibilities='Led architecture of multi-region Kubernetes mesh.\nReduced infrastructure spend by $2.4M annually.'
        )

        Internship.objects.create(
            resume=self.resume,
            job_title='Systems Research Intern',
            organization='Bell Labs',
            start_date='Jun 2012',
            end_date='Aug 2012',
            description='Conducted benchmark evaluation of distributed hash tables.'
        )

        Education.objects.create(
            resume=self.resume,
            degree='Ph.D. in Computer Engineering',
            institution='UT Austin',
            start_date='2012',
            end_date='2016'
        )

        Skill.objects.create(resume=self.resume, name='Distributed Systems')
        Skill.objects.create(resume=self.resume, name='Kubernetes & Istio')
        Skill.objects.create(resume=self.resume, name='Python & Go')

        Project.objects.create(
            resume=self.resume,
            title='Autonomous Service Mesh Gateway',
            technologies='Go, Envoy, eBPF',
            description='Zero-trust reverse proxy processing 120,000 req/sec.'
        )

        Certification.objects.create(
            resume=self.resume,
            name='AWS Certified Solutions Architect – Professional',
            issuing_organization='Amazon Web Services',
            issue_date='2024'
        )

        Achievement.objects.create(
            resume=self.resume,
            title='Best Architecture Paper Award',
            issuer='IEEE Cloud Conference',
            date='2023',
            description='Recognized for groundbreaking research in consensus protocols.'
        )

        Language.objects.create(resume=self.resume, name='English', proficiency='native')
        Language.objects.create(resume=self.resume, name='German', proficiency='fluent')

        AdditionalSection.objects.create(
            resume=self.resume,
            section_title='Patents & Publications',
            content='US Patent #11,234,567: Dynamic Partitioning for Distributed Datastores.'
        )

    def test_pdf_buffer_generation_direct(self):
        buffer = generate_pdf_resume(self.resume)
        self.assertIsNotNone(buffer)
        pdf_bytes = buffer.getvalue()
        self.assertGreater(len(pdf_bytes), 1000)
        # Verify PDF header magic bytes '%PDF-'
        self.assertTrue(pdf_bytes.startswith(b'%PDF-'))

    def test_pdf_generation_across_different_layouts(self):
        for tpl in [self.tpl_single, self.tpl_two_col, self.tpl_banner]:
            self.resume.template = tpl
            self.resume.primary_color = tpl.default_primary_color
            self.resume.save()

            buf = generate_pdf_resume(self.resume)
            pdf_bytes = buf.getvalue()
            self.assertTrue(pdf_bytes.startswith(b'%PDF-'))
            self.assertGreater(len(pdf_bytes), 1000)

    def test_download_pdf_endpoints_authenticated(self):
        self.client.login(username='pdf_user', password='password123')

        # Test both /export/pdf/ and /download-pdf/
        for url in [f'/resumes/{self.resume.id}/export/pdf/', f'/resumes/{self.resume.id}/download-pdf/']:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response['Content-Type'], 'application/pdf')
            self.assertIn('attachment;', response['Content-Disposition'])
            self.assertIn('.pdf', response['Content-Disposition'])
            self.assertTrue(response.content.startswith(b'%PDF-'))

    def test_download_pdf_unauthorized(self):
        # Non-owner cannot download another user's resume PDF
        self.client.login(username='other_user', password='password123')
        response = self.client.get(f'/resumes/{self.resume.id}/download-pdf/')
        self.assertEqual(response.status_code, 404)

    def test_template_switch_reflected_in_downloaded_pdf(self):
        self.client.login(username='pdf_user', password='password123')

        # Switch template to Executive Banner Header
        switch_res = self.client.post(
            f'/resumes/{self.resume.id}/switch-template/',
            data=json.dumps({'template_id': self.tpl_banner.id}),
            content_type='application/json'
        )
        self.assertEqual(switch_res.status_code, 200)

        # Download PDF and verify generated successfully
        pdf_res = self.client.get(f'/resumes/{self.resume.id}/download-pdf/')
        self.assertEqual(pdf_res.status_code, 200)
        self.assertEqual(pdf_res['Content-Type'], 'application/pdf')
        self.assertTrue(pdf_res.content.startswith(b'%PDF-'))
