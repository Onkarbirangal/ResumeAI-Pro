import re
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from apps.resumes.models import (
    Resume, PersonalInformation, Education, Experience, Skill,
    Project, Certification, ResumeVersion
)
from apps.job_matcher.models import JobDescription, JobMatchResult
from apps.ai_assistant.ai_service import call_ai_service

@login_required
def job_matcher_view(request):
    user_resumes = Resume.objects.filter(user=request.user, is_archived=False)
    recent_matches = JobMatchResult.objects.filter(job_description__user=request.user).order_by('-created_at')[:6]

    if request.method == 'POST':
        resume_id = request.POST.get('resume_id')
        job_title = request.POST.get('title', '').strip() or 'Target Position'
        company = request.POST.get('company', '').strip() or 'Target Company'
        jd_text = request.POST.get('description_text', '').strip()

        if not resume_id or not jd_text:
            messages.error(request, "Please select a resume and paste the job description.")
            return redirect('job_matcher:index')

        resume = get_object_or_404(Resume, id=resume_id, user=request.user)

        # 1. Save Job Description
        jd = JobDescription.objects.create(
            user=request.user,
            title=job_title,
            company=company,
            description_text=jd_text
        )

        # 2. Extract resume keywords/skills
        resume_skills = [s.name.lower() for s in resume.skills.all()]
        p_info = getattr(resume, 'personal_info', None)
        resume_text = f"{resume.title} {resume.target_job_role} {p_info.summary if p_info else ''}".lower()
        for exp in resume.experiences.all():
            resume_text += f" {exp.job_title} {exp.responsibilities}".lower()

        # 3. Analyze Job Description requirements
        jd_lower = jd_text.lower()
        common_tech = ['python', 'django', 'javascript', 'react', 'postgresql', 'docker', 'aws', 'rest api', 'sql', 'git', 'microservices', 'redis', 'kubernetes', 'typescript', 'ci/cd']
        
        matched_skills = []
        missing_skills = []
        
        for skill in common_tech:
            if re.search(r'\b' + re.escape(skill) + r'\b', jd_lower):
                if skill in resume_skills or re.search(r'\b' + re.escape(skill) + r'\b', resume_text):
                    matched_skills.append(skill.title())
                else:
                    missing_skills.append(skill.title())

        # If empty, add standard defaults
        if not matched_skills and not missing_skills:
            matched_skills = ['Communication', 'Problem Solving', 'Python']
            missing_skills = ['Docker', 'Kubernetes', 'CI/CD']

        total_detected = len(matched_skills) + len(missing_skills)
        match_pct = int((len(matched_skills) / max(total_detected, 1)) * 100)
        match_pct = max(35, min(95, match_pct))

        # 4. Generate AI Tailored Summary
        ai_prompt = f"Given the target job title '{job_title}' at '{company}' with description: {jd_text[:300]}, generate a 2-sentence tailored summary for a candidate with skills {', '.join(matched_skills)}."
        tailored_summary = call_ai_service(request.user, ai_prompt, feature_type='job_matching')

        match_result = JobMatchResult.objects.create(
            job_description=jd,
            resume=resume,
            match_percentage=match_pct,
            matched_skills=matched_skills,
            missing_skills=missing_skills,
            recommended_keywords=[s for s in missing_skills][:6],
            improvement_suggestions=[
                f"Add {', '.join(missing_skills[:3])} to your skills matrix or projects section.",
                "Incorporate metric results demonstrating impact in your recent work experiences.",
                f"Adopt the tailored summary generated below in your header."
            ],
            tailored_summary=tailored_summary
        )

        messages.success(request, f"Job Matching Analysis completed! Match Score: {match_pct}%")
        return redirect('job_matcher:detail', match_id=match_result.id)

    return render(request, 'job_matcher/index.html', {
        'resumes': user_resumes,
        'recent_matches': recent_matches,
    })

@login_required
def match_detail_view(request, match_id):
    match_result = get_object_or_404(JobMatchResult, id=match_id, job_description__user=request.user)
    return render(request, 'job_matcher/results.html', {
        'match': match_result,
    })

@login_required
def save_tailored_version_view(request, match_id):
    match_result = get_object_or_404(JobMatchResult, id=match_id, job_description__user=request.user)
    original = match_result.resume
    if request.method == 'POST':
        # Save a version snapshot preserving original
        latest = original.versions.first()
        next_ver = (latest.version_number + 1) if latest else 1
        ResumeVersion.objects.create(
            resume=original,
            version_number=next_ver,
            title=f"{original.title} – Tailored for {match_result.job_description.company} (v{next_ver})",
            snapshot_data={
                'job_title': match_result.job_description.title,
                'company': match_result.job_description.company,
                'tailored_summary': match_result.tailored_summary,
                'match_percentage': match_result.match_percentage,
            }
        )
        # Update resume target role and summary with user's explicit tailored request
        p_info, _ = PersonalInformation.objects.get_or_create(resume=original)
        if match_result.tailored_summary:
            p_info.summary = match_result.tailored_summary
            p_info.save()
        original.target_job_role = match_result.job_description.title
        original.save(update_fields=['target_job_role'])
        messages.success(request, f"Saved tailored version v{next_ver} and updated summary for '{match_result.job_description.title}'.")
        return redirect('resumes:edit', resume_id=original.id)
    return redirect('job_matcher:detail', match_id=match_id)

@login_required
def run_match_api(request):
    return redirect('job_matcher:index')
