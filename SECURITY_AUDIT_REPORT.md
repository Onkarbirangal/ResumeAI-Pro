# RESUMEAI PRO — SECURITY AUDIT REPORT

**Product Name**: ResumeAI Pro  
**Audit Scope**: Authentication, Portal RBAC Isolation, CSRF & Webhook Cryptography, Subscription Entitlements, Input/Export Sanitization, Deployment Security Settings  
**Checks Executed**: `python manage.py check`, `python manage.py check --deploy`, `python manage.py test tests` (`40 / 40 OK`)  
**Verification Legend**: `[✓] PASS` | `[✗] FAIL` | `[~] PARTIAL` | `[ ] NOT TESTED` | `[!] BLOCKED`

---

## 1. Security Controls Matrix

| Control Area | Implementation / Evidence | Verification Status | Notes |
|---|---|---|---|
| **Portal Separation & RBAC Middleware** | `AuditAndSecurityMiddleware` (`apps/core/middleware.py`) & `@require_admin_perm` (`apps/admin_portal/views.py`) + `AdminProfile` (`apps/accounts/models.py`) | `[✓] PASS` | Verified via `test_admin_portal_security_and_isolation` and `test_workflow_6_admin_role_based_access_controls` |
| **Webhook Signature Verification & Replay Guard** | `razorpay_webhook_view` (`apps/payments/views.py`) validates `X-Razorpay-Signature` with HMAC-SHA256 + `hmac.compare_digest`, returns `400` on invalid/missing signature when `RAZORPAY_KEY_SECRET` is configured, deduplicates `transaction_id` | `[✓] PASS` | Verified via `test_razorpay_webhook_hmac_verification` |
| **ReportLab XML Escaping** | `apps/resumes/export_engine.py` wraps user strings with `xml.sax.saxutils.escape` (`_esc`) | `[✓] PASS` | Prevents ReportLab `Paragraph` XML crash/injection on `&`, `<`, `>`; verified via `test_export_special_characters_and_all_sections` |
| **Server-Side Plan Quotas** | `resume_create_view` (`apps/resumes/views.py`) enforces `SubscriptionPlan.max_resumes` | `[✓] PASS` | Verified via `test_4_step_create_wizard_and_plan_entitlement` |
| **Audit & Admin Activity Logging** | `AuditLog` & `AdminActivityLog` (`apps/admin_management/models.py`) track auth events and admin mutations with IP metadata | `[✓] PASS` | Verified across registration & admin actions |
| **HTTP Security Headers & Cookie Flags** | `config/settings.py` sets `SECURE_CONTENT_TYPE_NOSNIFF`, `SESSION_COOKIE_HTTPONLY`, `X_FRAME_OPTIONS = 'DENY'`, and conditional HTTPS hardening when `not DEBUG` | `[✓] PASS` | Enforced in settings |
| **Django `--deploy` Security Audit** | `python manage.py check --deploy` executed against local dev config (`DEBUG=True`) | `[~] PARTIAL` | Expected 6 dev-mode warnings (`DEBUG=True`, local dev `SECRET_KEY`, SSL flags off while `DEBUG=True`) — must resolve via production env vars before public launch |
| **Live Payment Gateway Checkout Verification** | `checkout_view` (`apps/payments/views.py`) currently creates a simulated `payment_gateway='mock'` transaction on POST | `[~] PARTIAL` | Suitable for staging/demo only; replace with live gateway order & server-side payment signature verification prior to live commercial billing |

---

## 2. Observed `python manage.py check --deploy` Output (Dev Environment)

Running `python manage.py check --deploy` under local `.env` (`DEBUG=True`) reports 6 standard deployment warnings:
- `security.W004`: `SECURE_HSTS_SECONDS` not active in local debug mode (`if not DEBUG` block in `config/settings.py`)
- `security.W008`: `SECURE_SSL_REDIRECT` not active in local debug mode
- `security.W009`: Development `SECRET_KEY` length/entropy warning
- `security.W012`: `SESSION_COOKIE_SECURE` not set in local debug mode
- `security.W016`: `CSRF_COOKIE_SECURE` not set in local debug mode
- `security.W018`: `DEBUG=True` must be `False` in production

---

## 3. Mandatory Pre-Production Security Actions

1. Set `DEBUG=False`, a 50+ character high-entropy `SECRET_KEY`, strict `ALLOWED_HOSTS`, and HTTPS termination in production.
2. Provide `RAZORPAY_KEY_SECRET` (non-empty) so `razorpay_webhook_view` enforces HMAC-SHA256 verification on every webhook call.
3. Replace the demo `payment_gateway='mock'` flow inside `apps/payments/views.py` (`checkout_view` / `payment_verify_view`) with real server-side gateway payment capture & signature validation before accepting real payments.
4. Keep `.env` untracked in Git (`.gitignore`) and store real API keys (`GEMINI_API_KEY`, `OPENAI_API_KEY`, `RAZORPAY_KEY_SECRET`) exclusively in the host's secret manager.
