from types import SimpleNamespace
from django.template.loader import render_to_string


def user_has_pro_templates(user):
    """Return True if the authenticated user's active plan unlocks Pro templates."""
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser or user.is_staff:
        return True
    sub = getattr(user, 'subscription', None)
    if not sub or sub.status != 'active' or not sub.plan:
        return False
    return bool(sub.plan.allow_all_templates or sub.plan.plan_type in ('pro', 'premium'))


def can_user_use_template(user, template_obj):
    """Server-side authorization check for Free vs Pro resume templates."""
    if not template_obj:
        return False
    if not template_obj.is_premium:
        return True
    return user_has_pro_templates(user)


def serialize_template_summary(template_obj, can_use_pro=False):
    """Return consistent JSON summary metadata for gallery, wizard, and editor UI."""
    unlocked = (not template_obj.is_premium) or bool(can_use_pro)
    return {
        'id': template_obj.id,
        'code': template_obj.code,
        'name': template_obj.name,
        'category': template_obj.category.name,
        'category_slug': template_obj.category.slug,
        'layout_type': template_obj.layout_type,
        'layout_type_display': template_obj.get_layout_type_display(),
        'description': template_obj.description,
        'is_premium': template_obj.is_premium,
        'unlocked': unlocked,
        'ats_optimized': template_obj.ats_optimized,
        'primary_color': template_obj.default_primary_color,
        'secondary_color': template_obj.default_secondary_color,
        'font_family': template_obj.default_font_family,
    }


def render_sample_template_preview(template_obj):
    """Render an authentic sample A4 HTML preview using template_render.html."""
    sample_resume = SimpleNamespace(
        title=f"{template_obj.name} Sample",
        target_job_role="Senior Full Stack Engineer",
        show_profile_photo=False,
    )
    sample_p_info = SimpleNamespace(
        full_name="ALEXANDER MORGAN",
        professional_title="Senior Full Stack Software Engineer",
        email="alex.morgan@example.com",
        phone="+1 (555) 019-2834",
        location="San Francisco, CA",
        linkedin_url="https://linkedin.com/in/alexmorgan",
        github_url="https://github.com/alexmorgan",
        portfolio_url="",
        profile_image=None,
        summary="Distributed systems engineer with 7+ years designing high-throughput Django, cloud microservices, and data platforms serving 4M+ active users.",
        career_objective="",
    )
    sample_experiences = [
        SimpleNamespace(
            job_title="Lead Software Engineer",
            company="Stripe Cloud Labs",
            location="San Francisco, CA",
            start_date="Jan 2022",
            end_date="Present",
            responsibilities="Architected fault-tolerant payment APIs handling 30M+ requests daily.\nReduced p95 query latency by 42% using PostgreSQL indexing & Redis.",
        )
    ]
    sample_educations = [
        SimpleNamespace(
            degree="B.S. in Computer Science",
            institution="Stanford University",
            start_date="2015",
            end_date="2019",
            cgpa_or_percentage="3.9/4.0",
        )
    ]
    sample_skills = [
        SimpleNamespace(name="Python & Django"),
        SimpleNamespace(name="PostgreSQL"),
        SimpleNamespace(name="Docker & K8s"),
        SimpleNamespace(name="TypeScript"),
    ]
    sample_projects = [
        SimpleNamespace(
            title="Real-Time Telemetry Engine",
            technologies="Django, Kafka, Redis",
            description="Engineered sub-second observability ingestion across 12 cluster nodes.",
        )
    ]

    context = {
        'resume': sample_resume,
        'tpl_code': template_obj.code,
        'layout_type': template_obj.layout_type,
        'primary_color': template_obj.default_primary_color,
        'accent_color': template_obj.default_secondary_color,
        'font_family': template_obj.default_font_family,
        'p_info': sample_p_info,
        'educations': sample_educations,
        'experiences': sample_experiences,
        'skills': sample_skills,
        'projects': sample_projects,
        'internships': [],
        'certifications': [],
        'achievements': [],
        'languages': [SimpleNamespace(name="English", get_proficiency_display="Native")],
        'additional_sections': [],
    }
    return render_to_string('resumes/template_render.html', context)


def get_resume_render_context(resume):
    """
    Unified Single Source of Truth for resume rendering across:
    1. Live A4 HTML Preview
    2. Multi-step Resume Creation Wizard
    3. Template Gallery detail preview
    4. Server-side PDF export engine
    5. Microsoft Word (.docx) export engine

    Retrieves database records, active template design settings, layout type,
    font families, primary and accent colors, and all related section items.
    """
    template = resume.template
    template_code = template.code if template else 'modern_professional'
    layout_type = template.layout_type if template else 'two_column_left'

    # Color and typography resolution
    primary_color = resume.primary_color or (template.default_primary_color if template else '#4F46E5')
    accent_color = resume.accent_color or (template.default_secondary_color if template else '#7C3AED')
    font_family = resume.font_family or (template.default_font_family if template else "'Inter', sans-serif")

    # Font category classification (serif vs sans-serif vs mono)
    font_lower = font_family.lower()
    is_serif = any(k in font_lower for k in ['georgia', 'serif', 'times', 'garamond', 'merriweather'])
    is_mono = any(k in font_lower for k in ['mono', 'courier', 'console'])
    font_category = 'mono' if is_mono else ('serif' if is_serif else 'sans_serif')

    p_info = getattr(resume, 'personal_info', None)

    return {
        'resume': resume,
        'template': template,
        'tpl_code': template_code,
        'layout_type': layout_type,
        'primary_color': primary_color,
        'accent_color': accent_color,
        'font_family': font_family,
        'font_category': font_category,
        'p_info': p_info,
        'educations': resume.educations.all(),
        'experiences': resume.experiences.all(),
        'skills': resume.skills.all(),
        'projects': resume.projects.all(),
        'internships': resume.internships.all(),
        'certifications': resume.certifications.all(),
        'achievements': resume.achievements.all(),
        'languages': resume.languages.all(),
        'additional_sections': resume.additional_sections.all(),
    }


def render_resume_html(resume, custom_styles=None):
    """
    Renders a complete, print-ready, responsive A4 resume HTML for any of the 60 templates.
    Uses the unified get_resume_render_context single source of truth.
    """
    context = get_resume_render_context(resume)
    if custom_styles:
        context.update(custom_styles)
    return render_to_string('resumes/template_render.html', context)
