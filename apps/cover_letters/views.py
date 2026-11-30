import io
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse, HttpResponse
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from apps.resumes.models import Resume
from apps.cover_letters.models import CoverLetter
from apps.ai_assistant.ai_service import call_ai_service
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable
from docx import Document

@login_required
def cover_letter_list_view(request):
    letters = CoverLetter.objects.filter(user=request.user).order_by('-updated_at')
    return render(request, 'cover_letters/list.html', {'letters': letters})

@login_required
def cover_letter_create_view(request):
    resumes = Resume.objects.filter(user=request.user, is_archived=False)

    if request.method == 'POST':
        resume_id = request.POST.get('resume_id')
        job_title = request.POST.get('job_title', '').strip() or 'Software Engineer'
        company_name = request.POST.get('company_name', '').strip() or 'Hiring Company'
        recipient_name = request.POST.get('recipient_name', '').strip() or 'Hiring Manager'
        tone = request.POST.get('tone', 'professional')
        job_desc = request.POST.get('job_description', '').strip()

        resume = Resume.objects.filter(id=resume_id, user=request.user).first() if resume_id else None

        # Call AI service
        prompt = (
            f"Write a persuasive, customized cover letter for candidate applying to {company_name} "
            f"for the role of {job_title}. Recipient: {recipient_name}. Tone: {tone}. "
            f"Job requirements: {job_desc[:300]}."
        )
        content = call_ai_service(request.user, prompt, feature_type='cover_letter')

        letter = CoverLetter.objects.create(
            user=request.user,
            resume=resume,
            title=f"Cover Letter - {company_name} ({job_title})",
            recipient_name=recipient_name,
            company_name=company_name,
            job_title=job_title,
            job_description=job_desc,
            tone=tone,
            content=content
        )

        messages.success(request, f"Cover letter for {company_name} generated successfully!")
        return redirect('cover_letters:edit', letter_id=letter.id)

    return render(request, 'cover_letters/create.html', {'resumes': resumes})

@login_required
def cover_letter_edit_view(request, letter_id):
    letter = get_object_or_404(CoverLetter, id=letter_id, user=request.user)

    if request.method == 'POST':
        letter.title = request.POST.get('title', letter.title).strip()
        letter.content = request.POST.get('content', letter.content).strip()
        letter.recipient_name = request.POST.get('recipient_name', letter.recipient_name).strip()
        letter.company_name = request.POST.get('company_name', letter.company_name).strip()
        letter.save()
        messages.success(request, "Cover letter saved successfully.")
        return redirect('cover_letters:edit', letter_id=letter.id)

    return render(request, 'cover_letters/edit.html', {'letter': letter})

@login_required
def export_pdf_view(request, letter_id):
    letter = get_object_or_404(CoverLetter, id=letter_id, user=request.user)
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=45, rightMargin=45, topMargin=45, bottomMargin=45)
    
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('Title', parent=styles['Normal'], fontSize=16, leading=20, fontName='Helvetica-Bold', textColor=colors.HexColor('#0F172A'))
    meta_style = ParagraphStyle('Meta', parent=styles['Normal'], fontSize=9, leading=14, fontName='Helvetica', textColor=colors.HexColor('#64748B'))
    body_style = ParagraphStyle('Body', parent=styles['Normal'], fontSize=10, leading=16, fontName='Helvetica', textColor=colors.HexColor('#1E293B'))

    story = [
        Paragraph(letter.title, title_style),
        Spacer(1, 4),
        Paragraph(f"To: {letter.recipient_name} | {letter.company_name}", meta_style),
        HRFlowable(width="100%", thickness=1, color=colors.HexColor('#4F46E5'), spaceBefore=8, spaceAfter=14),
    ]

    for para in letter.content.split('\n\n'):
        if para.strip():
            story.append(Paragraph(para.strip().replace('\n', '<br/>'), body_style))
            story.append(Spacer(1, 10))

    doc.build(story)
    buffer.seek(0)
    file_name = f"CoverLetter_{letter.company_name.replace(' ', '_')}.pdf"
    response = HttpResponse(buffer.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{file_name}"'
    return response

@login_required
def export_docx_view(request, letter_id):
    letter = get_object_or_404(CoverLetter, id=letter_id, user=request.user)
    doc = Document()
    doc.add_heading(letter.title, level=1)
    doc.add_paragraph(f"To: {letter.recipient_name} | {letter.company_name}")
    doc.add_paragraph("--------------------------------------------------")
    for para in letter.content.split('\n\n'):
        if para.strip():
            doc.add_paragraph(para.strip())

    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    file_name = f"CoverLetter_{letter.company_name.replace(' ', '_')}.docx"
    response = HttpResponse(buffer.getvalue(), content_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document')
    response['Content-Disposition'] = f'attachment; filename="{file_name}"'
    return response

@login_required
def generate_cover_letter_api(request):
    return JsonResponse({'status': 'success'})
