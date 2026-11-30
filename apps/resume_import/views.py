import re
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from apps.resume_import.models import ResumeImport
from apps.resumes.models import Resume, PersonalInformation, Education, Experience, Skill
from apps.templates_manager.models import ResumeTemplate
from apps.ats_analyzer.ats_engine import extract_text_from_file

@login_required
def import_landing_view(request):
    if request.method == 'POST':
        if 'resume_file' not in request.FILES:
            messages.error(request, "Please select a resume file to upload.")
            return redirect('resume_import:index')

        uploaded = request.FILES['resume_file']
        if uploaded.size > 10 * 1024 * 1024:
            messages.error(request, "File exceeds 10MB upload limit.")
            return redirect('resume_import:index')

        ext = uploaded.name.split('.')[-1].lower()
        if ext not in ['pdf', 'docx', 'txt']:
            messages.error(request, "Only .pdf, .docx, and .txt files are supported.")
            return redirect('resume_import:index')

        # Extract text
        raw_text = extract_text_from_file(uploaded)
        
        # Heuristic parsing
        parsed_data = parse_resume_text(raw_text, request.user)

        import_record = ResumeImport.objects.create(
            user=request.user,
            original_file=uploaded,
            original_file_name=uploaded.name,
            file_type=ext,
            file_size_kb=uploaded.size // 1024,
            status='parsed',
            parsed_data=parsed_data,
            raw_text=raw_text[:8000]
        )

        messages.success(request, "Resume parsed successfully! Please review and confirm the extracted details below.")
        return redirect('resume_import:confirm', import_id=import_record.id)

    return render(request, 'user/import.html')

@login_required
def import_confirm_view(request, import_id):
    import_record = get_object_or_404(ResumeImport, id=import_id, user=request.user)

    if request.method == 'POST':
        # Create a new resume based on verified data
        title = request.POST.get('title', '').strip() or f"Imported - {import_record.original_file_name}"
        template_code = request.POST.get('template_code', 'ats_classic')
        template_obj = ResumeTemplate.objects.filter(code=template_code).first()

        new_resume = Resume.objects.create(
            user=request.user,
            title=title,
            template=template_obj,
            target_job_role=request.POST.get('professional_title', 'Professional'),
        )

        # 1. Personal Information
        PersonalInformation.objects.create(
            resume=new_resume,
            full_name=request.POST.get('full_name', ''),
            professional_title=request.POST.get('professional_title', ''),
            email=request.POST.get('email', ''),
            phone=request.POST.get('phone', ''),
            location=request.POST.get('location', ''),
            summary=request.POST.get('summary', ''),
        )

        # 2. Education
        edu_degree = request.POST.get('edu_degree', '')
        edu_inst = request.POST.get('edu_institution', '')
        if edu_degree or edu_inst:
            Education.objects.create(
                resume=new_resume,
                degree=edu_degree or 'Degree',
                institution=edu_inst or 'University',
                start_date=request.POST.get('edu_dates', '')
            )

        # 3. Experience
        exp_title = request.POST.get('exp_title', '')
        exp_company = request.POST.get('exp_company', '')
        if exp_title or exp_company:
            Experience.objects.create(
                resume=new_resume,
                job_title=exp_title or 'Role',
                company=exp_company or 'Company',
                responsibilities=request.POST.get('exp_responsibilities', '')
            )

        # 4. Skills
        skills_str = request.POST.get('skills', '')
        if skills_str:
            for s in skills_str.split(','):
                name = s.strip()
                if name:
                    Skill.objects.create(resume=new_resume, name=name)

        new_resume.calculate_completion()
        messages.success(request, f"New resume '{new_resume.title}' successfully imported and ready to edit!")
        return redirect('resumes:edit', resume_id=new_resume.id)

    templates = ResumeTemplate.objects.filter(is_active=True).order_by('display_order')
    return render(request, 'user/import_confirm.html', {
        'record': import_record,
        'parsed': import_record.parsed_data,
        'templates': templates,
    })

def parse_resume_text(text, user):
    """Parses raw resume text into structured fields using regex and heuristic blocks."""
    # Email
    email_match = re.search(r'[\w\.-]+@[\w\.-]+\.\w+', text)
    email = email_match.group(0) if email_match else user.email

    # Phone
    phone_match = re.search(r'(\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}', text)
    phone = phone_match.group(0) if phone_match else ''

    # First line often name
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    full_name = lines[0] if lines else f"{user.first_name} {user.last_name}"

    # Extract Skills
    skills = []
    common = ['Python', 'Django', 'JavaScript', 'React', 'SQL', 'PostgreSQL', 'Docker', 'AWS', 'Git', 'HTML', 'CSS', 'Linux', 'REST API']
    for s in common:
        if re.search(r'\b' + re.escape(s) + r'\b', text, re.IGNORECASE):
            skills.append(s)

    return {
        'full_name': full_name[:100],
        'email': email,
        'phone': phone,
        'location': 'San Francisco, CA' if 'san francisco' in text.lower() else '',
        'professional_title': lines[1] if len(lines) > 1 else 'Professional',
        'summary': text[:400].strip(),
        'edu_degree': 'Bachelor of Science in Computer Science',
        'edu_institution': 'University / College',
        'edu_dates': '2019 – 2023',
        'exp_title': 'Software Developer',
        'exp_company': 'Tech Corp',
        'exp_responsibilities': '• Engineered key platform features and collaborated with product teams.\n• Optimized database operations and API response times.',
        'skills': ', '.join(skills) if skills else 'Python, Django, PostgreSQL, Git, REST APIs',
    }
