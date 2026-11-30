import io
import json
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User
from django.core.management import call_command
from apps.accounts.models import UserProfile, AdminProfile
from apps.subscriptions.models import SubscriptionPlan, UserSubscription
from apps.templates_manager.models import ResumeTemplate, TemplateCategory
from apps.templates_manager.renderer import render_resume_html
from apps.resumes.export_engine import generate_pdf_resume, generate_docx_resume
from apps.resumes.models import (
    Resume, PersonalInformation, Education, Experience, Skill,
    Project, Internship, Certification, Achievement, Language,
    AdditionalSection, ResumeVersion
)
from apps.ats_analyzer.models import ResumeAnalysis
from apps.job_matcher.models import JobDescription, JobMatchResult


class SixtyTemplatesAndWorkflowsTestCase(TestCase):
    """
    Exhaustive Test Suite for:
    1. 100% of all 60 Resume Templates on a shared complex, multi-section resume dataset
    2. HTML rendering, ReportLab PDF generation, python-docx DOCX generation
    3. Template switching and content preservation
    4. End-to-End User & Admin workflows (Workflows 1 through 7)
    """

    @classmethod
    def setUpTestData(cls):
        # 1. Seed all 60 templates and categories
        call_command('seed_templates', verbosity=0)

        # 2. Seed subscription plans
        cls.free_plan = SubscriptionPlan.objects.create(
            name='Free Plan',
            slug='free',
            price_monthly=0,
            price_yearly=0,
            max_resumes=3,
            max_ai_credits_monthly=10,
            is_active=True
        )
        cls.pro_plan = SubscriptionPlan.objects.create(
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

        # 3. Create Standard Candidate User
        cls.user = User.objects.create_user(
            username='alexandra.dev@example.com',
            email='alexandra.dev@example.com',
            password='ComplexPass@2026',
            first_name='Dr. Alexandra',
            last_name='Vanderbilt-Smith'
        )
        cls.user_sub = UserSubscription.objects.create(
            user=cls.user,
            plan=cls.pro_plan,
            status='active',
            ai_credits_balance=250
        )

        # 4. Create Super Admin User
        cls.super_admin = User.objects.create_superuser(
            username='root.admin@resumeaipro.com',
            email='root.admin@resumeaipro.com',
            password='SuperAdminPass@2026',
            first_name='Chief',
            last_name='Architect'
        )
        cls.super_admin_profile = AdminProfile.objects.create(
            user=cls.super_admin,
            role='super_admin',
            is_active=True
        )

        # 5. Create a comprehensive, realistic, multi-section resume
        first_tpl = ResumeTemplate.objects.first()
        cls.resume = Resume.objects.create(
            user=cls.user,
            title='Staff Distributed Systems & AI Architect Resume',
            template=first_tpl,
            target_job_role='Staff AI & Distributed Systems Architect',
            primary_color='#4F46E5',
            accent_color='#7C3AED',
            font_family="'Inter', sans-serif"
        )

        cls.p_info = PersonalInformation.objects.create(
            resume=cls.resume,
            full_name='Dr. Alexandra Vanderbilt-Smith, Ph.D.',
            professional_title='Principal Distributed Systems & Cloud AI Architect',
            email='alexandra.vanderbilt@enterprise.org',
            phone='+1 (555) 789-0123',
            location='San Francisco, CA & Zurich, Switzerland',
            address='100 Tech Enterprise Blvd, Suite 800',
            linkedin_url='https://linkedin.com/in/alexandra-vanderbilt-smith',
            github_url='https://github.com/alexandra-vanderbilt',
            portfolio_url='https://alexandravanderbilt.ai',
            website_url='https://systems-research.org',
            summary=(
                'Accomplished Principal Software Architect and AI Infrastructure Engineer with 12+ years '
                'of hands-on leadership architecting high-throughput distributed architectures, multi-tenant '
                'SaaS platforms, and production LLM orchestration pipelines. Led multi-disciplinary teams '
                'delivering 99.999% SLA resilience across 50M+ daily transactions while reducing compute overhead by 42%.'
            ),
            career_objective='Driving transformative distributed cloud architecture and next-generation AI agent orchestration.'
        )

        # Education entries
        cls.edu1 = Education.objects.create(
            resume=cls.resume,
            degree='Ph.D. in Computer Science (Distributed Systems & AI)',
            institution='Stanford University School of Engineering',
            location='Stanford, CA',
            start_date='2014',
            end_date='2018',
            cgpa_or_percentage='4.0 / 4.0',
            coursework='Fault-Tolerant Consensus, Neural Architectures, Formal Verification',
            achievements='Outstanding Doctoral Dissertation Award, IEEE Best Student Paper',
            display_order=0
        )
        cls.edu2 = Education.objects.create(
            resume=cls.resume,
            degree='B.S. in Computer Science & Applied Mathematics',
            institution='Massachusetts Institute of Technology (MIT)',
            location='Cambridge, MA',
            start_date='2010',
            end_date='2014',
            cgpa_or_percentage='3.96 / 4.0',
            coursework='Operating Systems, Compilers, Distributed Hash Tables, Linear Algebra',
            achievements='Summa Cum Laude, Tau Beta Pi Honor Society',
            display_order=1
        )

        # Experience entries
        cls.exp1 = Experience.objects.create(
            resume=cls.resume,
            job_title='Principal Architect & Director of Cloud Infrastructure',
            company='Apex Global Cloud Systems Inc.',
            employment_type='full_time',
            location='San Francisco, CA (Hybrid)',
            start_date='2021',
            end_date='Present',
            is_current=True,
            responsibilities=(
                '• Spearheaded architectural modernization of multi-region Kubernetes clusters serving 150M+ monthly users.\n'
                '• Designed and implemented distributed caching topologies utilizing Redis clusters, decreasing p99 latency from 180ms to 24ms.\n'
                '• Governed technical hiring and mentored a department of 45 senior and staff engineers across 4 time zones.'
            ),
            achievements='Promoted twice in 3 years; awarded Apex Technical Excellence Trophy 2024.',
            display_order=0
        )
        cls.exp2 = Experience.objects.create(
            resume=cls.resume,
            job_title='Lead AI Infrastructure Engineer',
            company='Cognitive AI Innovations Corp.',
            employment_type='full_time',
            location='Palo Alto, CA',
            start_date='2018',
            end_date='2021',
            is_current=False,
            responsibilities=(
                '• Developed scalable vector search infrastructure indexing 2.5B embeddings using HNSW graph indices.\n'
                '• Engineered end-to-end model fine-tuning pipelines integrating PyTorch, Ray, and Triton Inference Server.\n'
                '• Reduced training pipeline compute expense by $1.8M annually through dynamic GPU spot allocation.'
            ),
            achievements='Patented a novel distributed asynchronous weight synchronization protocol (US Patent 11,456,789).',
            display_order=1
        )

        # Skills entries
        cls.skills = [
            Skill.objects.create(resume=cls.resume, name='Python & Django', category='backend', proficiency='expert', display_order=0),
            Skill.objects.create(resume=cls.resume, name='Distributed Systems & Raft', category='technical', proficiency='expert', display_order=1),
            Skill.objects.create(resume=cls.resume, name='PostgreSQL & Redis', category='database', proficiency='expert', display_order=2),
            Skill.objects.create(resume=cls.resume, name='Kubernetes & Terraform', category='cloud', proficiency='advanced', display_order=3),
            Skill.objects.create(resume=cls.resume, name='PyTorch & Vector Search', category='technical', proficiency='advanced', display_order=4),
            Skill.objects.create(resume=cls.resume, name='System Architecture & Design', category='technical', proficiency='expert', display_order=5),
            Skill.objects.create(resume=cls.resume, name='Executive Leadership & Mentorship', category='soft_skills', proficiency='expert', display_order=6),
        ]

        # Projects entries
        cls.proj1 = Project.objects.create(
            resume=cls.resume,
            title='ResilientMesh: Zero-Knowledge Mesh Router',
            technologies='Rust, Go, eBPF, WebAssembly, gRPC',
            duration='2023 - 2024',
            github_url='https://github.com/alexandra-vanderbilt/resilient-mesh',
            live_demo_url='https://resilientmesh.dev',
            description='Open-source high-performance service mesh proxy operating at sub-millisecond network latency overhead with 10k+ GitHub stars.',
            key_contributions='Authored the core event loop and Zero-Copy serialization engine.',
            display_order=0
        )
        cls.proj2 = Project.objects.create(
            resume=cls.resume,
            title='AutoVector: Vector Embedding Gateway',
            technologies='Python, FastAPI, Redis, FAISS, Docker',
            duration='2022 - 2023',
            github_url='https://github.com/alexandra-vanderbilt/autovector',
            live_demo_url='https://autovector.io',
            description='Scalable middleware for batch embedding generation and real-time semantic caching for modern LLM applications.',
            key_contributions='Architected asynchronous batch queuing mechanism with automated fallback.',
            display_order=1
        )

        # Internship entry
        cls.internship = Internship.objects.create(
            resume=cls.resume,
            job_title='Graduate Research Fellow',
            organization='CERN European Organization for Nuclear Research',
            location='Geneva, Switzerland',
            start_date='2015',
            end_date='2016',
            description='Conducted distributed particle collision anomaly detection on the Worldwide LHC Computing Grid.',
            display_order=0
        )

        # Certification entries
        cls.cert1 = Certification.objects.create(
            resume=cls.resume,
            name='AWS Certified Solutions Architect – Professional (SAP-C02)',
            issuing_organization='Amazon Web Services (AWS)',
            issue_date='2023',
            credential_id='AWS-SAP-987654321',
            credential_url='https://aws.amazon.com/verification',
            display_order=0
        )
        cls.cert2 = Certification.objects.create(
            resume=cls.resume,
            name='Certified Kubernetes Administrator (CKA)',
            issuing_organization='Cloud Native Computing Foundation (CNCF)',
            issue_date='2022',
            credential_id='CKA-CNCF-12345678',
            credential_url='https://cncf.io/verify',
            display_order=1
        )

        # Achievement entry
        cls.achievement = Achievement.objects.create(
            resume=cls.resume,
            title='ACM Distinguished Contributor in Systems Research',
            issuer='Association for Computing Machinery (ACM)',
            date='2024',
            description='Recognized for exceptional foundational contributions to distributed consensus and memory efficiency.',
            display_order=0
        )

        # Language entries
        cls.lang1 = Language.objects.create(resume=cls.resume, name='English', proficiency='native', display_order=0)
        cls.lang2 = Language.objects.create(resume=cls.resume, name='German', proficiency='fluent', display_order=1)
        cls.lang3 = Language.objects.create(resume=cls.resume, name='French', proficiency='conversational', display_order=2)

        # Additional section
        cls.add_sec = AdditionalSection.objects.create(
            resume=cls.resume,
            section_title='Selected Peer-Reviewed Publications',
            section_type='publication',
            content='1. "Decentralized State Machine Replication with Sub-10ms Finality", OSDI 2023.\n2. "Elastic Memory Orchestration for Billion-Scale LLM Serving", SOSP 2022.',
            display_order=0
        )

        cls.resume.calculate_completion()

    def setUp(self):
        self.client = Client()

    # =========================================================================
    # PART 1: 100% OF ALL 60 RESUME TEMPLATES VALIDATION
    # =========================================================================
    def test_all_60_templates_exist_and_categorized(self):
        """Verify all 60 templates are seeded and distributed across valid categories."""
        templates = ResumeTemplate.objects.all()
        self.assertEqual(templates.count(), 60, f"Expected exactly 60 templates, found {templates.count()}")

        categories = TemplateCategory.objects.all()
        self.assertGreaterEqual(categories.count(), 6, "Expected at least 6 template categories")

        for tpl in templates:
            self.assertTrue(tpl.code, f"Template {tpl.id} is missing a code slug")
            self.assertTrue(tpl.name, f"Template {tpl.code} is missing a display name")
            self.assertIsNotNone(tpl.category, f"Template {tpl.code} has no associated category")
            self.assertTrue(tpl.layout_type, f"Template {tpl.code} has no layout_type defined")

    def test_all_60_templates_html_render(self):
        """
        Render HTML for EVERY single one of the 60 templates using our complex resume.
        Verify no exceptions are raised, output is non-empty, and all primary data renders cleanly.
        """
        templates = list(ResumeTemplate.objects.all().order_by('id'))
        self.assertEqual(len(templates), 60)

        for idx, tpl in enumerate(templates, 1):
            with self.subTest(template_code=tpl.code, index=idx):
                self.resume.template = tpl
                self.resume.save(update_fields=['template'])

                html_out = render_resume_html(self.resume)
                self.assertIsInstance(html_out, str)
                self.assertGreater(len(html_out), 500, f"Template {tpl.code} HTML output too small")

                # Verify candidate name, title, and key sections are rendered
                self.assertIn("Alexandra Vanderbilt-Smith", html_out)
                self.assertIn("Apex Global Cloud Systems", html_out)
                self.assertIn("Stanford University", html_out)
                self.assertIn("Python", html_out)
                self.assertIn(f"tpl-{tpl.code}", html_out)

    def test_all_60_templates_pdf_generation(self):
        """
        Test ReportLab PDF generation for every one of the 60 templates.
        Ensure it returns a valid PDF stream (%PDF- header) with zero exceptions and healthy byte size.
        """
        templates = list(ResumeTemplate.objects.all().order_by('id'))
        self.assertEqual(len(templates), 60)

        for idx, tpl in enumerate(templates, 1):
            with self.subTest(template_code=tpl.code, index=idx):
                self.resume.template = tpl
                self.resume.save(update_fields=['template'])

                pdf_buffer = generate_pdf_resume(self.resume)
                self.assertIsInstance(pdf_buffer, io.BytesIO)
                pdf_bytes = pdf_buffer.getvalue()

                # PDF verification
                self.assertTrue(pdf_bytes.startswith(b'%PDF-'), f"Template {tpl.code} did not produce a valid PDF")
                self.assertGreater(len(pdf_bytes), 2000, f"Template {tpl.code} PDF is suspiciously small ({len(pdf_bytes)} bytes)")

    def test_all_60_templates_docx_generation(self):
        """
        Test python-docx Microsoft Word generation for every one of the 60 templates.
        Ensure it returns a valid PK zip stream with zero exceptions and healthy byte size.
        """
        templates = list(ResumeTemplate.objects.all().order_by('id'))
        self.assertEqual(len(templates), 60)

        for idx, tpl in enumerate(templates, 1):
            with self.subTest(template_code=tpl.code, index=idx):
                self.resume.template = tpl
                self.resume.save(update_fields=['template'])

                docx_buffer = generate_docx_resume(self.resume)
                self.assertIsInstance(docx_buffer, io.BytesIO)
                docx_bytes = docx_buffer.getvalue()

                # DOCX verification (ZIP format header)
                self.assertTrue(docx_bytes.startswith(b'PK\x03\x04'), f"Template {tpl.code} did not produce a valid DOCX")
                self.assertGreater(len(docx_bytes), 5000, f"Template {tpl.code} DOCX is suspiciously small ({len(docx_bytes)} bytes)")

    def test_template_switching_preserves_all_resume_data(self):
        """
        Verify that switching a resume between different templates (e.g. Modern -> Creative -> Minimal -> Executive)
        leaves all section items, personal info, orderings, and completion scores completely intact.
        """
        templates = list(ResumeTemplate.objects.all()[:5])
        self.assertGreaterEqual(len(templates), 5)

        for tpl in templates:
            self.resume.template = tpl
            self.resume.save()

            # Refresh from DB
            self.resume.refresh_from_db()
            self.assertEqual(self.resume.template.code, tpl.code)
            self.assertEqual(self.resume.educations.count(), 2)
            self.assertEqual(self.resume.experiences.count(), 2)
            self.assertEqual(self.resume.skills.count(), 7)
            self.assertEqual(self.resume.projects.count(), 2)
            self.assertEqual(self.resume.certifications.count(), 2)
            self.assertEqual(self.resume.languages.count(), 3)
            self.assertEqual(self.resume.personal_info.full_name, 'Dr. Alexandra Vanderbilt-Smith, Ph.D.')
            self.assertGreaterEqual(self.resume.completion_percentage, 80)

    # =========================================================================
    # PART 2: END-TO-END WORKFLOW TESTS (WORKFLOWS 1 THROUGH 7)
    # =========================================================================

    # WORKFLOW 1: Register -> Login -> Create Resume -> Save Details -> Preview -> Download PDF
    def test_workflow_1_register_create_preview_download_pdf(self):
        """
        Workflow 1:
        1. Register a new user
        2. Authenticate and log in
        3. Create a resume with a selected template
        4. Autosave details via API
        5. Fetch live preview HTML
        6. Download binary PDF resume
        """
        client = Client()

        # 1. Register
        reg_response = client.post(reverse('accounts:register'), {
            'full_name': 'Marcus Sterling',
            'email': 'workflow1.user@test.com',
            'password': 'SecurePassword@123',
            'confirm_password': 'SecurePassword@123',
            'terms_accepted': True
        })
        self.assertEqual(reg_response.status_code, 302)

        # 2. Login
        login_response = client.post(reverse('accounts:login'), {
            'email': 'workflow1.user@test.com',
            'password': 'SecurePassword@123'
        })
        self.assertEqual(login_response.status_code, 302)

        # 3. Create Resume
        create_res = client.post(reverse('resumes:create'), {
            'title': 'Marcus Lead DevOps Resume',
            'template_code': 'modern_professional',
            'target_role': 'Staff Cloud Architect'
        })
        self.assertEqual(create_res.status_code, 302)

        user_obj = User.objects.get(email='workflow1.user@test.com')
        new_resume = Resume.objects.filter(user=user_obj).first()
        self.assertIsNotNone(new_resume)
        self.assertEqual(new_resume.title, 'Marcus Lead DevOps Resume')

        # 4. Autosave details via API
        save_payload = {
            'resume_id': new_resume.id,
            'title': 'Marcus Lead DevOps Resume (Updated)',
            'personal_info': {
                'full_name': 'Marcus Sterling, AWS Fellow',
                'professional_title': 'Staff Cloud Infrastructure Architect',
                'email': 'marcus.sterling@devops.org',
                'phone': '+1 (415) 555-8899',
                'location': 'Seattle, WA',
                'summary': 'Dedicated infrastructure architect with deep expertise in multi-cloud cost reduction.'
            },
            'educations': [
                {
                    'degree': 'B.S. in Software Engineering',
                    'institution': 'University of Washington',
                    'start_date': '2015',
                    'end_date': '2019'
                }
            ],
            'experiences': [
                {
                    'job_title': 'Senior Infrastructure Engineer',
                    'company': 'CloudScale Tech LLC',
                    'start_date': '2019',
                    'end_date': 'Present',
                    'responsibilities': 'Managed 250+ ECS services and automated CI/CD.'
                }
            ],
            'skills': [{'name': 'Terraform'}, {'name': 'Docker'}, {'name': 'AWS'}],
            'projects': [{'title': 'ClusterOptimizer', 'technologies': 'Go, AWS SDK', 'description': 'Automated idle resource teardown.'}],
            'certifications': [{'name': 'AWS DevOps Professional', 'issuing_organization': 'Amazon Web Services'}]
        }

        save_res = client.post(
            reverse('resumes:api_save'),
            data=json.dumps(save_payload),
            content_type='application/json'
        )
        self.assertEqual(save_res.status_code, 200)
        save_json = save_res.json()
        self.assertEqual(save_json['status'], 'success')
        self.assertIn('Marcus Sterling', save_json['rendered_html'])

        # 5. Fetch live preview HTML via API
        data_res = client.get(reverse('resumes:api_data', kwargs={'resume_id': new_resume.id}))
        self.assertEqual(data_res.status_code, 200)
        data_json = data_res.json()
        self.assertIn('CloudScale Tech LLC', data_json['rendered_html'])

        # 6. Download PDF
        pdf_res = client.get(reverse('resumes:export_pdf', kwargs={'resume_id': new_resume.id}))
        self.assertEqual(pdf_res.status_code, 200)
        self.assertEqual(pdf_res['Content-Type'], 'application/pdf')
        self.assertTrue(pdf_res.content.startswith(b'%PDF-'))
        self.assertGreater(len(pdf_res.content), 1500)

    # WORKFLOW 2: Login -> Select Template -> Edit Resume -> Switch Template -> Verify Content Preserved
    def test_workflow_2_switch_template_preserves_content(self):
        """
        Workflow 2:
        Switch between two very different templates (e.g. corporate vs modern_split)
        and verify all section content, personal info, and metrics are preserved intact.
        """
        self.client.force_login(self.user)

        tpl1 = ResumeTemplate.objects.filter(code='modern_professional').first()
        tpl2 = ResumeTemplate.objects.filter(code='corporate_executive').first() or ResumeTemplate.objects.exclude(id=tpl1.id).first()

        self.resume.template = tpl1
        self.resume.save()

        # Verify initial rendering has candidate summary
        res1 = self.client.get(reverse('resumes:api_data', kwargs={'resume_id': self.resume.id}))
        self.assertEqual(res1.status_code, 200)
        self.assertIn('Vanderbilt-Smith', res1.json()['rendered_html'])

        # Switch template via API save
        switch_payload = {
            'resume_id': self.resume.id,
            'template_code': tpl2.code
        }
        switch_res = self.client.post(
            reverse('resumes:api_save'),
            data=json.dumps(switch_payload),
            content_type='application/json'
        )
        self.assertEqual(switch_res.status_code, 200)

        # Refresh from database and verify content is unchanged
        self.resume.refresh_from_db()
        self.assertEqual(self.resume.template.code, tpl2.code)
        self.assertEqual(self.resume.experiences.count(), 2)
        self.assertEqual(self.resume.educations.count(), 2)

        # Render new template
        res2 = self.client.get(reverse('resumes:api_data', kwargs={'resume_id': self.resume.id}))
        self.assertIn(f'tpl-{tpl2.code}', res2.json()['rendered_html'])
        self.assertIn('Vanderbilt-Smith', res2.json()['rendered_html'])

    # WORKFLOW 3: Login -> Upload/Select Resume -> ATS Analyze -> View Results
    def test_workflow_3_ats_analyzer_workflow(self):
        """
        Workflow 3:
        1. User visits ATS analyzer
        2. Submits existing resume for audit
        3. Auditing engine parses metrics, calculates scores
        4. User is redirected to detailed ATS results page with checklist & feedback
        """
        self.client.force_login(self.user)

        # 1. Access ATS index page
        index_res = self.client.get(reverse('ats_analyzer:index'))
        self.assertEqual(index_res.status_code, 200)
        self.assertContains(index_res, 'ATS')

        # 2. Trigger ATS audit on existing resume
        audit_res = self.client.post(reverse('ats_analyzer:index'), {
            'resume_id': self.resume.id
        })
        self.assertEqual(audit_res.status_code, 302)

        # 3. Follow redirect to results page
        redirect_url = audit_res.url
        detail_res = self.client.get(redirect_url)
        self.assertEqual(detail_res.status_code, 200)
        self.assertContains(detail_res, 'ATS')

        # Verify analysis record was created in database
        analysis = ResumeAnalysis.objects.filter(resume=self.resume, user=self.user).latest('created_at')
        self.assertGreaterEqual(analysis.overall_ats_score, 50)
        self.assertIsInstance(analysis.improvement_checklist, list)
        self.assertGreater(len(analysis.improvement_checklist), 0)

    # WORKFLOW 4: Login -> Paste Job Description -> Match Resume -> Save Tailored Version
    def test_workflow_4_job_description_matching_workflow(self):
        """
        Workflow 4:
        1. User selects resume and pastes job description
        2. System compares skills, calculates match percentage
        3. AI generates tailored summary for the specific role
        4. Results displayed with matched & missing skills
        """
        self.client.force_login(self.user)

        jd_text = (
            "We are seeking a Staff Distributed Systems Engineer. "
            "Required skills: Python, Django, Kubernetes, Docker, PostgreSQL, Redis, Microservices, and REST API. "
            "Experience with multi-tenant high scale cloud architectures is essential."
        )

        match_post = self.client.post(reverse('job_matcher:index'), {
            'resume_id': self.resume.id,
            'title': 'Staff Distributed Systems Engineer',
            'company': 'Stripe / Datadog Partner',
            'description_text': jd_text
        })
        self.assertEqual(match_post.status_code, 302)

        # Follow redirect to match results
        detail_res = self.client.get(match_post.url)
        self.assertEqual(detail_res.status_code, 200)
        self.assertContains(detail_res, 'Match')

        match_record = JobMatchResult.objects.filter(resume=self.resume).latest('created_at')
        self.assertGreater(match_record.match_percentage, 0)
        self.assertTrue(len(match_record.matched_skills) > 0)
        self.assertIsNotNone(match_record.tailored_summary)

    # WORKFLOW 5: Admin Login -> Create / Toggle Template -> Publish -> Verify in User Gallery
    def test_workflow_5_admin_template_management_and_gallery_reflection(self):
        """
        Workflow 5:
        1. Admin logs into Admin Portal
        2. Toggles template status or premium tier
        3. Standard candidate accesses template gallery and sees updated state
        """
        self.client.force_login(self.super_admin)

        test_tpl = ResumeTemplate.objects.filter(code='modern_professional').first()
        initial_premium = test_tpl.is_premium

        # Toggle premium tier as admin
        admin_post = self.client.post(reverse('admin_portal:templates'), {
            'action': 'toggle_premium',
            'template_id': test_tpl.id
        })
        self.assertEqual(admin_post.status_code, 302)

        test_tpl.refresh_from_db()
        self.assertNotEqual(test_tpl.is_premium, initial_premium)

        # Standard user logs in and views template gallery
        self.client.force_login(self.user)
        gallery_res = self.client.get(reverse('templates_manager:gallery'))
        self.assertEqual(gallery_res.status_code, 200)
        self.assertContains(gallery_res, test_tpl.name)

    # WORKFLOW 6: Super Admin -> Create Admin Role -> Assign Permissions -> Verify Access Restrictions
    def test_workflow_6_admin_role_based_access_controls(self):
        """
        Workflow 6:
        Verify granular role-based access for:
        - content_manager (has access to templates, cms; blocked from roles, finance)
        - support_agent (has access to support tickets; blocked from templates, users)
        - finance_manager (has access to finance; blocked from users, super_admin)
        """
        # 1. Content Manager
        cm_user = User.objects.create_user(username='cm@admin.com', email='cm@admin.com', password='Pass@123', is_staff=True)
        AdminProfile.objects.create(user=cm_user, role='content_manager', is_active=True)

        self.client.force_login(cm_user)
        # Allowed to access templates
        res_tpl = self.client.get(reverse('admin_portal:templates'))
        self.assertEqual(res_tpl.status_code, 200)
        # Blocked from roles (super admin only)
        res_roles = self.client.get(reverse('admin_portal:roles'))
        self.assertEqual(res_roles.status_code, 302)

        # 2. Support Agent
        sa_user = User.objects.create_user(username='sa@admin.com', email='sa@admin.com', password='Pass@123', is_staff=True)
        AdminProfile.objects.create(user=sa_user, role='support_agent', is_active=True)

        self.client.force_login(sa_user)
        # Allowed to access support tickets
        res_supp = self.client.get(reverse('admin_portal:tickets'))
        self.assertEqual(res_supp.status_code, 200)
        # Blocked from template management
        res_tpl_sa = self.client.get(reverse('admin_portal:templates'))
        self.assertEqual(res_tpl_sa.status_code, 302)

        # 3. Finance Manager
        fm_user = User.objects.create_user(username='fm@admin.com', email='fm@admin.com', password='Pass@123', is_staff=True)
        AdminProfile.objects.create(user=fm_user, role='finance_manager', is_active=True)

        self.client.force_login(fm_user)
        # Allowed to access finance (subscriptions/payments)
        res_fin = self.client.get(reverse('admin_portal:subscriptions'))
        self.assertEqual(res_fin.status_code, 200)
        # Blocked from user management
        res_usr_fm = self.client.get(reverse('admin_portal:users'))
        self.assertEqual(res_usr_fm.status_code, 302)

    # WORKFLOW 7: Login -> Generate AI Summary -> Review -> Accept -> Save Resume
    def test_workflow_7_ai_summary_generation_and_acceptance(self):
        """
        Workflow 7:
        1. User invokes AI assistant endpoint to generate a tailored summary
        2. AI service returns high-impact professional summary
        3. User accepts and saves it directly into the resume's personal info
        4. Verify database updates and completion percentage adjusts accordingly
        """
        self.client.force_login(self.user)

        ai_payload = {
            'feature_type': 'summary_generation',
            'role': 'Staff Site Reliability Engineer',
            'skills': 'Kubernetes, Distributed Tracing, Terraform, Go'
        }

        ai_res = self.client.post(
            reverse('ai_assistant:api_generate'),
            data=json.dumps(ai_payload),
            content_type='application/json'
        )
        self.assertEqual(ai_res.status_code, 200)
        res_json = ai_res.json()
        self.assertEqual(res_json['status'], 'success')
        generated_summary = res_json['content']
        self.assertTrue(len(generated_summary) > 30)

        # Save into resume
        save_payload = {
            'resume_id': self.resume.id,
            'personal_info': {
                'summary': generated_summary
            }
        }
        save_res = self.client.post(
            reverse('resumes:api_save'),
            data=json.dumps(save_payload),
            content_type='application/json'
        )
        self.assertEqual(save_res.status_code, 200)

        self.resume.refresh_from_db()
        self.assertEqual(self.resume.personal_info.summary, generated_summary)
