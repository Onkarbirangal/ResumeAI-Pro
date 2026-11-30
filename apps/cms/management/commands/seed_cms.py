from django.core.management.base import BaseCommand
from apps.cms.models import WebsiteSetting, FAQ, CMSPage

class Command(BaseCommand):
    help = "Seeds initial CMS content, FAQs, settings and pages."

    def handle(self, *args, **options):
        # 1. Website Settings
        setting, created = WebsiteSetting.objects.get_or_create(
            id=1,
            defaults={
                'site_name': 'ResumeAI Pro',
                'tagline': 'Build Your Future. Create Your Perfect Resume with AI.',
                'contact_email': 'support@resumeaipro.com',
                'contact_phone': '+1 (800) 555-0199',
                'contact_address': '100 Tech Innovators Way, Suite 400, San Francisco, CA',
                'meta_description': 'Create modern, ATS-friendly resumes in minutes with ResumeAI Pro. 60+ templates, instant AI content improvements, ATS scoring and job matching.',
                'hero_headline': 'Create Your Professional Resume with the Power of AI',
                'hero_subtitle': 'Build beautiful, ATS-friendly resumes, improve your content with AI and prepare for your dream career.',
                'announcement_bar_text': '🚀 New: 60+ Industry-Certified ATS Templates & AI Job Description Matcher now live!',
                'announcement_bar_active': True,
            }
        )
        self.stdout.write(f"  {'Created' if created else 'Checked'} WebsiteSetting")

        # 2. FAQs
        faqs_data = [
            {
                'category': 'general',
                'question': 'What is ResumeAI Pro and how does it help job seekers?',
                'answer': 'ResumeAI Pro is an enterprise-grade AI resume builder and career acceleration platform. It provides 60+ professionally curated and ATS-optimized resume templates, AI writing assistance powered by Google Gemini and OpenAI, an ATS resume scanner, a job description matcher, and an AI cover letter generator.',
                'display_order': 1,
            },
            {
                'category': 'templates',
                'question': 'Are the resume templates really ATS-friendly?',
                'answer': 'Yes! All of our templates are engineered according to international recruitment and ATS parsing standards. Our ATS-Friendly and Professional categories are tested against major tracking systems (Taleo, Workday, Greenhouse, Lever, and iCIMS) to ensure linear text extraction without dropped sections.',
                'display_order': 2,
            },
            {
                'category': 'ai',
                'question': 'How does the AI writing assistant work?',
                'answer': 'Our AI assistant analyzes your target job title, career level, and current resume details to generate high-impact professional summaries, measurable bullet points with action verbs, and tailored skills suggestions. It enhances your real qualifications without fabricating false claims.',
                'display_order': 3,
            },
            {
                'category': 'ats',
                'question': 'What is the ATS Score and what does it measure?',
                'answer': 'The ATS Score is an algorithmic evaluation (0-100%) that measures section structure, keyword density against industry benchmarks, formatting compatibility, and readability. It highlights missing essential keywords and formatting warnings with actionable tips to boost callbacks.',
                'display_order': 4,
            },
            {
                'category': 'pricing',
                'question': 'Can I download my resume for free?',
                'answer': 'Absolutely! Our Free Forever tier allows you to create up to 2 complete resumes, access over 20 core templates, use 10 AI credits every month, and download high-resolution print-ready PDFs without any hidden fees.',
                'display_order': 5,
            },
            {
                'category': 'pricing',
                'question': 'Can I export my resume in editable Microsoft Word (DOCX) format?',
                'answer': 'Yes, Pro and Premium members can export their resumes in both high-resolution PDF and fully editable Microsoft Word (.docx) formats with single-click convenience.',
                'display_order': 6,
            },
        ]

        for faq_info in faqs_data:
            FAQ.objects.update_or_create(
                question=faq_info['question'],
                defaults=faq_info
            )
        self.stdout.write(f"  Seeded {len(faqs_data)} FAQs")

        # 3. CMS Pages
        CMSPage.objects.update_or_create(
            slug='privacy-policy',
            defaults={
                'title': 'Privacy Policy',
                'content': '<h2>1. Privacy Notice</h2><p>At ResumeAI Pro, your career data and privacy are paramount. We do not sell your personal information or resume contents to third parties. All user content is encrypted and strictly accessible only by your authenticated account.</p><h2>2. Data Usage</h2><p>Data provided for AI resume generation is processed through secure, non-training enterprise API agreements.</p>',
                'meta_title': 'Privacy Policy - ResumeAI Pro',
                'meta_description': 'Learn how ResumeAI Pro protects your resume data and personal privacy.',
                'is_published': True,
            }
        )

        CMSPage.objects.update_or_create(
            slug='terms-of-service',
            defaults={
                'title': 'Terms of Service',
                'content': '<h2>1. Acceptance of Terms</h2><p>By registering for or using ResumeAI Pro, you agree to these Terms of Service. You are responsible for ensuring that all information in your resumes is accurate.</p><h2>2. Fair Use</h2><p>We provide automated ATS scoring and suggestions for guidance; employer interview decisions are made solely by hiring organizations.</p>',
                'meta_title': 'Terms of Service - ResumeAI Pro',
                'meta_description': 'Terms of Service and platform conditions for ResumeAI Pro.',
                'is_published': True,
            }
        )

        self.stdout.write(self.style.SUCCESS("Successfully seeded CMS settings, FAQs, and pages!"))
