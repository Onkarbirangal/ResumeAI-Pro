import io
import os
import subprocess
import tempfile
import logging
from xml.sax.saxutils import escape
from django.conf import settings
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import inch, cm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable, KeepTogether, Image
)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT

from apps.templates_manager.renderer import get_resume_render_context, render_resume_html

logger = logging.getLogger(__name__)

# Register system TrueType fonts for fallback ReportLab generation
_FONTS_REGISTERED = False

def _register_system_fonts():
    global _FONTS_REGISTERED
    if _FONTS_REGISTERED:
        return
    win_fonts = 'C:/Windows/Fonts/'
    try:
        if os.path.exists(win_fonts + 'georgia.ttf'):
            pdfmetrics.registerFont(TTFont('Georgia', win_fonts + 'georgia.ttf'))
            if os.path.exists(win_fonts + 'georgiab.ttf'):
                pdfmetrics.registerFont(TTFont('Georgia-Bold', win_fonts + 'georgiab.ttf'))
            if os.path.exists(win_fonts + 'georgiai.ttf'):
                pdfmetrics.registerFont(TTFont('Georgia-Italic', win_fonts + 'georgiai.ttf'))
        if os.path.exists(win_fonts + 'arial.ttf'):
            pdfmetrics.registerFont(TTFont('Arial', win_fonts + 'arial.ttf'))
            if os.path.exists(win_fonts + 'arialbd.ttf'):
                pdfmetrics.registerFont(TTFont('Arial-Bold', win_fonts + 'arialbd.ttf'))
            if os.path.exists(win_fonts + 'ariali.ttf'):
                pdfmetrics.registerFont(TTFont('Arial-Italic', win_fonts + 'ariali.ttf'))
        if os.path.exists(win_fonts + 'times.ttf'):
            pdfmetrics.registerFont(TTFont('TimesNewRoman', win_fonts + 'times.ttf'))
            if os.path.exists(win_fonts + 'timesbd.ttf'):
                pdfmetrics.registerFont(TTFont('TimesNewRoman-Bold', win_fonts + 'timesbd.ttf'))
        if os.path.exists(win_fonts + 'calibri.ttf'):
            pdfmetrics.registerFont(TTFont('Calibri', win_fonts + 'calibri.ttf'))
            if os.path.exists(win_fonts + 'calibrib.ttf'):
                pdfmetrics.registerFont(TTFont('Calibri-Bold', win_fonts + 'calibrib.ttf'))
    except Exception:
        pass
    _FONTS_REGISTERED = True


def _esc(val):
    """Safely XML-escape dynamic user strings for ReportLab Paragraph markup."""
    return escape(str(val or ''))


def hex_to_reportlab_color(hex_str, default=colors.HexColor('#4F46E5')):
    try:
        if hex_str and hex_str.startswith('#'):
            return colors.HexColor(hex_str)
    except Exception:
        pass
    return default


def hex_to_rgb(hex_str):
    try:
        hex_str = hex_str.lstrip('#')
        return tuple(int(hex_str[i:i+2], 16) for i in (0, 2, 4))
    except Exception:
        return (79, 70, 229)


def resolve_pdf_font_family(font_family_str):
    _register_system_fonts()
    registered = pdfmetrics.getRegisteredFontNames()
    lower_str = (font_family_str or '').lower()

    if 'georgia' in lower_str and 'Georgia' in registered:
        bold = 'Georgia-Bold' if 'Georgia-Bold' in registered else 'Georgia'
        italic = 'Georgia-Italic' if 'Georgia-Italic' in registered else 'Georgia'
        return 'Georgia', bold, italic
    elif 'arial' in lower_str and 'Arial' in registered:
        bold = 'Arial-Bold' if 'Arial-Bold' in registered else 'Arial'
        italic = 'Arial-Italic' if 'Arial-Italic' in registered else 'Arial'
        return 'Arial', bold, italic
    elif 'calibri' in lower_str and 'Calibri' in registered:
        bold = 'Calibri-Bold' if 'Calibri-Bold' in registered else 'Calibri'
        return 'Calibri', bold, 'Calibri'
    elif 'times' in lower_str and 'TimesNewRoman' in registered:
        bold = 'TimesNewRoman-Bold' if 'TimesNewRoman-Bold' in registered else 'TimesNewRoman'
        return 'TimesNewRoman', bold, 'TimesNewRoman'
    elif 'serif' in lower_str:
        if 'Georgia' in registered:
            return 'Georgia', 'Georgia-Bold', 'Georgia-Italic'
        return 'Times-Roman', 'Times-Bold', 'Times-Italic'
    elif 'times' in lower_str:
        return 'Times-Roman', 'Times-Bold', 'Times-Italic'
    elif 'mono' in lower_str or 'courier' in lower_str:
        return 'Courier', 'Courier-Bold', 'Courier-Oblique'
    else:
        return 'Helvetica', 'Helvetica-Bold', 'Helvetica-Oblique'


def build_full_resume_print_html(resume):
    """
    Builds the complete standalone A4 print HTML document embedding:
    - Exactly the same HTML rendered in Live A4 Preview (template_render.html)
    - Full CSS styling rules from static/css/templates.css (all 60 template designs)
    - Exact A4 page dimensions, margins, font rules, and print color preservation.
    """
    inner_html = render_resume_html(resume)

    # Read templates.css
    css_path = os.path.join(settings.BASE_DIR, 'static', 'css', 'templates.css')
    css_content = ''
    if os.path.exists(css_path):
        with open(css_path, 'r', encoding='utf-8') as f:
            css_content = f.read()

    # Pre-render complete document
    head_part = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<style>
@page {
    size: A4 portrait;
    margin: 0;
}
*, *::before, *::after {
    box-sizing: border-box;
}
html, body {
    margin: 0;
    padding: 0;
    background: #ffffff;
    -webkit-print-color-adjust: exact !important;
    print-color-adjust: exact !important;
}
.resume-paper {
    width: 210mm;
    min-height: 297mm;
    margin: 0 auto;
    background: #ffffff;
}
"""

    return head_part + css_content + "\n</style>\n</head>\n<body>\n" + inner_html + "\n</body>\n</html>"


def generate_chrome_pdf_resume(resume):
    """
    Generates a 100% pixel-perfect A4 PDF directly from the Live Preview HTML
    using headless Chrome print-to-pdf. Guarantees 1:1 visual parity across all 60 templates.
    """
    chrome_path = r'C:\Program Files\Google\Chrome\Application\chrome.exe'
    if not os.path.exists(chrome_path):
        return None

    full_html = build_full_resume_print_html(resume)

    html_file = None
    pdf_file = None
    user_data = None

    try:
        with tempfile.NamedTemporaryFile('w', suffix='.html', delete=False, encoding='utf-8') as f:
            f.write(full_html)
            html_file = f.name

        pdf_file = html_file.replace('.html', '.pdf')
        user_data = tempfile.mkdtemp()

        cmd = [
            chrome_path,
            '--headless=new',
            '--disable-gpu',
            '--no-sandbox',
            '--user-data-dir=' + user_data,
            '--no-pdf-header-footer',
            '--print-to-pdf=' + pdf_file,
            html_file
        ]

        res = subprocess.run(cmd, capture_output=True, timeout=20)
        if res.returncode == 0 and os.path.exists(pdf_file) and os.path.getsize(pdf_file) > 1000:
            with open(pdf_file, 'rb') as pf:
                pdf_bytes = pf.read()
            buffer = io.BytesIO(pdf_bytes)
            buffer.seek(0)
            return buffer
        else:
            logger.warning(f"Chrome PDF exit code {res.returncode}, stderr: {res.stderr}")
    except Exception as e:
        logger.warning(f"Chrome PDF generation encountered error: {e}")
    finally:
        if html_file and os.path.exists(html_file):
            try: os.remove(html_file)
            except Exception: pass
        if pdf_file and os.path.exists(pdf_file):
            try: os.remove(pdf_file)
            except Exception: pass

    return None


def generate_reportlab_pdf_resume(resume):
    """
    Faithful ReportLab PDF generator used as robust fallback.
    Uses get_resume_render_context(resume) as single source of truth.
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=36,
        rightMargin=36,
        topMargin=36,
        bottomMargin=36
    )

    ctx = get_resume_render_context(resume)
    tpl_code = ctx['tpl_code']
    layout_type = ctx['layout_type']
    primary_hex = ctx['primary_color']
    accent_hex = ctx['accent_color']
    font_family_str = ctx['font_family']
    p_info = ctx['p_info']

    primary_color = hex_to_reportlab_color(primary_hex)
    accent_color = hex_to_reportlab_color(accent_hex, default=colors.HexColor('#7C3AED'))
    text_dark = colors.HexColor('#0F172A')
    text_muted = colors.HexColor('#64748B')
    border_color = colors.HexColor('#CBD5E1')

    reg_font, bold_font, italic_font = resolve_pdf_font_family(font_family_str)

    is_classic_serif = ('classic' in tpl_code or 'serif' in font_family_str.lower() or ctx['font_category'] == 'serif')
    is_modern_banner = (layout_type == 'modern_header' or 'banner' in tpl_code)
    is_executive = (layout_type == 'executive_split' or 'executive' in tpl_code)
    is_minimal = (layout_type == 'minimal_clean' or 'minimal' in tpl_code)

    styles = getSampleStyleSheet()

    header_alignment = 1 if (is_classic_serif or is_modern_banner) else 0
    name_size = 22 if is_executive else (21 if is_classic_serif else 20)
    name_leading = name_size + 4

    style_name = ParagraphStyle(
        'ResumeName',
        parent=styles['Normal'],
        fontName=bold_font,
        fontSize=name_size,
        leading=name_leading,
        textColor=colors.HexColor('#FFFFFF') if is_modern_banner else text_dark,
        alignment=header_alignment,
        spaceAfter=2
    )

    style_title = ParagraphStyle(
        'ResumeTitle',
        parent=styles['Normal'],
        fontName=bold_font,
        fontSize=11 if is_classic_serif else 10.5,
        leading=15,
        textColor=colors.HexColor('#E0E7FF') if is_modern_banner else (text_dark if is_classic_serif else primary_color),
        alignment=header_alignment,
        spaceAfter=3
    )

    style_contact = ParagraphStyle(
        'ResumeContact',
        parent=styles['Normal'],
        fontName=reg_font,
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor('#CBD5E1') if is_modern_banner else text_muted,
        alignment=header_alignment,
        spaceAfter=6
    )

    style_sec_heading = ParagraphStyle(
        'ResumeSecHeading',
        parent=styles['Normal'],
        fontName=bold_font,
        fontSize=11 if is_classic_serif else 10.5,
        leading=14.5,
        textColor=text_dark if is_classic_serif else primary_color,
        textTransform='uppercase',
        spaceBefore=9,
        spaceAfter=3,
        alignment=header_alignment if is_classic_serif else 0
    )

    style_body = ParagraphStyle(
        'ResumeBody',
        parent=styles['Normal'],
        fontName=reg_font,
        fontSize=9 if is_classic_serif else 8.5,
        leading=13 if is_classic_serif else 12.5,
        textColor=text_dark,
        spaceAfter=3
    )

    style_item_title = ParagraphStyle(
        'ResumeItemTitle',
        parent=styles['Normal'],
        fontName=bold_font,
        fontSize=9.5 if is_classic_serif else 9,
        leading=13,
        textColor=text_dark
    )

    style_item_sub = ParagraphStyle(
        'ResumeItemSub',
        parent=styles['Normal'],
        fontName=italic_font if is_classic_serif else reg_font,
        fontSize=8.5 if is_classic_serif else 8,
        leading=12,
        textColor=text_muted
    )

    name = _esc(p_info.full_name if p_info and p_info.full_name else resume.title)
    prof_title = _esc(p_info.professional_title if p_info and p_info.professional_title else resume.target_job_role)

    contact_parts = []
    if p_info:
        if p_info.email: contact_parts.append(_esc(p_info.email))
        if p_info.phone: contact_parts.append(_esc(p_info.phone))
        if p_info.location: contact_parts.append(_esc(p_info.location))
        if p_info.linkedin_url: contact_parts.append("LinkedIn")
        if p_info.github_url: contact_parts.append("GitHub")
        if p_info.portfolio_url: contact_parts.append("Portfolio")
    contact_line = "  •  ".join(contact_parts)

    def section_divider():
        th = 0.5 if is_minimal else 1.0
        c = border_color if is_classic_serif else primary_color
        return HRFlowable(width="100%", thickness=th, color=c, spaceBefore=1, spaceAfter=4)

    def build_summary_flowables():
        fl = []
        if p_info and (p_info.summary or p_info.career_objective):
            summary_text = _esc(p_info.summary or p_info.career_objective).replace('\n', '<br/>')
            fl.append(Paragraph("Professional Summary", style_sec_heading))
            fl.append(section_divider())
            fl.append(Paragraph(summary_text, style_body))
            fl.append(Spacer(1, 3))
        return fl

    def build_experience_flowables():
        fl = []
        experiences = ctx['experiences']
        if experiences.exists():
            fl.append(Paragraph("Professional Experience", style_sec_heading))
            fl.append(section_divider())
            for exp in experiences:
                header_text = f"<b>{_esc(exp.job_title)}</b> — {_esc(exp.company)}"
                date_text = f"{_esc(exp.start_date)} – {_esc(exp.end_date or 'Present')}"
                tbl = Table([[Paragraph(header_text, style_item_title), Paragraph(date_text, style_item_sub)]], colWidths=['72%', '28%'])
                tbl.setStyle(TableStyle([
                    ('VALIGN', (0,0), (-1,-1), 'TOP'),
                    ('ALIGN', (1,0), (1,0), 'RIGHT'),
                    ('BOTTOMPADDING', (0,0), (-1,-1), 1),
                    ('TOPPADDING', (0,0), (-1,-1), 0),
                    ('LEFTPADDING', (0,0), (-1,-1), 0),
                    ('RIGHTPADDING', (0,0), (-1,-1), 0),
                ]))
                fl.append(tbl)
                if exp.location:
                    fl.append(Paragraph(_esc(exp.location), style_item_sub))
                if exp.responsibilities:
                    for line in exp.responsibilities.split('\n'):
                        line = line.strip()
                        if line:
                            bullet = f"• {_esc(line.lstrip('•- '))}"
                            fl.append(Paragraph(bullet, style_body))
                fl.append(Spacer(1, 3))
        return fl

    def build_internship_flowables():
        fl = []
        internships = ctx['internships']
        if internships.exists():
            fl.append(Paragraph("Internships", style_sec_heading))
            fl.append(section_divider())
            for intern in internships:
                header_text = f"<b>{_esc(intern.job_title)}</b> — {_esc(intern.organization)}"
                date_text = f"{_esc(intern.start_date)} – {_esc(intern.end_date or 'Present')}"
                tbl = Table([[Paragraph(header_text, style_item_title), Paragraph(date_text, style_item_sub)]], colWidths=['72%', '28%'])
                tbl.setStyle(TableStyle([
                    ('VALIGN', (0,0), (-1,-1), 'TOP'),
                    ('ALIGN', (1,0), (1,0), 'RIGHT'),
                    ('BOTTOMPADDING', (0,0), (-1,-1), 1),
                    ('TOPPADDING', (0,0), (-1,-1), 0),
                    ('LEFTPADDING', (0,0), (-1,-1), 0),
                    ('RIGHTPADDING', (0,0), (-1,-1), 0),
                ]))
                fl.append(tbl)
                if intern.location:
                    fl.append(Paragraph(_esc(intern.location), style_item_sub))
                if intern.description:
                    fl.append(Paragraph(_esc(intern.description).replace('\n', '<br/>'), style_body))
                fl.append(Spacer(1, 3))
        return fl

    def build_projects_flowables():
        fl = []
        projects = ctx['projects']
        if projects.exists():
            fl.append(Paragraph("Key Projects", style_sec_heading))
            fl.append(section_divider())
            for proj in projects:
                title_text = f"<b>{_esc(proj.title)}</b>"
                if proj.technologies:
                    title_text += f" <font color='#64748B'>({_esc(proj.technologies)})</font>"
                fl.append(Paragraph(title_text, style_item_title))
                if proj.description:
                    fl.append(Paragraph(_esc(proj.description).replace('\n', '<br/>'), style_body))
                fl.append(Spacer(1, 3))
        return fl

    def build_education_flowables():
        fl = []
        educations = ctx['educations']
        if educations.exists():
            fl.append(Paragraph("Education", style_sec_heading))
            fl.append(section_divider())
            for edu in educations:
                edu_title = f"<b>{_esc(edu.degree)}</b> — {_esc(edu.institution)}"
                date_text = f"{_esc(edu.start_date)} – {_esc(edu.end_date or 'Present')}"
                tbl = Table([[Paragraph(edu_title, style_item_title), Paragraph(date_text, style_item_sub)]], colWidths=['72%', '28%'])
                tbl.setStyle(TableStyle([
                    ('VALIGN', (0,0), (-1,-1), 'TOP'),
                    ('ALIGN', (1,0), (1,0), 'RIGHT'),
                    ('BOTTOMPADDING', (0,0), (-1,-1), 1),
                    ('TOPPADDING', (0,0), (-1,-1), 0),
                    ('LEFTPADDING', (0,0), (-1,-1), 0),
                    ('RIGHTPADDING', (0,0), (-1,-1), 0),
                ]))
                fl.append(tbl)
                if edu.cgpa_or_percentage or edu.specialization:
                    sub_parts = [p for p in [_esc(edu.specialization), f"Score: {_esc(edu.cgpa_or_percentage)}" if edu.cgpa_or_percentage else ""] if p]
                    if sub_parts:
                        fl.append(Paragraph("  •  ".join(sub_parts), style_item_sub))
                fl.append(Spacer(1, 3))
        return fl

    def build_skills_flowables():
        fl = []
        skills = ctx['skills']
        if skills.exists():
            fl.append(Paragraph("Skills & Competencies", style_sec_heading))
            fl.append(section_divider())
            skill_names = [_esc(s.name) for s in skills]
            fl.append(Paragraph("  •  ".join(skill_names), style_body))
            fl.append(Spacer(1, 3))
        return fl

    def build_certifications_flowables():
        fl = []
        certifications = ctx['certifications']
        if certifications.exists():
            fl.append(Paragraph("Certifications & Credentials", style_sec_heading))
            fl.append(section_divider())
            for cert in certifications:
                cert_text = f"• <b>{_esc(cert.name)}</b>"
                if cert.issuing_organization:
                    cert_text += f" — {_esc(cert.issuing_organization)}"
                if cert.issue_date:
                    cert_text += f" ({_esc(cert.issue_date)})"
                fl.append(Paragraph(cert_text, style_body))
            fl.append(Spacer(1, 3))
        return fl

    def build_achievements_flowables():
        fl = []
        achievements = ctx['achievements']
        if achievements.exists():
            fl.append(Paragraph("Honors & Achievements", style_sec_heading))
            fl.append(section_divider())
            for ach in achievements:
                ach_text = f"• <b>{_esc(ach.title)}</b>"
                if ach.issuer:
                    ach_text += f" — {_esc(ach.issuer)}"
                if ach.date:
                    ach_text += f" ({_esc(ach.date)})"
                if ach.description:
                    ach_text += f": {_esc(ach.description)}"
                fl.append(Paragraph(ach_text, style_body))
            fl.append(Spacer(1, 3))
        return fl

    def build_languages_flowables():
        fl = []
        languages = ctx['languages']
        if languages.exists():
            fl.append(Paragraph("Languages", style_sec_heading))
            fl.append(section_divider())
            lang_line = "  •  ".join([f"{_esc(l.name)} ({_esc(l.get_proficiency_display())})" for l in languages])
            fl.append(Paragraph(lang_line, style_body))
            fl.append(Spacer(1, 3))
        return fl

    def build_additional_flowables():
        fl = []
        additional_sections = ctx['additional_sections']
        if additional_sections.exists():
            for sec in additional_sections:
                fl.append(Paragraph(_esc(sec.section_title), style_sec_heading))
                fl.append(section_divider())
                if sec.content:
                    fl.append(Paragraph(_esc(sec.content).replace('\n', '<br/>'), style_body))
                fl.append(Spacer(1, 3))
        return fl

    story = []

    photo_element = None
    if resume.show_profile_photo and p_info and p_info.profile_image:
        try:
            if hasattr(p_info.profile_image, 'path') and os.path.exists(p_info.profile_image.path):
                photo_element = Image(p_info.profile_image.path, width=54, height=54)
        except Exception:
            photo_element = None

    if is_modern_banner:
        header_cells = [
            [Paragraph(name, style_name)],
            [Paragraph(prof_title, style_title)] if prof_title else [Spacer(1, 0)],
            [Paragraph(contact_line, style_contact)] if contact_line else [Spacer(1, 0)]
        ]
        header_table = Table(header_cells, colWidths=['100%'])
        header_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), primary_color),
            ('TOPPADDING', (0,0), (-1,-1), 14),
            ('BOTTOMPADDING', (0,0), (-1,-1), 14),
            ('LEFTPADDING', (0,0), (-1,-1), 18),
            ('RIGHTPADDING', (0,0), (-1,-1), 18),
            ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ]))
        story.append(header_table)
        story.append(Spacer(1, 10))
    elif is_classic_serif:
        story.append(Paragraph(name, style_name))
        if prof_title:
            story.append(Paragraph(prof_title, style_title))
        if contact_line:
            story.append(Paragraph(contact_line, style_contact))
        story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#374151'), spaceBefore=2, spaceAfter=8))
    else:
        if photo_element:
            header_data = [
                [photo_element, [Paragraph(name, style_name), Paragraph(prof_title, style_title), Paragraph(contact_line, style_contact)]]
            ]
            head_tbl = Table(header_data, colWidths=['15%', '85%'])
            head_tbl.setStyle(TableStyle([
                ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
                ('LEFTPADDING', (0,0), (-1,-1), 0),
                ('RIGHTPADDING', (0,0), (-1,-1), 0),
                ('TOPPADDING', (0,0), (-1,-1), 0),
                ('BOTTOMPADDING', (0,0), (-1,-1), 0),
            ]))
            story.append(head_tbl)
        else:
            story.append(Paragraph(name, style_name))
            if prof_title:
                story.append(Paragraph(prof_title, style_title))
            if contact_line:
                story.append(Paragraph(contact_line, style_contact))

        story.append(Spacer(1, 3))
        story.append(HRFlowable(width="100%", thickness=1.5, color=primary_color, spaceBefore=4, spaceAfter=8))

    story.extend(build_summary_flowables())
    story.extend(build_experience_flowables())
    story.extend(build_internship_flowables())
    story.extend(build_projects_flowables())
    story.extend(build_education_flowables())
    story.extend(build_skills_flowables())
    story.extend(build_certifications_flowables())
    story.extend(build_achievements_flowables())
    story.extend(build_languages_flowables())
    story.extend(build_additional_flowables())

    doc.build(story)
    buffer.seek(0)
    return buffer


def generate_pdf_resume(resume):
    """
    Primary Unified PDF Generator:
    1. First attempts pixel-perfect HTML-to-PDF generation via headless Chrome
       using the EXACT SAME HTML & CSS as Live A4 Preview.
    2. Gracefully falls back to faithful ReportLab generator if Chrome is unavailable.
    """
    pdf_buffer = generate_chrome_pdf_resume(resume)
    if pdf_buffer:
        return pdf_buffer
    return generate_reportlab_pdf_resume(resume)


def generate_docx_resume(resume):
    doc = Document()

    for section in doc.sections:
        section.top_margin = Inches(0.5)
        section.bottom_margin = Inches(0.5)
        section.left_margin = Inches(0.5)
        section.right_margin = Inches(0.5)

    ctx = get_resume_render_context(resume)
    primary_rgb = hex_to_rgb(ctx['primary_color'])

    p_info = ctx['p_info']
    name = (p_info.full_name if p_info and p_info.full_name else resume.title)
    prof_title = (p_info.professional_title if p_info and p_info.professional_title else resume.target_job_role)

    p_name = doc.add_paragraph()
    p_name.paragraph_format.space_after = Pt(2)
    r_name = p_name.add_run(name)
    r_name.bold = True
    r_name.font.size = Pt(20)
    r_name.font.name = 'Georgia' if ctx['font_category'] == 'serif' else 'Arial'

    if prof_title:
        p_title = doc.add_paragraph()
        p_title.paragraph_format.space_after = Pt(4)
        r_title = p_title.add_run(prof_title)
        r_title.bold = True
        r_title.font.size = Pt(11)
        r_title.font.color.rgb = RGBColor(*primary_rgb)

    contact_parts = []
    if p_info:
        if p_info.email: contact_parts.append(p_info.email)
        if p_info.phone: contact_parts.append(p_info.phone)
        if p_info.location: contact_parts.append(p_info.location)
        if p_info.linkedin_url: contact_parts.append(p_info.linkedin_url)
        if p_info.github_url: contact_parts.append(p_info.github_url)
        if p_info.portfolio_url: contact_parts.append(p_info.portfolio_url)

    if contact_parts:
        p_contact = doc.add_paragraph()
        p_contact.paragraph_format.space_after = Pt(10)
        r_contact = p_contact.add_run("  |  ".join(contact_parts))
        r_contact.font.size = Pt(8.5)
        r_contact.font.color.rgb = RGBColor(100, 116, 139)

    def add_section_header(header_label):
        p_head = doc.add_paragraph()
        p_head.paragraph_format.space_before = Pt(8)
        p_head.paragraph_format.space_after = Pt(2)
        r_head = p_head.add_run(header_label.upper())
        r_head.bold = True
        r_head.font.size = Pt(10.5)
        r_head.font.color.rgb = RGBColor(*primary_rgb)

    if p_info and (p_info.summary or p_info.career_objective):
        add_section_header("Professional Summary")
        p_sum = doc.add_paragraph()
        p_sum.paragraph_format.space_after = Pt(6)
        r_sum = p_sum.add_run(p_info.summary or p_info.career_objective)
        r_sum.font.size = Pt(9)

    skills = ctx['skills']
    if skills.exists():
        add_section_header("Skills & Competencies")
        p_sk = doc.add_paragraph()
        p_sk.paragraph_format.space_after = Pt(6)
        r_sk = p_sk.add_run("  •  ".join([s.name for s in skills]))
        r_sk.font.size = Pt(9)

    experiences = ctx['experiences']
    if experiences.exists():
        add_section_header("Work Experience")
        for exp in experiences:
            p_exp = doc.add_paragraph()
            p_exp.paragraph_format.space_after = Pt(1)
            r_role = p_exp.add_run(exp.job_title)
            r_role.bold = True
            r_role.font.size = Pt(9.5)
            r_comp = p_exp.add_run(f" — {exp.company}")
            r_comp.font.size = Pt(9.5)
            r_date = p_exp.add_run(f"  ({exp.start_date} – {exp.end_date or 'Present'})")
            r_date.font.size = Pt(8.5)
            r_date.font.color.rgb = RGBColor(100, 116, 139)

            if exp.responsibilities:
                for line in exp.responsibilities.split('\n'):
                    line = line.strip()
                    if line:
                        p_b = doc.add_paragraph(style='List Bullet')
                        p_b.paragraph_format.space_after = Pt(1)
                        r_b = p_b.add_run(line.lstrip('•- '))
                        r_b.font.size = Pt(8.5)

    internships = ctx['internships']
    if internships.exists():
        add_section_header("Internships")
        for intern in internships:
            p_in = doc.add_paragraph()
            p_in.paragraph_format.space_after = Pt(1)
            r_role = p_in.add_run(intern.job_title)
            r_role.bold = True
            r_role.font.size = Pt(9.5)
            r_org = p_in.add_run(f" — {intern.organization}")
            r_org.font.size = Pt(9.5)
            r_date = p_in.add_run(f"  ({intern.start_date} – {intern.end_date or 'Present'})")
            r_date.font.size = Pt(8.5)
            r_date.font.color.rgb = RGBColor(100, 116, 139)

            if intern.description:
                for line in intern.description.split('\n'):
                    line = line.strip()
                    if line:
                        p_b = doc.add_paragraph(style='List Bullet')
                        p_b.paragraph_format.space_after = Pt(1)
                        r_b = p_b.add_run(line.lstrip('•- '))
                        r_b.font.size = Pt(8.5)

    projects = ctx['projects']
    if projects.exists():
        add_section_header("Key Projects")
        for proj in projects:
            p_pr = doc.add_paragraph()
            p_pr.paragraph_format.space_after = Pt(1)
            r_t = p_pr.add_run(proj.title)
            r_t.bold = True
            r_t.font.size = Pt(9.5)
            if proj.technologies:
                r_tech = p_pr.add_run(f" ({proj.technologies})")
                r_tech.font.size = Pt(8.5)
                r_tech.font.color.rgb = RGBColor(100, 116, 139)

            if proj.description:
                p_desc = doc.add_paragraph()
                p_desc.paragraph_format.space_after = Pt(3)
                r_d = p_desc.add_run(proj.description)
                r_d.font.size = Pt(8.5)

    educations = ctx['educations']
    if educations.exists():
        add_section_header("Education")
        for edu in educations:
            p_edu = doc.add_paragraph()
            p_edu.paragraph_format.space_after = Pt(1)
            r_deg = p_edu.add_run(edu.degree)
            r_deg.bold = True
            r_deg.font.size = Pt(9.5)
            r_inst = p_edu.add_run(f" — {edu.institution}")
            r_inst.font.size = Pt(9.5)
            r_edate = p_edu.add_run(f"  ({edu.start_date} – {edu.end_date or 'Present'})")
            r_edate.font.size = Pt(8.5)
            r_edate.font.color.rgb = RGBColor(100, 116, 139)

    certifications = ctx['certifications']
    if certifications.exists():
        add_section_header("Certifications")
        for cert in certifications:
            p_cert = doc.add_paragraph(style='List Bullet')
            p_cert.paragraph_format.space_after = Pt(1)
            r_cname = p_cert.add_run(cert.name)
            r_cname.bold = True
            r_cname.font.size = Pt(8.5)
            if cert.issuing_organization:
                r_corg = p_cert.add_run(f" — {cert.issuing_organization}")
                r_corg.font.size = Pt(8.5)
            if cert.issue_date:
                r_cdate = p_cert.add_run(f" ({cert.issue_date})")
                r_cdate.font.size = Pt(8.5)
                r_cdate.font.color.rgb = RGBColor(100, 116, 139)

    achievements = ctx['achievements']
    if achievements.exists():
        add_section_header("Honors & Achievements")
        for ach in achievements:
            p_ach = doc.add_paragraph(style='List Bullet')
            p_ach.paragraph_format.space_after = Pt(1)
            r_aname = p_ach.add_run(ach.title)
            r_aname.bold = True
            r_aname.font.size = Pt(8.5)
            if ach.issuer:
                r_ais = p_ach.add_run(f" — {ach.issuer}")
                r_ais.font.size = Pt(8.5)
            if ach.description:
                r_adesc = p_ach.add_run(f": {ach.description}")
                r_adesc.font.size = Pt(8.5)

    languages = ctx['languages']
    if languages.exists():
        add_section_header("Languages")
        p_lang = doc.add_paragraph()
        p_lang.paragraph_format.space_after = Pt(4)
        r_l = p_lang.add_run("  •  ".join([f"{l.name} ({l.get_proficiency_display()})" for l in languages]))
        r_l.font.size = Pt(8.5)

    additional_sections = ctx['additional_sections']
    if additional_sections.exists():
        for sec in additional_sections:
            add_section_header(sec.section_title)
            p_add = doc.add_paragraph()
            p_add.paragraph_format.space_after = Pt(4)
            r_add = p_add.add_run(sec.content)
            r_add.font.size = Pt(8.5)

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf
