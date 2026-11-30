# RESUMEAI PRO — ULTIMATE AI RESUME BUILDER
> **"Build Your Future. Create Your Perfect Resume with AI."**

ResumeAI Pro is a full-stack AI-powered resume creation and career SaaS platform built with **Python 3.12+**, **Django 5.2**, **Bootstrap 5**, and **Vanilla JavaScript (ES6+)**. It provides three isolated portals (Public Marketing Website, User Dashboard & Live Resume Studio, and Enterprise Admin Portal), **60 curated resume templates across 7 categories**, an 11-section live interactive resume builder, deterministic ATS analysis, Job Description Matching with tailored resume snapshots, AI Cover Letter generation, ReportLab PDF & python-docx exports, subscription quota enforcement, and HMAC-SHA256 webhook verification.

---

## 1. Three-Portal Architecture

1. **Public Marketing Website (`/`, `templates/base_public.html`, `static/css/public.css`)**
   - Home, Features, Pricing, About, Contact, Privacy Policy, Terms of Service, and Public Template Gallery (`templates/templates_gallery/gallery.html`).
2. **Candidate User Portal (`/dashboard/`, `/resumes/`, `templates/base_user.html`, `static/css/user-dashboard.css`)**
   - Collapsible 4-section sidebar (`Workspace`, `AI Career Tools`, `My Library`, `Account`), persistent desktop collapse (`260px` <-> `76px` with dynamic tooltips), and mobile offcanvas navigation drawer.
   - **4-Step Resume Creation Wizard (`templates/resumes/create.html`)**: Resume Details -> Career Target -> Template Selection (live search & category filter pills) -> Configuration Summary, protected by server-side `SubscriptionPlan.max_resumes` quotas.
   - **11-Section Responsive Resume Builder (`templates/resumes/builder.html`, `static/js/resume-builder.js`)**: Undo/Redo stack, Manual Save + Autosave, Zoom readout (`#builderZoomReadout`), Move Up/Down/Duplicate controls, Personal Info, Summary, Objective, Experience, Internships, Education, Categorized Skills, Projects, Certifications, Achievements, Languages, Additional Sections, Resume Versions, and Archive/Unarchive management.
   - **AI & Career Tools**: 5-tab AI Writing Studio (`apps/ai_assistant/`), deterministic PDF/DOCX ATS Checker (`apps/ats_analyzer/`), Job Description Matcher with `Save Tailored Snapshot` (`apps/job_matcher/`), AI Cover Letters (`apps/cover_letters/`), Resume Import (`apps/resume_import/`), and Download History (`payments:history`).
3. **Independent Admin Portal (`/admin-portal/`, `templates/base_admin.html`, `static/css/admin-dashboard.css`)**
   - Strictly isolated behind `AuditAndSecurityMiddleware` (`apps/core/middleware.py`) and `@require_admin_perm` RBAC decorators (`apps/admin_portal/views.py`).
   - Features 23 management sections: Overview (`TruncDate` real database Chart.js telemetry over `?range=7d|30d|all`), paginated Users/Resumes/AI Usage Logs (25 items/page), Admin Roles, 60+ Templates & Categories, Live `AIProviderConfiguration`, Subscriptions, Payments, Coupon CRUD, Tickets, Broadcast Notifications, Multi-CSV Exports (`users_csv`, `resumes_csv`, `payments_csv`), Audit Logs, CMS, Email, Security, and General Settings.

---

## 2. Technology Stack

| Layer | Technologies |
|---|---|
| **Backend** | Python 3.12+, Django 5.2, Django ORM, Django Auth, Django Forms & Sessions |
| **Frontend** | HTML5, CSS3, Bootstrap 5, Bootstrap Icons, Chart.js, Vanilla JavaScript (ES6+) |
| **Stylesheets** | `design-system.css`, `public.css`, `user-dashboard.css`, `admin-dashboard.css`, `resume-builder.css`, `templates.css` |
| **Document Export** | **ReportLab** (XML-escaped vector PDF via `_esc`), **python-docx** (run-styled Word DOCX) |
| **Document Ingestion** | **PyMuPDF (fitz)**, **python-docx** |
| **AI Providers** | Google Gemini & OpenAI (`AIProviderConfiguration`) + deterministic zero-key heuristic fallback |
| **Database** | SQLite (development) / PostgreSQL via `dj-database-url` (production), with composite performance indexes |
| **Static Assets & Server** | Django 5.2 `STORAGES` (`CompressedManifestStaticFilesStorage` via WhiteNoise), Gunicorn |

---

## 3. Quick Start (Local Development)

```powershell
# 1. Activate virtual environment & install dependencies
pip install -r requirements.txt

# 2. Configure environment
copy .env.example .env

# 3. Apply migrations & seed catalog/plans/CMS/demo accounts
python manage.py migrate
python manage.py seed_templates
python manage.py seed_plans
python manage.py seed_cms
python manage.py create_demo_users

# 4. Collect static assets (optional locally, required in production) & launch
python manage.py collectstatic --noinput
python manage.py runserver
```

### Demo Accounts (`create_demo_users`)
| Role | Username / Email | Password | Portal URL |
|---|---|---|---|
| **Super Admin** | `admin@resumeaipro.com` | `Admin@123456` | `/admin-portal/login/` |
| **Staff Admin** | `manager@resumeaipro.com` | `Admin@123456` | `/admin-portal/login/` |
| **Candidate User (Pro Plan)** | `user@resumeaipro.com` | `User@123456` | `/accounts/login/` |

---

## 4. Verification & Testing

```bash
python manage.py check
node --check "static/js/resume-builder.js"
python manage.py test tests
```

Latest verified suite run: **`Ran 40 tests in 84.995s — OK`** across:
- `tests/test_all_templates_and_workflows.py` (12 tests — all 60 templates HTML/PDF/DOCX + 7 workflows)
- `tests/test_responsive_design.py` (20 tests — CSS design system, responsive bases, builder controls, Internships, 4-step wizard, plan quotas, HMAC webhooks, Admin charts/CSV)
- `tests/test_saas.py` (8 tests — core SaaS auth, onboarding, autosave, export, ATS, AI fallback, admin RBAC)

---

## 5. Production Deployment Notes

- Set `DEBUG=False`, a 50+ character `SECRET_KEY`, strict `ALLOWED_HOSTS`, `DATABASE_URL` (PostgreSQL), and `RAZORPAY_KEY_SECRET` (for HMAC webhook verification).
- Use `build.sh` as build step and set your process start command (no `Procfile` is included in root) to:
  `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT`
- Note that `apps/payments/views.py` (`checkout_view`) currently simulates demo checkout (`payment_gateway='mock'`); wire live gateway order/payment capture before accepting real commercial payments.

---

## 6. Engineering & QA Deliverables

- [MASTER_UI_DESIGN_SYSTEM.md](./MASTER_UI_DESIGN_SYSTEM.md) — Color palette, spacing/typography tokens, sidebar & builder architecture
- [APPLICATION_UPGRADE_REPORT.md](./APPLICATION_UPGRADE_REPORT.md) — Complete subsystem-by-subsystem transformation log
- [RESPONSIVE_UI_TEST_REPORT.md](./RESPONSIVE_UI_TEST_REPORT.md) — Responsive CSS breakpoint matrix & DOM/CSS verification scope
- [FUNCTIONAL_TEST_REPORT.md](./FUNCTIONAL_TEST_REPORT.md) — Full 40-test inventory & functional regression proof
- [SECURITY_AUDIT_REPORT.md](./SECURITY_AUDIT_REPORT.md) — RBAC isolation, webhook HMAC, XML escaping, and `--deploy` warnings
- [DEPLOYMENT_READINESS_REPORT.md](./DEPLOYMENT_READINESS_REPORT.md) — Static manifest, DB indexes, and production cutover checklist
