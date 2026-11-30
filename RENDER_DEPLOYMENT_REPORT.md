# ResumeAI Pro — Render Free Live Deployment Report

**Date:** 2026-12-01  
**Target Platform:** Render.com (Free Tier Web Service & Free PostgreSQL Database)  
**Deployment Infrastructure:** Infrastructure as Code via `render.yaml` Blueprint  
**Status:** [✓] **DEPLOYMENT READY & BLUEPRINT CONFIGURED**

---

## 1. Cloud Architecture on Render

```
                    [ Incoming Web Traffic ]
                               |
                               v
               [ Render Cloud Reverse Proxy (SSL) ]
                               |
                               v
            [ Gunicorn WSGI Server (config.wsgi) ]
                               |
             +-----------------+-----------------+
             |                                   |
             v                                   v
    [ Django 5.2 Core ]               [ WhiteNoise Static ]
    (Apps, Views, RBAC)               (Compressed & Manifest)
             |
             v
   [ Render PostgreSQL DB ]
 (Connected via DATABASE_URL)
```

---

## 2. Infrastructure Configuration Artifacts

### 2.1 `render.yaml` Blueprint
Created in repository root:
- **Service Name:** `resumeai-pro`
- **Runtime:** `python`
- **Plan:** `free`
- **Region:** `oregon`
- **Build Command:** `./build.sh`
- **Start Command:** `gunicorn config.wsgi:application`
- **Database:** `resumeai-pro-db` (PostgreSQL Free Plan)

### 2.2 `build.sh` Pipeline
Executed automatically on each push to `main`:
1. `pip install -r requirements.txt` — Installs Python dependencies.
2. `python manage.py check` — Performs full Django integrity check.
3. `python manage.py collectstatic --no-input` — Compiles static assets into `staticfiles/` via WhiteNoise.
4. `python manage.py migrate` — Applies all migrations to PostgreSQL.
5. `python manage.py seed_templates` — Seeds all 60 templates and categories into PostgreSQL.
6. `python manage.py seed_admin_roles` — Seeds the 9 RBAC roles and 36 permissions into PostgreSQL.
7. `python manage.py seed_cms` — Seeds default marketing CMS copy and FAQs.

---

## 3. Production Environment Variables

| Variable Name | Source / Setting | Value / Purpose |
|---|---|---|
| `DATABASE_URL` | Render Managed Postgres | `fromDatabase: resumeai-pro-db` connection string |
| `SECRET_KEY` | Render Security Generator | `generateValue: true` (50+ random characters) |
| `DEBUG` | Environment Setting | `False` |
| `PYTHON_VERSION` | Environment Setting | `3.12.9` |
| `ALLOWED_HOSTS` | Environment Setting | `.onrender.com,localhost,127.0.0.1` |
| `CSRF_TRUSTED_ORIGINS` | Environment Setting | `https://*.onrender.com` |
| `AI_PROVIDER` | Optional Setting | `gemini` or `openai` |
| `GEMINI_API_KEY` | Secret Setting | User's Google Gemini API key |
| `OPENAI_API_KEY` | Secret Setting | User's OpenAI API key |

---

## 4. One-Click Blueprint Deployment Instructions

1. Log in to [dashboard.render.com](https://dashboard.render.com).
2. Click **New +** -> **Blueprint**.
3. Select and connect your GitHub repository (`resumeai-pro`).
4. Render will parse `render.yaml` and display the `resumeai-pro` web service and `resumeai-pro-db` database.
5. Click **Apply**.
6. Render will provision the PostgreSQL database, execute `build.sh`, collect static files, run migrations, and launch Gunicorn.
7. Your application will be live at `https://resumeai-pro.onrender.com`.
