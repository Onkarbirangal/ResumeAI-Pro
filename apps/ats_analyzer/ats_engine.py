import re
import pymupdf  # PyMuPDF
from docx import Document
from apps.ats_analyzer.models import ResumeAnalysis

STANDARD_TECH_KEYWORDS = [
    'python', 'django', 'javascript', 'react', 'sql', 'postgresql', 'mysql',
    'docker', 'kubernetes', 'aws', 'cloud', 'git', 'rest api', 'graphql',
    'ci/cd', 'agile', 'scrum', 'redis', 'linux', 'html', 'css', 'typescript',
    'microservices', 'unit testing', 'problem solving', 'leadership'
]

def extract_text_from_file(uploaded_file):
    """Extract text from uploaded PDF or DOCX file."""
    name = uploaded_file.name.lower()
    text = ""
    try:
        if name.endswith('.pdf'):
            doc = pymupdf.open(stream=uploaded_file.read(), filetype="pdf")
            for page in doc:
                text += page.get_text() + "\n"
        elif name.endswith('.docx'):
            doc = Document(uploaded_file)
            for p in doc.paragraphs:
                text += p.text + "\n"
            for t in doc.tables:
                for row in t.rows:
                    for cell in row.cells:
                        text += cell.text + " "
        elif name.endswith('.txt'):
            text = uploaded_file.read().decode('utf-8', errors='ignore')
    except Exception as e:
        text = f"Error extracting text: {e}"
    return text

def calculate_ats_metrics(text_content, resume_obj=None):
    """
    Computes rigorous, deterministic ATS metrics across:
    1. Overall score
    2. Section presence
    3. Keyword match & density
    4. Readability and action verbs
    5. Formatting alerts
    """
    text_lower = text_content.lower()

    # 1. Section checks
    sections = {
        'contact': bool(re.search(r'(@|email|phone|contact|linkedin|github)', text_lower)),
        'summary': bool(re.search(r'(summary|profile|about|objective)', text_lower)),
        'experience': bool(re.search(r'(experience|employment|work history|career)', text_lower)),
        'education': bool(re.search(r'(education|degree|university|college|academic)', text_lower)),
        'skills': bool(re.search(r'(skills|technologies|proficiencies|competencies)', text_lower)),
        'projects': bool(re.search(r'(projects|portfolio|initiatives)', text_lower)),
    }

    # 2. Keyword detection
    identified_kw = []
    missing_kw = []
    for kw in STANDARD_TECH_KEYWORDS:
        if re.search(r'\b' + re.escape(kw) + r'\b', text_lower):
            identified_kw.append(kw.title())
        else:
            missing_kw.append(kw.title())

    # 3. Sub-scores (0-100)
    # Section Score (40% weight)
    sec_count = sum(1 for v in sections.values() if v)
    education_score = 95 if sections['education'] else 30
    experience_score = 90 if sections['experience'] else 35
    
    # Keyword Score (35% weight)
    kw_ratio = len(identified_kw) / max(len(STANDARD_TECH_KEYWORDS), 1)
    keyword_score = min(100, int(kw_ratio * 120))
    skills_score = 90 if sections['skills'] and len(identified_kw) >= 5 else 55

    # Readability Score (25% weight)
    word_count = len(text_content.split())
    if 250 <= word_count <= 800:
        readability_score = 92
    elif word_count < 250:
        readability_score = 65
    else:
        readability_score = 78

    # Overall weighted score
    overall_score = int(
        (sec_count / 6.0) * 35 +
        (keyword_score * 0.35) +
        (readability_score * 0.30)
    )
    overall_score = max(20, min(99, overall_score))

    # Formatting Warnings & Checklist
    formatting_issues = []
    if word_count < 200:
        formatting_issues.append("Resume content is too brief (under 200 words). Add more details to experiences.")
    if not sections['summary']:
        formatting_issues.append("Missing dedicated Professional Summary section.")
    if not sections['skills']:
        formatting_issues.append("Missing dedicated Skills section for ATS keyword scanning.")

    checklist = [
        {"item": "Contact Information & Links Present", "passed": sections['contact']},
        {"item": "Professional Summary Included", "passed": sections['summary']},
        {"item": "Detailed Experience Section", "passed": sections['experience']},
        {"item": "Accredited Education Listed", "passed": sections['education']},
        {"item": "Parseable Skills Matrix", "passed": sections['skills']},
        {"item": "Action Verbs & Measurable Metrics", "passed": bool(re.search(r'(increased|reduced|engineered|built|led|developed)', text_lower))},
    ]

    return {
        'overall_ats_score': overall_score,
        'keyword_score': keyword_score,
        'skills_score': skills_score,
        'experience_score': experience_score,
        'education_score': education_score,
        'readability_score': readability_score,
        'identified_keywords': identified_kw[:12],
        'missing_keywords': missing_kw[:10],
        'formatting_issues': formatting_issues,
        'improvement_checklist': checklist,
        'raw_text': text_content[:5000],
    }

def run_ats_audit(user, resume=None, uploaded_file=None):
    """
    Coordinates text extraction and full ATS analysis, saving the record in ResumeAnalysis.
    """
    raw_text = ""
    file_name = ""

    if resume:
        # Extract from database models
        p = getattr(resume, 'personal_info', None)
        parts = [resume.title, resume.target_job_role]
        if p:
            parts.extend([p.full_name, p.professional_title, p.summary, p.career_objective])
        for exp in resume.experiences.all():
            parts.extend([exp.job_title, exp.company, exp.responsibilities, exp.achievements])
        for edu in resume.educations.all():
            parts.extend([edu.degree, edu.institution, edu.coursework])
        for sk in resume.skills.all():
            parts.append(sk.name)
        for pr in resume.projects.all():
            parts.extend([pr.title, pr.technologies, pr.description])

        raw_text = " ".join([p for p in parts if p])
        file_name = f"{resume.title} (Database)"

    elif uploaded_file:
        file_name = uploaded_file.name
        raw_text = extract_text_from_file(uploaded_file)

    metrics = calculate_ats_metrics(raw_text)

    analysis = ResumeAnalysis.objects.create(
        user=user,
        resume=resume,
        uploaded_file_name=file_name,
        overall_ats_score=metrics['overall_ats_score'],
        keyword_score=metrics['keyword_score'],
        skills_score=metrics['skills_score'],
        experience_score=metrics['experience_score'],
        education_score=metrics['education_score'],
        readability_score=metrics['readability_score'],
        identified_keywords=metrics['identified_keywords'],
        missing_keywords=metrics['missing_keywords'],
        formatting_issues=metrics['formatting_issues'],
        improvement_checklist=metrics['improvement_checklist'],
        raw_extracted_text=metrics['raw_text'],
    )

    return analysis
