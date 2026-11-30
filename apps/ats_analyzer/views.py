from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from apps.resumes.models import Resume
from apps.ats_analyzer.models import ResumeAnalysis
from apps.ats_analyzer.ats_engine import run_ats_audit

@login_required
def ats_checker_view(request):
    user_resumes = Resume.objects.filter(user=request.user, is_archived=False)
    recent_analyses = ResumeAnalysis.objects.filter(user=request.user).order_by('-created_at')[:6]

    if request.method == 'POST':
        # File upload check
        if 'resume_file' in request.FILES:
            uploaded = request.FILES['resume_file']
            if uploaded.size > 10 * 1024 * 1024:
                messages.error(request, "File size exceeds 10MB limit.")
                return redirect('ats_analyzer:index')

            analysis = run_ats_audit(request.user, uploaded_file=uploaded)
            messages.success(request, f"ATS Analysis complete! Overall Score: {analysis.overall_ats_score}%")
            return redirect('ats_analyzer:results', analysis_id=analysis.id)

        # Existing resume check
        resume_id = request.POST.get('resume_id')
        if resume_id:
            resume = get_object_or_404(Resume, id=resume_id, user=request.user)
            analysis = run_ats_audit(request.user, resume=resume)
            messages.success(request, f"ATS Analysis for '{resume.title}' complete! Score: {analysis.overall_ats_score}%")
            return redirect('ats_analyzer:results', analysis_id=analysis.id)

    return render(request, 'ats/index.html', {
        'resumes': user_resumes,
        'recent_analyses': recent_analyses,
    })

@login_required
def analyze_resume_view(request, resume_id):
    resume = get_object_or_404(Resume, id=resume_id, user=request.user)
    analysis = run_ats_audit(request.user, resume=resume)
    messages.success(request, f"ATS Analysis for '{resume.title}' completed!")
    return redirect('ats_analyzer:results', analysis_id=analysis.id)

@login_required
def analysis_result_view(request, analysis_id):
    analysis = get_object_or_404(ResumeAnalysis, id=analysis_id, user=request.user)
    return render(request, 'ats/results.html', {
        'analysis': analysis,
    })

@login_required
def ats_upload_api(request):
    if request.method == 'POST' and 'resume_file' in request.FILES:
        uploaded = request.FILES['resume_file']
        analysis = run_ats_audit(request.user, uploaded_file=uploaded)
        return redirect('ats_analyzer:results', analysis_id=analysis.id)
    return redirect('ats_analyzer:index')
