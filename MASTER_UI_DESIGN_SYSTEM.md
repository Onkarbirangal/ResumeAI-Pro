# RESUMEAI PRO — MASTER UI/UX DESIGN SYSTEM

**Product Name**: ResumeAI Pro  
**Tagline**: *"Build Your Future. Create Your Perfect Resume with AI."*  
**Design Philosophy**: Clean white surfaces, soft gray canvas, indigo and violet accents, crisp typography, and systematic responsive spacing inspired by modern SaaS document tools.  
**Tech Stack**: Python 3.12+, Django 5.2, Bootstrap 5, Vanilla JavaScript (ES6+), CSS3 Grid/Flexbox, Chart.js, ReportLab, python-docx  
**Verification Legend**: `[✓] PASS` | `[✗] FAIL` | `[~] PARTIAL` | `[ ] NOT TESTED` | `[!] BLOCKED`  
**Design System Audit Status**: **[✓] PASS — Verified across CSS tokens, base portal templates, and 40/40 automated Django tests**

---

## 1. Core Color System (`static/css/design-system.css`)

```css
:root {
  /* Brand Primary & Accents */
  --primary: #4F46E5;
  --primary-hover: #4338CA;
  --secondary: #7C3AED;
  --secondary-hover: #6D28D9;
  --accent: #0EA5E9;

  /* Neutral Surfaces & Canvas */
  --background: #F8FAFC;
  --surface: #FFFFFF;
  --subtle: #F1F5F9;

  /* Typography Colors */
  --text-primary: #0F172A;
  --text-secondary: #475569;
  --text-muted: #64748B;

  /* Borders & Dividers */
  --border: #E2E8F0;
  --border-strong: #CBD5E1;
  --border-focus: #818CF8;

  /* Feedback & Semantic Colors */
  --success: #16A34A;
  --warning: #D97706;
  --danger: #DC2626;
  --info: #0284C7;
}
```

---

## 2. Systematic Spacing & Layout Tokens

```css
:root {
  --space-1: 4px;
  --space-2: 8px;
  --space-3: 12px;
  --space-4: 16px;
  --space-5: 20px;
  --space-6: 24px;
  --space-7: 32px;
  --space-8: 40px;
  --space-9: 48px;

  --sidebar-user-width: 260px;
  --sidebar-user-collapsed: 76px;
  --sidebar-admin-width: 270px;
  --sidebar-admin-collapsed: 76px;
  --navbar-height-desktop: 68px;
  --navbar-height-mobile: 60px;
  --content-padding-desktop: 24px;
  --content-padding-tablet: 18px;
  --content-padding-mobile: 14px;
  --user-max-width: 1700px;
  --admin-max-width: 1700px;

  --card-radius: 12px;
  --card-padding-desktop: 20px;
  --card-padding-mobile: 14px;
  --input-height: 44px;
  --input-radius: 8px;
  --btn-radius: 8px;
}
```

---

## 3. Typography & Component Scales

- **Font Family**: `'Inter', system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`
- **Page Title (`h1, .h1, .page-title`)**: `22px` mobile / `28px` desktop (`>=992px`), `font-weight: 700; line-height: 1.3`
- **Section Heading (`h2, .h2, .section-heading`)**: `18px` mobile / `20px` desktop (`>=992px`), `font-weight: 600; line-height: 1.35`
- **Card Heading (`h3, .h3, .card-heading`)**: `16px`, `font-weight: 600; line-height: 1.4`
- **Subheadings (`h4`–`h6`)**: `15px`, `14px`, `13px`
- **Body Text (`p, .body-text`)**: `14px` mobile / `15px` desktop (`>=992px`), `line-height: 1.55`
- **Small / Micro Text**: `12px` (`small`) / `11px` (`.text-xs`)
- **Button Sizes**:
  - `.btn-sm`: `32px` height
  - `.btn-md`: `40px` height
  - `.btn-lg`: `48px` height
- **Form Inputs**: `44px` height (`--input-height`), `8px` radius (`--input-radius`)
- **Cards**: `12px` border radius (`--card-radius`), `20px` desktop padding, `14px` mobile padding

---

## 4. Three-Portal Navigation Architecture

### A. Public Marketing Website (`templates/base_public.html`, `static/css/public.css`)
- Clean public navigation header, pricing & gallery views, and zero leakage of User/Admin internal chrome.
- Public Template Gallery (`templates/templates_gallery/gallery.html` & `detail.html`) dynamically selects `base_public.html` for anonymous visitors and `base_user.html` for authenticated users.

### B. User Portal (`templates/base_user.html`, `static/css/user-dashboard.css`)
- **Desktop (`>=992px`)**: Fixed `260px` sidebar with persistent collapse toggle (`260px` <-> `76px` saved in `localStorage`) and dynamic Bootstrap tooltips in collapsed mode (`syncSidebarTooltips()`).
- **Mobile (`<992px`)**: Offcanvas drawer triggered by `#sidebarToggle` with darkened backdrop `#sidebarBackdrop`.
- **4-Section Sidebar Taxonomy**:
  1. **Workspace**: Dashboard, My Resumes, Create Resume, AI Resume Builder, Template Gallery
  2. **AI Career Tools**: ATS Resume Checker, Job Description Matcher, AI Cover Letter, Resume Import
  3. **My Library**: Resume Versions (`?filter=versions`), Download History (`payments:history`), Saved Templates (`?filter=favorites`), Archived Resumes (`?filter=archived`)
  4. **Account**: Profile, Subscription, Notifications, Support, Settings, Logout
- **Sidebar Footer & Global Feedback**: Capped AI credit progress bar (`max-width: 100%`), unified responsive breadcrumb navbar header, and global toast notifier (`window.showToast()`).

### C. Admin Portal (`templates/base_admin.html`, `static/css/admin-dashboard.css`)
- **Desktop (`>=992px`)**: Dark-navy `270px` sidebar with 23 categorized administrative modules (`admin_portal:*`).
- **Mobile (`<992px`)**: Offcanvas drawer with `#adminSidebarToggle`, `#adminSidebarCloseBtn`, and `#adminSidebarBackdrop`.
- **Paginated Enterprise Tables**: Server-side 25-row pagination (`Paginator`) on Users (`admin_users_view`), Resumes (`admin_resumes_view`), and AI Usage Logs (`admin_ai_usage_view`), plus responsive table wrappers (`.admin-table > .table-responsive`).

---

## 5. Signature Application Workflows

1. **4-Step Resume Creation Wizard (`templates/resumes/create.html`)**:
   - Step 1: Resume Details
   - Step 2: Career Target
   - Step 3: Select Template (with live search & category filter pills)
   - Step 4: Continue to Resume Editor (configuration summary)
2. **11-Section Responsive Resume Builder (`templates/resumes/builder.html`, `static/js/resume-builder.js`, `static/css/resume-builder.css`)**:
   - **Desktop (`>=1200px`)**: 3-column layout (Section Navigation + Editor + Live A4 Scaled Preview).
   - **Tablet/Mobile (`<1200px`)**: Dual-mode tab switcher (`.builder-view-tabs`), zoom percentage readout (`#builderZoomReadout`), and mobile bottom bar (`.builder-mobile-bottom-bar`).
   - **Editor Controls**: Undo/Redo stack (`performUndo`, `performRedo`), Manual Save (`performSave(true)`), Move Up / Move Down / Duplicate (`moveItemBlock`, `duplicateItemBlock`), dynamic section counters, categorized skills (`#newSkillCategory`), and live support for Personal Info, Summary, Objective, Experience, Internships, Education, Skills, Projects, Certifications, Achievements, Languages, and Additional Sections.
3. **60-Template Rendering Engine (`templates/resumes/template_render.html`, `static/css/templates.css`)**:
   - Unified variable rendering across `two_column_left`, `two_column_right`, `modern_header`, `executive_split`, and `single_column` layout branches.

---

## 6. Accessibility & Browser Mechanics

- `@media (prefers-reduced-motion: reduce)` honored in `static/css/design-system.css` to disable transitions/animations for motion-sensitive users.
- Global `box-sizing: border-box`, `min-width: 0` on flex/grid children (`.row > *`, `.d-flex > *`, `.grid > *`, `.app-layout > *`, `.main-content-wrapper`, `.admin-main-wrapper`), and `overflow-x: hidden` on `body`.
- Interactive filter pills housed in overflow-managed containers to avoid whole-page horizontal scrolling down to `320px`.
