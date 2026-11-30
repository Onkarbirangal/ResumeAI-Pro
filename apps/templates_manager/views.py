import json
from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse
from django.db.models import Q
from django.views.decorators.csrf import csrf_protect
from apps.templates_manager.models import ResumeTemplate, TemplateCategory, TemplateFavorite
from apps.templates_manager.renderer import (
    can_user_use_template,
    render_resume_html,
    render_sample_template_preview,
    serialize_template_summary,
    user_has_pro_templates,
)
from apps.resumes.models import Resume


def _resolve_selected_template(request, all_templates, target_resume=None):
    """Resolve currently selected template across URL query, target resume, and session."""
    if target_resume and target_resume.template:
        return target_resume.template

    selected_param = (request.GET.get('selected') or request.GET.get('template') or '').strip()
    if selected_param:
        if selected_param.isdigit():
            tpl = all_templates.filter(id=int(selected_param)).first()
            if tpl:
                return tpl
        else:
            tpl = all_templates.filter(code=selected_param).first()
            if tpl:
                return tpl

    session_code = request.session.get('selected_template_code', '').strip()
    if session_code:
        tpl = all_templates.filter(code=session_code).first()
        if tpl:
            return tpl

    return all_templates.filter(code='modern_professional').first() or all_templates.first()


def template_gallery_view(request):
    cat_slug = request.GET.get('category', '').strip()
    fav_filter = request.GET.get('filter') == 'favorites'
    search_q = request.GET.get('q', '').strip()
    tier_filter = request.GET.get('tier', 'all').strip()
    ats_filter = request.GET.get('ats', 'all').strip()
    sort_by = request.GET.get('sort', 'order').strip()

    categories = TemplateCategory.objects.filter(is_active=True).order_by('display_order')
    all_templates = ResumeTemplate.objects.filter(is_active=True).select_related('category')
    templates = all_templates
    total_count = templates.count()

    if cat_slug:
        templates = templates.filter(category__slug=cat_slug)

    if search_q:
        templates = templates.filter(Q(name__icontains=search_q) | Q(description__icontains=search_q))

    if tier_filter == 'free':
        templates = templates.filter(is_premium=False)
    elif tier_filter == 'pro':
        templates = templates.filter(is_premium=True)

    if ats_filter == 'yes':
        templates = templates.filter(ats_optimized=True)

    fav_ids = []
    user_resumes = []
    target_resume = None
    if request.user.is_authenticated:
        fav_ids = list(TemplateFavorite.objects.filter(user=request.user).values_list('template_id', flat=True))
        user_resumes = Resume.objects.filter(user=request.user, is_archived=False).select_related('template').order_by('-updated_at')
        resume_id_param = request.GET.get('resume_id', '').strip()
        if resume_id_param.isdigit():
            target_resume = get_object_or_404(Resume, id=int(resume_id_param), user=request.user)

    if fav_filter and request.user.is_authenticated:
        templates = templates.filter(id__in=fav_ids)

    if sort_by == 'name':
        templates = templates.order_by('name')
    elif sort_by == 'newest':
        templates = templates.order_by('-created_at')
    else:
        templates = templates.order_by('display_order')

    selected_template = _resolve_selected_template(request, all_templates, target_resume=target_resume)
    can_use_pro = user_has_pro_templates(request.user)
    base_template = 'base_user.html' if request.user.is_authenticated else 'base_public.html'

    return render(request, 'templates_gallery/gallery.html', {
        'base_template': base_template,
        'templates': templates,
        'categories': categories,
        'selected_cat': cat_slug,
        'search_q': search_q,
        'tier_filter': tier_filter,
        'ats_filter': ats_filter,
        'sort_by': sort_by,
        'fav_filter': fav_filter,
        'fav_ids': fav_ids,
        'total_count': total_count,
        'selected_template': selected_template,
        'target_resume': target_resume,
        'user_resumes': user_resumes,
        'can_use_pro': can_use_pro,
        'create_draft': request.session.get('create_resume_draft', {}),
    })


def template_detail_view(request, code):
    template = get_object_or_404(ResumeTemplate, code=code)
    base_template = 'base_user.html' if request.user.is_authenticated else 'base_public.html'
    return render(request, 'templates_gallery/detail.html', {
        'template': template,
        'base_template': base_template,
        'sample_preview_html': render_sample_template_preview(template),
        'can_use_pro': user_has_pro_templates(request.user),
        'is_selected': request.session.get('selected_template_code') == template.code,
    })


def template_preview_api(request, code):
    """Return authentic rendered sample HTML and template metadata for the Bootstrap 5 Preview Modal."""
    tpl = get_object_or_404(ResumeTemplate, code=code, is_active=True)
    can_use_pro = user_has_pro_templates(request.user)
    return JsonResponse({
        'status': 'success',
        'template': serialize_template_summary(tpl, can_use_pro=can_use_pro),
        'preview_html': render_sample_template_preview(tpl),
    })


@csrf_protect
def select_template_api(request):
    """
    Persist selected template in Django session (and optionally apply directly to an owned Resume record).
    Enforces ownership checks and server-side Pro subscription entitlements.
    """
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'POST method required'}, status=405)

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
        return JsonResponse({'status': 'error', 'message': 'Selected template was not found.'}, status=404)

    if not can_user_use_template(request.user, tpl):
        return JsonResponse({
            'status': 'error',
            'upgrade_required': True,
            'message': f"'{tpl.name}' is a Pro template. Upgrade to Pro to select and export Pro designs.",
        }, status=403)

    request.session['selected_template_code'] = tpl.code

    # Preserve draft create wizard fields when present
    if any(k in data for k in ('draft_title', 'draft_target_role', 'draft_career_level')):
        draft = request.session.get('create_resume_draft', {})
        if 'draft_title' in data:
            draft['title'] = str(data.get('draft_title') or '')[:200]
        if 'draft_target_role' in data:
            draft['target_role'] = str(data.get('draft_target_role') or '')[:150]
        if 'draft_career_level' in data:
            draft['career_level'] = str(data.get('draft_career_level') or '')[:80]
        request.session['create_resume_draft'] = draft

    rendered_html = None
    resume_id = data.get('resume_id')
    if resume_id:
        if not request.user.is_authenticated:
            return JsonResponse({'status': 'error', 'message': 'Authentication required to modify a resume.'}, status=401)
        resume = get_object_or_404(Resume, id=resume_id, user=request.user)
        resume.template = tpl
        resume.save(update_fields=['template', 'updated_at'])
        rendered_html = render_resume_html(resume)

    can_use_pro = user_has_pro_templates(request.user)
    return JsonResponse({
        'status': 'success',
        'template': serialize_template_summary(tpl, can_use_pro=can_use_pro),
        'rendered_html': rendered_html,
    })


def toggle_favorite_api(request, template_id):
    if not request.user.is_authenticated:
        return JsonResponse({'status': 'error', 'message': 'Authentication required'}, status=401)

    template = get_object_or_404(ResumeTemplate, id=template_id)
    fav = TemplateFavorite.objects.filter(user=request.user, template=template).first()

    if fav:
        fav.delete()
        is_fav = False
    else:
        TemplateFavorite.objects.create(user=request.user, template=template)
        is_fav = True

    return JsonResponse({'status': 'success', 'is_favorite': is_fav})
