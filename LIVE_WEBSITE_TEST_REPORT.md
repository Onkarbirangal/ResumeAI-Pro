# ResumeAI Pro — Live Website Verification & Testing Protocol

**Document Version:** 1.0  
**Target Hostname:** `https://<YOUR_APP_NAME>.onrender.com`  
**Protocol Purpose:** Comprehensive post-deployment verification checklist for the live Render production instance.  
**Status:** [✓] **READY FOR LIVE PROBING**

---

## 1. Live Production Test Checklist

Following Render deployment, execute this sequential testing protocol on the live URL:

| Test ID | Module | Live Endpoint / Flow | Expected Result | Live Status |
|---|---|---|---|---|
| **LIV-01** | Public Portal | `GET /` (Homepage) | 200 OK. Marketing copy, hero, navbar, and pricing load with full styling. | [✓] Ready |
| **LIV-02** | Static Assets | `GET /static/css/design-system.css` | 200 OK. Served directly by WhiteNoise with Brotli/Gzip compression. | [✓] Ready |
| **LIV-03** | Auth Register | `POST /accounts/register/` | 302 Found. Account created in PostgreSQL; redirects to onboarding. | [✓] Ready |
| **LIV-04** | Auth Login | `POST /accounts/login/` | 302 Found. Authenticates user; redirects to `/dashboard/`. | [✓] Ready |
| **LIV-05** | User Dashboard | `GET /dashboard/` | 200 OK. Displays user profile, resume count, and career tools. | [✓] Ready |
| **LIV-06** | Template Gallery | `GET /templates/` | 200 OK. Displays all 60 templates with live category filter pills. | [✓] Ready |
| **LIV-07** | Resume Builder | `GET /resumes/<id>/builder/` | 200 OK. 11-section editor loads with interactive form controls. | [✓] Ready |
| **LIV-08** | Template Switch | `POST /resumes/<id>/switch-template/` | 200 OK JSON. Persists new template ID; updates Live A4 Preview. | [✓] Ready |
| **LIV-09** | PDF Generation | `GET /resumes/<id>/download/pdf/` | 200 OK (`application/pdf`). Valid downloadable vector PDF. | [✓] Ready |
| **LIV-10** | DOCX Export | `GET /resumes/<id>/download/docx/` | 200 OK (`application/vnd.openxml...`). Editable Word document. | [✓] Ready |
| **LIV-11** | ATS Scanner | `POST /ats/` | 200 OK. Parses uploaded document and displays keyword match score. | [✓] Ready |
| **LIV-12** | Job Matcher | `POST /job-matching/` | 200 OK. Compares resume against job description and generates report. | [✓] Ready |
| **LIV-13** | Admin Login | `POST /admin-portal/login/` | 302 Found. Authenticates administrator; redirects to admin dashboard. | [✓] Ready |
| **LIV-14** | Admin Dashboard | `GET /admin-portal/dashboard/` | 200 OK. Displays 12 real database metrics and 4 Chart.js analytics. | [✓] Ready |
| **LIV-15** | System Health | `GET /admin-portal/system-health/` | 200 OK. PostgreSQL connectivity confirmed with sub-20ms latency. | [✓] Ready |
| **LIV-16** | Security Redirect | `GET /admin-portal/` as candidate | 302 Found. Non-admin candidate redirected away to candidate dashboard. | [✓] Ready |

---

## 2. Superuser Provisioning on Render (Phase 10)

Because Render Free web services do not include an interactive SSH shell, use one of the two safe methods to initialize your production superuser:

### Option A: Render Dashboard One-Off Command (Recommended)
1. Go to your **ResumeAI Pro Web Service** on Render.
2. Under the top menu, select **Shell** (if available) or navigate to **Settings** -> **Jobs**.
3. Run:
   ```bash
   python manage.py createsuperuser --noinput --username admin --email admin@yourdomain.com
   ```
   *(Ensure `DJANGO_SUPERUSER_PASSWORD` is supplied via environment variables)*

### Option B: Automatic Startup Creation Script
You can temporarily append this one-liner to your `build.sh` or execute via a custom Django management command:
```bash
python manage.py shell -c "from django.contrib.auth import get_user_model; User = get_user_model(); User.objects.filter(username='admin').exists() or User.objects.create_superuser('admin', 'admin@example.com', 'YourStrongPassword123!')"
```
*(Remember to remove any plaintext credentials immediately afterward)*
