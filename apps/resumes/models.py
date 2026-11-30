import json
from django.db import models
from django.contrib.auth.models import User
from apps.core.models import TimeStampedModel
from apps.templates_manager.models import ResumeTemplate

class Resume(TimeStampedModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='resumes')
    title = models.CharField(max_length=200, default='My Resume')
    template = models.ForeignKey(ResumeTemplate, on_delete=models.SET_NULL, null=True, blank=True, related_name='resumes')
    
    # Customization styling
    primary_color = models.CharField(max_length=20, default='#4F46E5')
    accent_color = models.CharField(max_length=20, default='#7C3AED')
    font_family = models.CharField(max_length=100, default="'Inter', sans-serif")
    font_size = models.CharField(max_length=20, default='normal')  # small, normal, large
    section_spacing = models.CharField(max_length=20, default='normal')  # compact, normal, relaxed
    page_margins = models.CharField(max_length=20, default='normal')  # narrow, normal, wide
    heading_style = models.CharField(max_length=50, default='bold_uppercase')
    show_profile_photo = models.BooleanField(default=True)
    
    # JSON for custom section ordering & visibility
    section_config = models.JSONField(default=dict, blank=True)
    
    is_completed = models.BooleanField(default=False)
    completion_percentage = models.PositiveIntegerField(default=15)
    is_archived = models.BooleanField(default=False)
    is_primary = models.BooleanField(default=False)
    target_job_role = models.CharField(max_length=150, blank=True)

    class Meta:
        ordering = ['-updated_at']
        indexes = [
            models.Index(fields=['user', 'is_archived', '-updated_at'], name='res_user_arch_upd_idx'),
        ]

    def __str__(self):
        return f"{self.title} ({self.user.username})"

    def calculate_completion(self):
        score = 0
        total = 7
        
        # 1. Personal Info
        if hasattr(self, 'personal_info') and self.personal_info.full_name and self.personal_info.email:
            score += 1
        # 2. Summary or objective
        if hasattr(self, 'personal_info') and (self.personal_info.summary or self.personal_info.career_objective):
            score += 1
        # 3. Education
        if self.educations.exists():
            score += 1
        # 4. Experience or Internships
        if self.experiences.exists() or self.internships.exists():
            score += 1
        # 5. Skills
        if self.skills.exists():
            score += 1
        # 6. Projects
        if self.projects.exists():
            score += 1
        # 7. Additional (Certifications / Languages / Achievements)
        if self.certifications.exists() or self.languages.exists() or self.achievements.exists():
            score += 1
            
        pct = int((score / total) * 100)
        self.completion_percentage = pct
        self.is_completed = pct >= 80
        self.save(update_fields=['completion_percentage', 'is_completed'])
        return pct

    def to_dict(self):
        """Export resume and all related sections as a comprehensive dictionary."""
        data = {
            'id': self.id,
            'title': self.title,
            'template_code': self.template.code if self.template else 'modern_pro',
            'primary_color': self.primary_color,
            'accent_color': self.accent_color,
            'font_family': self.font_family,
            'font_size': self.font_size,
            'section_spacing': self.section_spacing,
            'page_margins': self.page_margins,
            'heading_style': self.heading_style,
            'show_profile_photo': self.show_profile_photo,
        }
        
        if hasattr(self, 'personal_info'):
            p = self.personal_info
            data['personal_info'] = {
                'full_name': p.full_name,
                'professional_title': p.professional_title,
                'email': p.email,
                'phone': p.phone,
                'location': p.location,
                'address': p.address,
                'profile_image': p.profile_image.url if p.profile_image else '',
                'linkedin_url': p.linkedin_url,
                'github_url': p.github_url,
                'portfolio_url': p.portfolio_url,
                'website_url': p.website_url,
                'summary': p.summary,
                'career_objective': p.career_objective,
            }
        else:
            data['personal_info'] = {}

        data['educations'] = list(self.educations.values())
        data['experiences'] = list(self.experiences.values())
        data['skills'] = list(self.skills.values())
        data['projects'] = list(self.projects.values())
        data['internships'] = list(self.internships.values())
        data['certifications'] = list(self.certifications.values())
        data['achievements'] = list(self.achievements.values())
        data['languages'] = list(self.languages.values())
        data['additional_sections'] = list(self.additional_sections.values())
        return data

class PersonalInformation(TimeStampedModel):
    resume = models.OneToOneField(Resume, on_delete=models.CASCADE, related_name='personal_info')
    full_name = models.CharField(max_length=150, blank=True)
    professional_title = models.CharField(max_length=150, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    location = models.CharField(max_length=150, blank=True)
    address = models.CharField(max_length=255, blank=True)
    profile_image = models.ImageField(upload_to='resume_photos/', blank=True, null=True)
    linkedin_url = models.URLField(blank=True)
    github_url = models.URLField(blank=True)
    portfolio_url = models.URLField(blank=True)
    website_url = models.URLField(blank=True)
    summary = models.TextField(blank=True, help_text="Write 2-4 sentences about your experience, skills and career goals.")
    career_objective = models.TextField(blank=True)

    def __str__(self):
        return f"Personal Info: {self.full_name or self.resume.title}"

class Education(TimeStampedModel):
    resume = models.ForeignKey(Resume, on_delete=models.CASCADE, related_name='educations')
    degree = models.CharField(max_length=150)
    specialization = models.CharField(max_length=150, blank=True)
    institution = models.CharField(max_length=200)
    location = models.CharField(max_length=150, blank=True)
    start_date = models.CharField(max_length=50, blank=True)
    end_date = models.CharField(max_length=50, blank=True)
    is_current = models.BooleanField(default=False)
    cgpa_or_percentage = models.CharField(max_length=50, blank=True)
    coursework = models.TextField(blank=True)
    achievements = models.TextField(blank=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['display_order', '-created_at']

    def __str__(self):
        return f"{self.degree} - {self.institution}"

class Experience(TimeStampedModel):
    EMPLOYMENT_TYPES = [
        ('full_time', 'Full-time'),
        ('part_time', 'Part-time'),
        ('contract', 'Contract'),
        ('freelance', 'Freelance'),
        ('remote', 'Remote'),
    ]

    resume = models.ForeignKey(Resume, on_delete=models.CASCADE, related_name='experiences')
    job_title = models.CharField(max_length=150)
    company = models.CharField(max_length=150)
    employment_type = models.CharField(max_length=50, choices=EMPLOYMENT_TYPES, default='full_time')
    location = models.CharField(max_length=150, blank=True)
    start_date = models.CharField(max_length=50, blank=True)
    end_date = models.CharField(max_length=50, blank=True)
    is_current = models.BooleanField(default=False)
    responsibilities = models.TextField(blank=True, help_text="Key responsibilities and duties in bullet points or paragraphs.")
    achievements = models.TextField(blank=True, help_text="Measurable impact, achievements, and awards.")
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['display_order', '-created_at']

    def __str__(self):
        return f"{self.job_title} at {self.company}"

class Skill(TimeStampedModel):
    SKILL_CATEGORIES = [
        ('technical', 'Technical / Programming'),
        ('frontend', 'Frontend'),
        ('backend', 'Backend'),
        ('database', 'Databases'),
        ('cloud', 'Cloud & DevOps'),
        ('tools', 'Developer Tools'),
        ('soft_skills', 'Soft Skills'),
        ('other', 'Other'),
    ]

    PROFICIENCY_LEVELS = [
        ('beginner', 'Beginner'),
        ('intermediate', 'Intermediate'),
        ('advanced', 'Advanced'),
        ('expert', 'Expert'),
    ]

    resume = models.ForeignKey(Resume, on_delete=models.CASCADE, related_name='skills')
    name = models.CharField(max_length=100)
    category = models.CharField(max_length=50, choices=SKILL_CATEGORIES, default='technical')
    proficiency = models.CharField(max_length=50, choices=PROFICIENCY_LEVELS, default='intermediate')
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['display_order', 'category', 'name']

    def __str__(self):
        return f"{self.name} ({self.get_category_display()})"

class Project(TimeStampedModel):
    resume = models.ForeignKey(Resume, on_delete=models.CASCADE, related_name='projects')
    title = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    technologies = models.CharField(max_length=255, blank=True, help_text="e.g. Django, Python, PostgreSQL, Redis")
    duration = models.CharField(max_length=50, blank=True)
    github_url = models.URLField(blank=True)
    live_demo_url = models.URLField(blank=True)
    key_contributions = models.TextField(blank=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['display_order', '-created_at']

    def __str__(self):
        return self.title

class Internship(TimeStampedModel):
    resume = models.ForeignKey(Resume, on_delete=models.CASCADE, related_name='internships')
    job_title = models.CharField(max_length=150)
    organization = models.CharField(max_length=150)
    location = models.CharField(max_length=150, blank=True)
    start_date = models.CharField(max_length=50, blank=True)
    end_date = models.CharField(max_length=50, blank=True)
    is_current = models.BooleanField(default=False)
    description = models.TextField(blank=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['display_order', '-created_at']

    def __str__(self):
        return f"{self.job_title} at {self.organization}"

class Certification(TimeStampedModel):
    resume = models.ForeignKey(Resume, on_delete=models.CASCADE, related_name='certifications')
    name = models.CharField(max_length=200)
    issuing_organization = models.CharField(max_length=150)
    issue_date = models.CharField(max_length=50, blank=True)
    expiration_date = models.CharField(max_length=50, blank=True)
    credential_id = models.CharField(max_length=100, blank=True)
    credential_url = models.URLField(blank=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['display_order', '-created_at']

    def __str__(self):
        return f"{self.name} - {self.issuing_organization}"

class Achievement(TimeStampedModel):
    resume = models.ForeignKey(Resume, on_delete=models.CASCADE, related_name='achievements')
    title = models.CharField(max_length=200)
    issuer = models.CharField(max_length=150, blank=True)
    date = models.CharField(max_length=50, blank=True)
    description = models.TextField(blank=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['display_order', '-created_at']

    def __str__(self):
        return self.title

class Language(TimeStampedModel):
    PROFICIENCY_LEVELS = [
        ('native', 'Native / Bilingual'),
        ('fluent', 'Fluent'),
        ('professional', 'Professional Working'),
        ('conversational', 'Conversational'),
        ('basic', 'Basic / Elementary'),
    ]

    resume = models.ForeignKey(Resume, on_delete=models.CASCADE, related_name='languages')
    name = models.CharField(max_length=100)
    proficiency = models.CharField(max_length=50, choices=PROFICIENCY_LEVELS, default='fluent')
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['display_order', 'name']

    def __str__(self):
        return f"{self.name} ({self.get_proficiency_display()})"

class AdditionalSection(TimeStampedModel):
    SECTION_TYPES = [
        ('publication', 'Publication'),
        ('volunteer', 'Volunteer Experience'),
        ('leadership', 'Leadership Experience'),
        ('hobby', 'Interest / Hobby'),
        ('custom', 'Custom Section'),
    ]

    resume = models.ForeignKey(Resume, on_delete=models.CASCADE, related_name='additional_sections')
    section_title = models.CharField(max_length=150)
    section_type = models.CharField(max_length=50, choices=SECTION_TYPES, default='custom')
    content = models.TextField(blank=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['display_order', 'created_at']

    def __str__(self):
        return f"{self.section_title} ({self.get_section_type_display()})"

class ResumeVersion(TimeStampedModel):
    resume = models.ForeignKey(Resume, on_delete=models.CASCADE, related_name='versions')
    version_number = models.PositiveIntegerField(default=1)
    title = models.CharField(max_length=200)
    snapshot_data = models.JSONField(default=dict)

    class Meta:
        ordering = ['-version_number']

    def __str__(self):
        return f"{self.resume.title} - v{self.version_number}"
