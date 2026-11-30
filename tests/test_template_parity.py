import json
import pymupdf
from django.test import TestCase, Client
from django.contrib.auth.models import User
from apps.resumes.models import (
    Resume, PersonalInformation, Experience, Education, Skill,
    Project, Internship, Certification, Achievement, Language, AdditionalSection
)
from apps.templates_manager.models import ResumeTemplate, TemplateCategory
from apps.templates_manager.renderer import get_resume_render_context, render_resume_html
from apps.resumes.export_engine import generate_pdf_resume, resolve_pdf_font_family

class TemplateVisualParityTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username='parity_user', password='password123', email='parity@example.com')

        self.category = TemplateCategory.objects.create(name='Executive', slug='executive', is_active=True, display_order=1)

        # 1. Classic Serif template (like Georgia Classic)
        self.tpl_classic = ResumeTemplate.objects.create(
            name='Classic Professional',
            code='classic_professional',
            category=self.category,
            is_premium=False,
            is_active=True,
            ats_optimized=True,
            layout_type='single_column',
            default_font_family="'Georgia', serif",
            default_primary_color='#1F2937',
            default_secondary_color='#4B5563',
            display_order=1
        )

        # 2. Modern Professional template (Navy two-column)
        self.tpl_modern = ResumeTemplate.objects.create(
            name='Modern Professional',
            code='modern_professional',
            category=self.category,
            is_premium=False,
            is_active=True,
            ats_optimized=True,
            layout_type='two_column_left',
            default_font_family="'Inter', sans-serif",
            default_primary_color='#4F46E5',
            default_secondary_color='#7C3AED',
            display_order=2
        )

        # 3. Modern Banner Header template
        self.tpl_banner = ResumeTemplate.objects.create(
            name='Corporate Executive',
            code='corporate_executive',
            category=self.category,
            is_premium=False,
            is_active=True,
            ats_optimized=True,
            layout_type='modern_header',
            default_font_family="'Arial', sans-serif",
            default_primary_color='#0F172A',
            default_secondary_color='#334155',
            display_order=3
        )

        self.resume = Resume.objects.create(
            user=self.user,
            title='Executive Portfolio Resume',
            template=self.tpl_classic,
            font_family="'Georgia', serif",
            primary_color='#1F2937',
            accent_color='#4B5563'
        )

        PersonalInformation.objects.create(
            resume=self.resume,
            full_name='Arthur Pendelton',
            professional_title='Senior Legal Counsel & Executive Director',
            email='a.pendelton@example.com',
            phone='+1 (555) 789-0123',
            location='Boston, MA',
            summary='Distinguished executive counsel with 15+ years advising Fortune 500 boards on cross-border compliance and corporate governance.'
        )

        Experience.objects.create(
            resume=self.resume,
            job_title='General Counsel',
            company='Beacon Global Holdings',
            location='Boston, MA',
            start_date='2018',
            end_date='Present',
            responsibilities='Oversee corporate regulatory compliance across North America and EU operations.'
        )

        Education.objects.create(
            resume=self.resume,
            degree='Juris Doctor (J.D.)',
            institution='Harvard Law School',
            start_date='2005',
            end_date='2008'
        )

        Skill.objects.create(resume=self.resume, name='Corporate Governance')
        Skill.objects.create(resume=self.resume, name='Mergers & Acquisitions')
        Skill.objects.create(resume=self.resume, name='Risk Management')

    def test_shared_render_context_single_source_of_truth(self):
        ctx = get_resume_render_context(self.resume)
        self.assertEqual(ctx['tpl_code'], 'classic_professional')
        self.assertEqual(ctx['font_family'], "'Georgia', serif")
        self.assertEqual(ctx['font_category'], 'serif')
        self.assertEqual(ctx['primary_color'], '#1F2937')
        self.assertEqual(ctx['p_info'].full_name, 'Arthur Pendelton')

        # Live HTML Preview uses the exact same context
        html = render_resume_html(self.resume)
        self.assertIn('tpl-classic_professional', html)
        self.assertIn('Georgia', html)
        self.assertIn('Arthur Pendelton', html)

    def test_font_family_resolution_georgia(self):
        reg, bold, italic = resolve_pdf_font_family("Georgia, serif")
        # Georgia font should resolve to Georgia or Times-Roman fallback
        self.assertTrue(reg in ('Georgia', 'Times-Roman'))
        self.assertTrue(bold in ('Georgia-Bold', 'Times-Bold'))

    def test_font_family_resolution_arial_and_helvetica(self):
        reg, bold, italic = resolve_pdf_font_family("Arial, sans-serif")
        self.assertTrue(reg in ('Arial', 'Helvetica'))

    def test_pdf_extraction_contains_exact_content_and_fonts(self):
        pdf_buffer = generate_pdf_resume(self.resume)
        pdf_bytes = pdf_buffer.getvalue()

        # Open with PyMuPDF
        doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
        self.assertGreater(doc.page_count, 0)

        page = doc[0]
        text = page.get_text()

        self.assertIn('ARTHUR PENDELTON', text.upper())
        self.assertIn('Beacon Global Holdings', text)
        self.assertIn('Harvard Law School', text)
        self.assertIn('Corporate Governance', text)

        # Inspect fonts in the generated PDF page
        fonts = page.get_fonts()
        font_names = [f[3] for f in fonts]
        # Should have Georgia or Times (serif), NOT exclusively Helvetica!
        has_serif_font = any('Georgia' in fn or 'Times' in fn for fn in font_names)
        self.assertTrue(has_serif_font, f"Expected serif font in PDF, found fonts: {font_names}")

    def test_switch_template_changes_both_preview_and_pdf(self):
        self.client.login(username='parity_user', password='password123')

        # 1. Switch to Modern Professional
        res = self.client.post(
            f'/resumes/{self.resume.id}/switch-template/',
            data=json.dumps({'template_id': self.tpl_modern.id}),
            content_type='application/json'
        )
        self.assertEqual(res.status_code, 200)

        # Reload resume to verify database update
        self.resume.refresh_from_db()
        self.assertEqual(self.resume.template.id, self.tpl_modern.id)

        # Verify preview HTML updated
        html = render_resume_html(self.resume)
        self.assertIn('tpl-modern_professional', html)

        # Verify PDF updated
        pdf_res = self.client.get(f'/resumes/{self.resume.id}/download-pdf/')
        self.assertEqual(pdf_res.status_code, 200)
        doc = pymupdf.open(stream=pdf_res.content, filetype="pdf")
        self.assertIn('Arthur Pendelton', doc[0].get_text())

        # 2. Switch to Corporate Executive Banner Header
        res = self.client.post(
            f'/resumes/{self.resume.id}/switch-template/',
            data=json.dumps({'template_id': self.tpl_banner.id}),
            content_type='application/json'
        )
        self.assertEqual(res.status_code, 200)
        self.resume.refresh_from_db()
        self.assertEqual(self.resume.template.id, self.tpl_banner.id)

        pdf_res2 = self.client.get(f'/resumes/{self.resume.id}/download-pdf/')
        self.assertEqual(pdf_res2.status_code, 200)
        doc2 = pymupdf.open(stream=pdf_res2.content, filetype="pdf")
        self.assertIn('Arthur Pendelton', doc2[0].get_text())
