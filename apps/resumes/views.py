import json
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse, HttpResponse, FileResponse
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from apps.resumes.models import (
    Resume, PersonalInformation, Education, Experience, Skill,
    Project, Internship, Certification, Achievement, Language,
    AdditionalSection, ResumeVersion
)
from apps.templates_manager.models import ResumeTemplate, TemplateCategory
from apps.templates_manager.renderer import (
    can_user_use_template,
    render_resume_html,
    serialize_template_summary,
    user_has_pro_templates,
)
from apps.resumes.export_engine import generate_pdf_resume, generate_docx_resume
from apps.core.models import GeneratedDocument

@login_required
def resume_list_view(request):
    user = request.user
    query = request.GET.get('q', '').strip()
    status_filter = request.GET.get('status', 'all')
    sort_by = request.GET.get('sort', '-updated_at')
    filter_mode = request.GET.get('filter', '').strip()

    if filter_mode == 'archived':
        resumes = Resume.objects.filter(user=user, is_archived=True)
    else:
        resumes = Resume.objects.filter(user=user, is_archived=False)

    if query:
        resumes = resumes.filter(title__icontains=query)

    if status_filter == 'completed':
        resumes = resumes.filter(is_completed=True)
    elif status_filter == 'draft':
        resumes = resumes.filter(is_completed=False)

    valid_sorts = ['-updated_at', 'updated_at', 'title', '-completion_percentage']
    if sort_by in valid_sorts:
        resumes = resumes.order_by(sort_by)
    else:
        resumes = resumes.order_by('-updated_at')

    templates = ResumeTemplate.objects.filter(is_active=True).order_by('display_order')
    versions = ResumeVersion.objects.filter(resume__user=user).select_related('resume', 'resume__template').order_by('-created_at')
    archived_count = Resume.objects.filter(user=user, is_archived=True).count()

    return render(request, 'resumes/list.html', {
        'resumes': resumes,
        'query': query,
        'status_filter': status_filter,
        'sort_by': sort_by,
        'filter_mode': filter_mode,
        'versions': versions,
        'archived_count': archived_count,
        'templates': templates,
    })

@login_required
def resume_create_view(request):
    templates = ResumeTemplate.objects.filter(is_active=True).select_related('category').order_by('display_order')
    categories = TemplateCategory.objects.filter(is_active=True)
    can_use_pro = user_has_pro_templates(request.user)
    selected_code = request.GET.get('template') or request.session.get('selected_template_code') or 'modern_professional'
    selected_template = templates.filter(code=selected_code).first()
    if not selected_template or not can_user_use_template(request.user, selected_template):
        selected_template = templates.filter(is_premium=False).first() or templates.first()
    selected_code = selected_template.code if selected_template else 'modern_professional'
    draft = request.session.get('create_resume_draft', {})

    if request.method == 'POST':
        # Server-side subscription plan quota check
        sub = getattr(request.user, 'subscription', None)
        if sub and sub.plan and sub.plan.max_resumes > 0:
            active_count = Resume.objects.filter(user=request.user, is_archived=False).count()
            if active_count >= sub.plan.max_resumes:
                messages.warning(
                    request,
                    f"You have reached your {sub.plan.name} limit ({sub.plan.max_resumes} active resumes). Upgrade to Pro for expanded capacity."
                )
                return redirect('subscriptions:plans')

        title = request.POST.get('title', '').strip() or 'My Professional Resume'
        template_id = request.POST.get('template_id', '').strip()
        template_code = request.POST.get('template_code', selected_code).strip()
        target_role = request.POST.get('target_role', '').strip()

        template_obj = None
        if template_id.isdigit():
            template_obj = ResumeTemplate.objects.filter(id=int(template_id), is_active=True).first()
        if not template_obj:
            template_obj = ResumeTemplate.objects.filter(code=template_code, is_active=True).first() or templates.first()

        if template_obj and not can_user_use_template(request.user, template_obj):
            messages.warning(
                request,
                f"'{template_obj.name}' requires an active Pro plan. Select a Free template or upgrade to continue."
            )
            return redirect('subscriptions:plans')

        new_resume = Resume.objects.create(
            user=request.user,
            title=title,
            template=template_obj,
            target_job_role=target_role,
            primary_color=template_obj.default_primary_color if template_obj else '#4F46E5',
            accent_color=template_obj.default_secondary_color if template_obj else '#7C3AED',
            font_family=template_obj.default_font_family if template_obj else "'Inter', sans-serif"
        )

        # Persist selected template code & clear draft state
        if template_obj:
            request.session['selected_template_code'] = template_obj.code
        request.session.pop('create_resume_draft', None)

        # Pre-populate Personal Information from user profile
        profile = getattr(request.user, 'profile', None)
        full_name = f"{request.user.first_name} {request.user.last_name}".strip() or request.user.username

        PersonalInformation.objects.create(
            resume=new_resume,
            full_name=full_name,
            professional_title=target_role or (profile.get_target_role_display() if profile else ''),
            email=request.user.email,
            phone=profile.phone if profile else '',
            location=profile.location if profile else '',
            linkedin_url=profile.linkedin if profile else '',
            github_url=profile.github if profile else '',
            website_url=profile.website if profile else '',
        )

        new_resume.calculate_completion()
        messages.success(request, f"Resume '{new_resume.title}' created successfully! Let's fill out your details.")
        return redirect('resumes:edit', resume_id=new_resume.id)

    return render(request, 'resumes/create.html', {
        'templates': templates,
        'categories': categories,
        'selected_code': selected_code,
        'selected_template': selected_template,
        'can_use_pro': can_use_pro,
        'draft': draft,
    })

@login_required
def resume_edit_view(request, resume_id):
    resume = get_object_or_404(Resume, id=resume_id, user=request.user)
    p_info, _ = PersonalInformation.objects.get_or_create(resume=resume)
    templates = ResumeTemplate.objects.filter(is_active=True).select_related('category').order_by('display_order')
    categories = TemplateCategory.objects.filter(is_active=True).order_by('display_order')
    can_use_pro = user_has_pro_templates(request.user)
    selected_template = resume.template or templates.first()

    # Initial rendered HTML for live preview
    rendered_preview = render_resume_html(resume)

    return render(request, 'resumes/builder.html', {
        'resume': resume,
        'p_info': p_info,
        'templates': templates,
        'categories': categories,
        'can_use_pro': can_use_pro,
        'selected_template': selected_template,
        'rendered_preview': rendered_preview,
    })


@csrf_protect
@login_required
def resume_switch_template_api(request, resume_id):
    """
    Securely switch ONLY the template of an owned resume without touching any user resume content.
    Enforces ownership, active template validation, and Pro plan entitlement.
    """
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'POST method required'}, status=405)

    resume = get_object_or_404(Resume, id=resume_id, user=request.user)
    try:
        data = json.loads(request.body.decode('utf-8')) if request.content_type == 'application/json' else request.POST
    except Exception:
        data = request.POST

    tpl_id = data.get('template_id')
    tpl_code = (data.get('template_code') or '').strip()

    tpl = None
    if tpl_id:
        tpl = ResumeTemplate.objects.filter(id=tpl_id, is_active=True).select_related('category').first()
    elif tpl_code:
        tpl = ResumeTemplate.objects.filter(code=tpl_code, is_active=True).select_related('category').first()

    if not tpl:
        return JsonResponse({'status': 'error', 'success': False, 'message': 'Template not found or inactive.'}, status=404)

    if not can_user_use_template(request.user, tpl):
        return JsonResponse({
            'status': 'error',
            'success': False,
            'upgrade_required': True,
            'message': f"'{tpl.name}' is a Pro template. Upgrade your subscription to switch to Pro templates.",
        }, status=403)

    from django.db import transaction
    with transaction.atomic():
        resume.template = tpl
        resume.save(update_fields=['template', 'updated_at'])
    request.session['selected_template_code'] = tpl.code

    rendered_html = render_resume_html(resume)
    return JsonResponse({
        'status': 'success',
        'success': True,
        'message': f"Resume template updated successfully to '{tpl.name}'.",
        'resume_id': resume.id,
        'template_id': tpl.id,
        'template_name': tpl.name,
        'preview_updated': True,
        'template': serialize_template_summary(tpl, can_use_pro=True),
        'rendered_html': rendered_html,
        'completion_percentage': resume.completion_percentage,
    })

@login_required
def resume_preview_view(request, resume_id):
    resume = get_object_or_404(Resume, id=resume_id, user=request.user)
    templates = ResumeTemplate.objects.filter(is_active=True).order_by('display_order')
    rendered_preview = render_resume_html(resume)

    return render(request, 'resumes/preview.html', {
        'resume': resume,
        'templates': templates,
        'rendered_preview': rendered_preview,
    })

@login_required
def resume_duplicate_view(request, resume_id):
    original = get_object_or_404(Resume, id=resume_id, user=request.user)

    # 1. Duplicate Resume
    copy_resume = Resume.objects.create(
        user=request.user,
        title=f"Copy of {original.title}",
        template=original.template,
        primary_color=original.primary_color,
        accent_color=original.accent_color,
        font_family=original.font_family,
        font_size=original.font_size,
        section_spacing=original.section_spacing,
        page_margins=original.page_margins,
        heading_style=original.heading_style,
        show_profile_photo=original.show_profile_photo,
        target_job_role=original.target_job_role,
    )

    # 2. Duplicate Personal Information
    if hasattr(original, 'personal_info'):
        p = original.personal_info
        PersonalInformation.objects.create(
            resume=copy_resume,
            full_name=p.full_name,
            professional_title=p.professional_title,
            email=p.email,
            phone=p.phone,
            location=p.location,
            address=p.address,
            linkedin_url=p.linkedin_url,
            github_url=p.github_url,
            portfolio_url=p.portfolio_url,
            website_url=p.website_url,
            summary=p.summary,
            career_objective=p.career_objective,
        )

    # 3. Duplicate all related section items
    for edu in original.educations.all():
        Education.objects.create(
            resume=copy_resume,
            degree=edu.degree,
            specialization=edu.specialization,
            institution=edu.institution,
            location=edu.location,
            start_date=edu.start_date,
            end_date=edu.end_date,
            is_current=edu.is_current,
            cgpa_or_percentage=edu.cgpa_or_percentage,
            coursework=edu.coursework,
            achievements=edu.achievements,
            display_order=edu.display_order,
        )

    for exp in original.experiences.all():
        Experience.objects.create(
            resume=copy_resume,
            job_title=exp.job_title,
            company=exp.company,
            employment_type=exp.employment_type,
            location=exp.location,
            start_date=exp.start_date,
            end_date=exp.end_date,
            is_current=exp.is_current,
            responsibilities=exp.responsibilities,
            achievements=exp.achievements,
            display_order=exp.display_order,
        )

    for sk in original.skills.all():
        Skill.objects.create(
            resume=copy_resume,
            name=sk.name,
            category=sk.category,
            proficiency=sk.proficiency,
            display_order=sk.display_order,
        )

    for pr in original.projects.all():
        Project.objects.create(
            resume=copy_resume,
            title=pr.title,
            description=pr.description,
            technologies=pr.technologies,
            duration=pr.duration,
            github_url=pr.github_url,
            live_demo_url=pr.live_demo_url,
            key_contributions=pr.key_contributions,
            display_order=pr.display_order,
        )

    for cert in original.certifications.all():
        Certification.objects.create(
            resume=copy_resume,
            name=cert.name,
            issuing_organization=cert.issuing_organization,
            issue_date=cert.issue_date,
            display_order=cert.display_order,
        )

    for lang in original.languages.all():
        Language.objects.create(
            resume=copy_resume,
            name=lang.name,
            proficiency=lang.proficiency,
            display_order=lang.display_order,
        )

    copy_resume.calculate_completion()
    messages.success(request, f"Resume duplicated as '{copy_resume.title}'.")
    return redirect('resumes:list')

@login_required
def resume_delete_view(request, resume_id):
    resume = get_object_or_404(Resume, id=resume_id, user=request.user)
    title = resume.title
    resume.delete()
    messages.info(request, f"Resume '{title}' was deleted.")
    return redirect('resumes:list')

@login_required
def resume_rename_view(request, resume_id):
    resume = get_object_or_404(Resume, id=resume_id, user=request.user)
    if request.method == 'POST':
        new_title = request.POST.get('title', '').strip()
        if new_title:
            resume.title = new_title
            resume.save()
            messages.success(request, f"Resume renamed to '{new_title}'.")
        else:
            messages.error(request, "Resume title cannot be empty.")
    return redirect('resumes:list')

@login_required
def resume_archive_view(request, resume_id):
    resume = get_object_or_404(Resume, id=resume_id, user=request.user)
    resume.is_archived = True
    resume.save()
    messages.info(request, f"Resume '{resume.title}' was moved to archive.")
    return redirect('resumes:list')

@login_required
def resume_unarchive_view(request, resume_id):
    resume = get_object_or_404(Resume, id=resume_id, user=request.user)
    resume.is_archived = False
    resume.save()
    messages.success(request, f"Resume '{resume.title}' restored from archive.")
    return redirect('resumes:list')

@login_required
def resume_save_version_view(request, resume_id):
    resume = get_object_or_404(Resume, id=resume_id, user=request.user)
    latest = resume.versions.first()
    next_ver = (latest.version_number + 1) if latest else 1
    p_info = getattr(resume, 'personal_info', None)
    snapshot = {
        'title': resume.title,
        'target_job_role': resume.target_job_role,
        'template': resume.template.name if resume.template else 'Modern Professional',
        'completion_percentage': resume.completion_percentage,
        'summary': p_info.summary if p_info else '',
    }
    ResumeVersion.objects.create(
        resume=resume,
        version_number=next_ver,
        title=f"{resume.title} (v{next_ver})",
        snapshot_data=snapshot
    )
    messages.success(request, f"Saved snapshot version v{next_ver} for '{resume.title}'.")
    return redirect(f"/resumes/?filter=versions")

@login_required
def resume_data_api(request, resume_id):
    resume = get_object_or_404(Resume, id=resume_id, user=request.user)
    rendered_html = render_resume_html(resume)
    return JsonResponse({
        'status': 'success',
        'rendered_html': rendered_html,
        'completion_percentage': resume.completion_percentage,
    })

@csrf_protect
@login_required
def resume_autosave_api(request):
    """
    High-performance autosave API endpoint.
    Receives JSON payload, updates resume metadata, personal info, and all section items,
    recalculates completion score, and returns updated rendered HTML for live preview.
    """
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'POST method required'}, status=405)

    try:
        data = json.loads(request.body.decode('utf-8'))
        resume_id = data.get('resume_id')
        resume = get_object_or_404(Resume, id=resume_id, user=request.user)

        # 1. Update basic resume info & styling
        if 'title' in data: resume.title = data['title'].strip() or resume.title
        if 'primary_color' in data: resume.primary_color = data['primary_color']
        if 'accent_color' in data: resume.accent_color = data['accent_color']
        if 'font_family' in data: resume.font_family = data['font_family']
        if 'target_job_role' in data: resume.target_job_role = data['target_job_role']
        if 'show_profile_photo' in data: resume.show_profile_photo = bool(data['show_profile_photo'])

        if 'template_code' in data or 'template_id' in data:
            tpl = None
            if data.get('template_id'):
                tpl = ResumeTemplate.objects.filter(id=data['template_id'], is_active=True).first()
            if not tpl and data.get('template_code'):
                tpl = ResumeTemplate.objects.filter(code=data['template_code'], is_active=True).first()
            if tpl:
                if not can_user_use_template(request.user, tpl):
                    return JsonResponse({
                        'status': 'error',
                        'upgrade_required': True,
                        'message': f"'{tpl.name}' requires an active Pro subscription.",
                    }, status=403)
                resume.template = tpl

        resume.save()

        # 2. Update Personal Info
        if 'personal_info' in data:
            p_data = data['personal_info']
            p_info, _ = PersonalInformation.objects.get_or_create(resume=resume)
            p_info.full_name = p_data.get('full_name', p_info.full_name)
            p_info.professional_title = p_data.get('professional_title', p_info.professional_title)
            p_info.email = p_data.get('email', p_info.email)
            p_info.phone = p_data.get('phone', p_info.phone)
            p_info.location = p_data.get('location', p_info.location)
            p_info.address = p_data.get('address', p_info.address)
            p_info.linkedin_url = p_data.get('linkedin_url', p_info.linkedin_url)
            p_info.github_url = p_data.get('github_url', p_info.github_url)
            p_info.portfolio_url = p_data.get('portfolio_url', p_info.portfolio_url)
            p_info.summary = p_data.get('summary', p_info.summary)
            p_info.career_objective = p_data.get('career_objective', p_info.career_objective)
            p_info.save()

        # 3. Synchronize Educations (if provided)
        if 'educations' in data:
            resume.educations.all().delete()
            for idx, item in enumerate(data['educations']):
                if item.get('degree') or item.get('institution'):
                    Education.objects.create(
                        resume=resume,
                        degree=item.get('degree', ''),
                        specialization=item.get('specialization', ''),
                        institution=item.get('institution', ''),
                        location=item.get('location', ''),
                        start_date=item.get('start_date', ''),
                        end_date=item.get('end_date', ''),
                        cgpa_or_percentage=item.get('cgpa_or_percentage', ''),
                        coursework=item.get('coursework', ''),
                        display_order=idx
                    )

        # 4. Synchronize Experiences
        if 'experiences' in data:
            resume.experiences.all().delete()
            for idx, item in enumerate(data['experiences']):
                if item.get('job_title') or item.get('company'):
                    Experience.objects.create(
                        resume=resume,
                        job_title=item.get('job_title', ''),
                        company=item.get('company', ''),
                        location=item.get('location', ''),
                        start_date=item.get('start_date', ''),
                        end_date=item.get('end_date', ''),
                        responsibilities=item.get('responsibilities', ''),
                        achievements=item.get('achievements', ''),
                        display_order=idx
                    )

        # 4B. Synchronize Internships
        if 'internships' in data:
            resume.internships.all().delete()
            for idx, item in enumerate(data['internships']):
                if item.get('job_title') or item.get('organization'):
                    Internship.objects.create(
                        resume=resume,
                        job_title=item.get('job_title', ''),
                        organization=item.get('organization', ''),
                        location=item.get('location', ''),
                        start_date=item.get('start_date', ''),
                        end_date=item.get('end_date', ''),
                        description=item.get('description', ''),
                        display_order=idx
                    )

        # 5. Synchronize Skills
        if 'skills' in data:
            resume.skills.all().delete()
            for idx, item in enumerate(data['skills']):
                name = item.get('name', '').strip() if isinstance(item, dict) else str(item).strip()
                if name:
                    Skill.objects.create(
                        resume=resume,
                        name=name,
                        category=item.get('category', 'technical') if isinstance(item, dict) else 'technical',
                        display_order=idx
                    )

        # 6. Synchronize Projects
        if 'projects' in data:
            resume.projects.all().delete()
            for idx, item in enumerate(data['projects']):
                if item.get('title'):
                    Project.objects.create(
                        resume=resume,
                        title=item.get('title', ''),
                        description=item.get('description', ''),
                        technologies=item.get('technologies', ''),
                        duration=item.get('duration', ''),
                        github_url=item.get('github_url', ''),
                        live_demo_url=item.get('live_demo_url', ''),
                        display_order=idx
                    )

        # 7. Synchronize Certifications
        if 'certifications' in data:
            resume.certifications.all().delete()
            for idx, item in enumerate(data['certifications']):
                if item.get('name'):
                    Certification.objects.create(
                        resume=resume,
                        name=item.get('name', ''),
                        issuing_organization=item.get('issuing_organization', ''),
                        issue_date=item.get('issue_date', ''),
                        display_order=idx
                    )

        # 8. Synchronize Achievements
        if 'achievements' in data:
            resume.achievements.all().delete()
            for idx, item in enumerate(data['achievements']):
                if item.get('title'):
                    Achievement.objects.create(
                        resume=resume,
                        title=item.get('title', ''),
                        issuer=item.get('issuer', ''),
                        date=item.get('date', ''),
                        description=item.get('description', ''),
                        display_order=idx
                    )

        # 9. Synchronize Languages
        if 'languages' in data:
            resume.languages.all().delete()
            valid_prof = dict(Language.PROFICIENCY_LEVELS)
            for idx, item in enumerate(data['languages']):
                if item.get('name'):
                    prof = item.get('proficiency', 'fluent')
                    if prof not in valid_prof:
                        prof = 'fluent'
                    Language.objects.create(
                        resume=resume,
                        name=item.get('name', ''),
                        proficiency=prof,
                        display_order=idx
                    )

        # 10. Synchronize Additional Sections
        if 'additional_sections' in data:
            resume.additional_sections.all().delete()
            valid_types = dict(AdditionalSection.SECTION_TYPES)
            for idx, item in enumerate(data['additional_sections']):
                if item.get('section_title'):
                    sec_type = item.get('section_type', 'custom')
                    if sec_type not in valid_types:
                        sec_type = 'custom'
                    AdditionalSection.objects.create(
                        resume=resume,
                        section_title=item.get('section_title', ''),
                        section_type=sec_type,
                        content=item.get('content', ''),
                        display_order=idx
                    )

        # Recalculate completion score
        pct = resume.calculate_completion()
        rendered_html = render_resume_html(resume)

        return JsonResponse({
            'status': 'success',
            'success': True,
            'resume_id': resume.id,
            'template_id': resume.template.id if resume.template else None,
            'template_name': resume.template.name if resume.template else '',
            'completion_percentage': pct,
            'rendered_html': rendered_html,
            'updated_at': resume.updated_at.strftime('%H:%M:%S'),
        })

    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)

@login_required
def resume_export_pdf_view(request, resume_id):
    resume = get_object_or_404(Resume, id=resume_id, user=request.user)
    try:
        pdf_buffer = generate_pdf_resume(resume)
    except Exception as e:
        messages.error(request, f"Unable to generate PDF resume: {str(e)}")
        return redirect('resumes:edit', resume_id=resume.id)

    file_name = f"{resume.title.replace(' ', '_')}_{timezone.now().strftime('%Y%m%d')}.pdf"

    # Save GeneratedDocument record
    try:
        GeneratedDocument.objects.create(
            user=request.user,
            resume=resume,
            document_type='pdf',
            file_name=file_name,
            file_size_kb=max(1, len(pdf_buffer.getvalue()) // 1024)
        )
    except Exception:
        pass

    response = HttpResponse(pdf_buffer.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{file_name}"'
    return response

@login_required
def resume_export_docx_view(request, resume_id):
    resume = get_object_or_404(Resume, id=resume_id, user=request.user)

    # Check subscription permission for docx export
    sub = getattr(request.user, 'subscription', None)
    if sub and sub.plan and not sub.plan.allow_docx_export:
        messages.warning(request, "Word (.docx) export is available on Pro and Premium plans. Upgraded accounts get full editable Word exports.")
        return redirect('subscriptions:plans')

    docx_buffer = generate_docx_resume(resume)
    file_name = f"{resume.title.replace(' ', '_')}_{timezone.now().strftime('%Y%m%d')}.docx"

    # Save GeneratedDocument record
    GeneratedDocument.objects.create(
        user=request.user,
        resume=resume,
        document_type='docx',
        file_name=file_name,
        file_size_kb=max(1, len(docx_buffer.getvalue()) // 1024)
    )

    response = HttpResponse(
        docx_buffer.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    )
    response['Content-Disposition'] = f'attachment; filename="{file_name}"'
    return response
