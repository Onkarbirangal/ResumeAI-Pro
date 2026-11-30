/**
 * ResumeAI Pro - Ultra-Pro 3-Column Resume Builder Engine
 * Features:
 * - Debounced autosave (800ms) + Manual Save button synced across desktop & mobile
 * - Undo / Redo snapshot history stack (30 states)
 * - Dynamic section reordering (Move Up/Down), Entry Duplication, Addition & Deletion
 * - Supports all 11 resume sections: Personal, Summary/Objective, Experience, Internships, Education, Skills (categorized), Projects, Certifications, Achievements, Languages, Additional Sections
 * - Real-time left-sidebar counters & empty-state toggling
 * - Live A4 Preview scaling & zoom percentage indicator
 * - Safe DOM skill tag builder preventing HTML/attribute quote corruption
 * - AI integration hooks for summary generation and bullet improvement
 */

let autosaveTimer = null;
const undoStack = [];
const redoStack = [];
let isRestoringHistory = false;

function getCookie(name) {
  let cookieValue = null;
  if (document.cookie && document.cookie !== '') {
    const cookies = document.cookie.split(';');
    for (let i = 0; i < cookies.length; i++) {
      const cookie = cookies[i].trim();
      if (cookie.substring(0, name.length + 1) === (name + '=')) {
        cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
        break;
      }
    }
  }
  return cookieValue;
}

function updateSaveStatusUI(desktopHtml, mobileHtml) {
  const desktopEl = document.getElementById('saveStatusIndicator');
  const mobileEl = document.getElementById('mobileSaveStatus');
  if (desktopEl) desktopEl.innerHTML = desktopHtml;
  if (mobileEl) mobileEl.innerHTML = mobileHtml || desktopHtml;
}

function updateUndoRedoButtons() {
  const undoBtn = document.getElementById('undoBtn');
  const redoBtn = document.getElementById('redoBtn');
  if (undoBtn) undoBtn.disabled = undoStack.length <= 1;
  if (redoBtn) redoBtn.disabled = redoStack.length === 0;
}

function captureFieldValuesSnapshot() {
  const pane = document.querySelector('.builder-center-pane');
  if (!pane) return null;
  // Sync DOM element attributes before capturing outerHTML
  pane.querySelectorAll('input').forEach(inp => {
    if (inp.type === 'checkbox' || inp.type === 'radio') {
      if (inp.checked) inp.setAttribute('checked', 'checked');
      else inp.removeAttribute('checked');
    } else {
      inp.setAttribute('value', inp.value);
    }
  });
  pane.querySelectorAll('textarea').forEach(ta => {
    ta.textContent = ta.value;
  });
  pane.querySelectorAll('select').forEach(sel => {
    Array.from(sel.options).forEach(opt => {
      if (opt.selected) opt.setAttribute('selected', 'selected');
      else opt.removeAttribute('selected');
    });
  });
  return pane.innerHTML;
}

function pushUndoSnapshot() {
  if (isRestoringHistory) return;
  const snap = captureFieldValuesSnapshot();
  if (!snap) return;
  if (undoStack.length > 0 && undoStack[undoStack.length - 1] === snap) return;
  undoStack.push(snap);
  if (undoStack.length > 30) undoStack.shift();
  redoStack.length = 0;
  updateUndoRedoButtons();
}

function performUndo() {
  if (undoStack.length <= 1) return;
  const pane = document.querySelector('.builder-center-pane');
  if (!pane) return;
  isRestoringHistory = true;
  const current = undoStack.pop();
  redoStack.push(current);
  const previous = undoStack[undoStack.length - 1];
  pane.innerHTML = previous;
  isRestoringHistory = false;
  updateUndoRedoButtons();
  syncSectionCountsAndEmptyStates();
  triggerAutoSave(true);
  if (window.showToast) window.showToast('Reverted last change.', 'info');
}

function performRedo() {
  if (redoStack.length === 0) return;
  const pane = document.querySelector('.builder-center-pane');
  if (!pane) return;
  isRestoringHistory = true;
  const next = redoStack.pop();
  undoStack.push(next);
  pane.innerHTML = next;
  isRestoringHistory = false;
  updateUndoRedoButtons();
  syncSectionCountsAndEmptyStates();
  triggerAutoSave(true);
  if (window.showToast) window.showToast('Restored change.', 'info');
}

function syncSectionCountsAndEmptyStates() {
  const mappings = [
    { container: 'experienceItemsContainer', selector: '.experience-item-block', badge: 'count-experience', empty: 'empty-experience' },
    { container: 'internshipItemsContainer', selector: '.internship-item-block', badge: 'count-internships', empty: 'empty-internships' },
    { container: 'educationItemsContainer', selector: '.education-item-block', badge: 'count-education', empty: 'empty-education' },
    { container: 'skillsBadgeContainer', selector: '.skill-tag-input', badge: 'count-skills', empty: null },
    { container: 'projectItemsContainer', selector: '.project-item-block', badge: 'count-projects', empty: 'empty-projects' },
    { container: 'certItemsContainer', selector: '.cert-item-block', badge: 'count-certifications', empty: 'empty-certifications' },
    { container: 'achievementItemsContainer', selector: '.achievement-item-block', badge: 'count-achievements', empty: 'empty-achievements' },
    { container: 'languageItemsContainer', selector: '.language-item-block', badge: 'count-languages', empty: 'empty-languages' },
    { container: 'additionalItemsContainer', selector: '.additional-item-block', badge: 'count-additional', empty: 'empty-additional' },
  ];

  mappings.forEach(m => {
    const container = document.getElementById(m.container);
    const badge = document.getElementById(m.badge);
    const emptyBox = m.empty ? document.getElementById(m.empty) : null;
    if (!container) return;

    const count = container.querySelectorAll(m.selector).length;
    if (badge) badge.textContent = count;
    if (emptyBox) {
      emptyBox.classList.toggle('d-none', count > 0);
    }
  });
}

function removeItemAndSync(btn, selector) {
  const block = btn.closest(selector);
  if (block) block.remove();
  syncSectionCountsAndEmptyStates();
  triggerAutoSave();
}

function moveItemBlock(btn, selector, direction) {
  const block = btn.closest(selector);
  if (!block || !block.parentElement) return;
  const parent = block.parentElement;
  if (direction < 0 && block.previousElementSibling) {
    parent.insertBefore(block, block.previousElementSibling);
    triggerAutoSave();
  } else if (direction > 0 && block.nextElementSibling) {
    parent.insertBefore(block.nextElementSibling, block);
    triggerAutoSave();
  }
}

function duplicateItemBlock(btn, selector) {
  const block = btn.closest(selector);
  if (!block || !block.parentElement) return;
  // Sync current input values into attributes before cloning
  block.querySelectorAll('input').forEach(i => i.setAttribute('value', i.value));
  block.querySelectorAll('textarea').forEach(t => t.textContent = t.value);
  const clone = block.cloneNode(true);
  block.parentElement.insertBefore(clone, block.nextElementSibling);
  syncSectionCountsAndEmptyStates();
  triggerAutoSave();
  if (window.showToast) window.showToast('Entry duplicated.', 'info');
}

function removeSkillBadge(iconEl) {
  const badge = iconEl.closest('.badge');
  if (badge) badge.remove();
  syncSectionCountsAndEmptyStates();
  triggerAutoSave();
}

// Collect all input data from the builder form
function gatherResumeFormData() {
  const resumeId = document.getElementById('resumeIdInput')?.value;
  if (!resumeId) return null;

  const data = {
    resume_id: parseInt(resumeId),
    title: document.getElementById('resumeTitleInput')?.value || 'My Resume',
    target_job_role: document.getElementById('targetRoleInput')?.value || '',
    template_code: document.getElementById('activeTemplateSelect')?.value || 'modern_professional',
    primary_color: document.getElementById('primaryColorPicker')?.value || '#4F46E5',
    accent_color: document.getElementById('accentColorPicker')?.value || '#7C3AED',
    font_family: document.getElementById('fontFamilySelect')?.value || "'Inter', sans-serif",
    show_profile_photo: document.getElementById('showPhotoCheck')?.checked ?? true,

    personal_info: {
      full_name: document.getElementById('fullNameInput')?.value || '',
      professional_title: document.getElementById('profTitleInput')?.value || '',
      email: document.getElementById('emailInput')?.value || '',
      phone: document.getElementById('phoneInput')?.value || '',
      location: document.getElementById('locationInput')?.value || '',
      linkedin_url: document.getElementById('linkedinInput')?.value || '',
      github_url: document.getElementById('githubInput')?.value || '',
      portfolio_url: document.getElementById('portfolioInput')?.value || '',
      summary: document.getElementById('summaryTextarea')?.value || '',
      career_objective: document.getElementById('objectiveTextarea')?.value || '',
    },

    educations: [],
    experiences: [],
    internships: [],
    skills: [],
    projects: [],
    certifications: [],
    achievements: [],
    languages: [],
    additional_sections: []
  };

  // 1. Educations
  document.querySelectorAll('.education-item-block').forEach(el => {
    data.educations.push({
      degree: el.querySelector('.edu-degree')?.value || '',
      specialization: el.querySelector('.edu-specialization')?.value || '',
      institution: el.querySelector('.edu-institution')?.value || '',
      location: el.querySelector('.edu-location')?.value || '',
      start_date: el.querySelector('.edu-start')?.value || '',
      end_date: el.querySelector('.edu-end')?.value || '',
      cgpa_or_percentage: el.querySelector('.edu-cgpa')?.value || '',
    });
  });

  // 2. Experiences
  document.querySelectorAll('.experience-item-block').forEach(el => {
    data.experiences.push({
      job_title: el.querySelector('.exp-title')?.value || '',
      company: el.querySelector('.exp-company')?.value || '',
      location: el.querySelector('.exp-location')?.value || '',
      start_date: el.querySelector('.exp-start')?.value || '',
      end_date: el.querySelector('.exp-end')?.value || '',
      responsibilities: el.querySelector('.exp-responsibilities')?.value || '',
    });
  });

  // 2B. Internships
  document.querySelectorAll('.internship-item-block').forEach(el => {
    data.internships.push({
      job_title: el.querySelector('.intern-title')?.value || '',
      organization: el.querySelector('.intern-org')?.value || '',
      location: el.querySelector('.intern-location')?.value || '',
      start_date: el.querySelector('.intern-start')?.value || '',
      end_date: el.querySelector('.intern-end')?.value || '',
      description: el.querySelector('.intern-desc')?.value || '',
    });
  });

  // 3. Skills (preserving category)
  document.querySelectorAll('#skillsBadgeContainer > .badge').forEach(badge => {
    const nameInput = badge.querySelector('.skill-tag-input');
    const catInput = badge.querySelector('.skill-cat-input');
    const val = nameInput?.value.trim();
    if (val) {
      data.skills.push({
        name: val,
        category: catInput?.value || 'technical'
      });
    }
  });

  // 4. Projects
  document.querySelectorAll('.project-item-block').forEach(el => {
    data.projects.push({
      title: el.querySelector('.proj-title')?.value || '',
      technologies: el.querySelector('.proj-tech')?.value || '',
      duration: el.querySelector('.proj-duration')?.value || '',
      github_url: el.querySelector('.proj-github')?.value || '',
      description: el.querySelector('.proj-desc')?.value || '',
    });
  });

  // 5. Certifications
  document.querySelectorAll('.cert-item-block').forEach(el => {
    data.certifications.push({
      name: el.querySelector('.cert-name')?.value || '',
      issuing_organization: el.querySelector('.cert-org')?.value || '',
      issue_date: el.querySelector('.cert-date')?.value || '',
    });
  });

  // 6. Achievements
  document.querySelectorAll('.achievement-item-block').forEach(el => {
    data.achievements.push({
      title: el.querySelector('.ach-title')?.value || '',
      issuer: el.querySelector('.ach-issuer')?.value || '',
      date: el.querySelector('.ach-date')?.value || '',
      description: el.querySelector('.ach-desc')?.value || '',
    });
  });

  // 7. Languages
  document.querySelectorAll('.language-item-block').forEach(el => {
    data.languages.push({
      name: el.querySelector('.lang-name')?.value || '',
      proficiency: el.querySelector('.lang-proficiency')?.value || 'fluent',
    });
  });

  // 8. Additional Sections
  document.querySelectorAll('.additional-item-block').forEach(el => {
    data.additional_sections.push({
      section_title: el.querySelector('.add-sec-title')?.value || '',
      section_type: el.querySelector('.add-sec-type')?.value || 'custom',
      content: el.querySelector('.add-sec-content')?.value || '',
    });
  });

  return data;
}

// Trigger debounced autosave
function triggerAutoSave(skipHistory = false) {
  updateSaveStatusUI(
    '<span class="text-warning"><i class="bi bi-arrow-repeat"></i> Saving...</span>',
    '<span class="text-warning"><i class="bi bi-arrow-repeat"></i> Saving...</span>'
  );

  clearTimeout(autosaveTimer);
  autosaveTimer = setTimeout(() => {
    if (!skipHistory) pushUndoSnapshot();
    performSave(false);
  }, 800);
}

// Perform AJAX POST save
async function performSave(isManual = false) {
  const data = gatherResumeFormData();
  if (!data) return;

  const csrfToken = getCookie('csrftoken');

  try {
    const res = await fetch('/resumes/api/save/', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRFToken': csrfToken
      },
      body: JSON.stringify(data)
    });

    const result = await res.json();
    if (result.status === 'success') {
      updateSaveStatusUI(
        `<span class="text-success"><i class="bi bi-check-circle"></i> Saved at ${result.updated_at}</span>`,
        `<span class="text-success"><i class="bi bi-cloud-check"></i> Saved</span>`
      );

      const scoreBadge = document.getElementById('completionScoreBadge');
      const mobileScoreBadge = document.getElementById('mobileStrengthBadge');
      const scoreBar = document.getElementById('completionProgressBar');
      if (scoreBadge) scoreBadge.textContent = `${result.completion_percentage}%`;
      if (mobileScoreBadge) mobileScoreBadge.textContent = `${result.completion_percentage}%`;
      if (scoreBar) scoreBar.style.width = `${result.completion_percentage}%`;

      const previewContainer = document.getElementById('liveResumePreview');
      if (previewContainer && result.rendered_html) {
        previewContainer.innerHTML = result.rendered_html;
        updateA4PreviewScale();
      }
      if (isManual && window.showToast) {
        window.showToast('Resume saved cleanly!', 'success');
      }
    } else {
      updateSaveStatusUI(
        `<span class="text-danger"><i class="bi bi-exclamation-circle"></i> Save error</span>`,
        `<span class="text-danger"><i class="bi bi-exclamation-circle"></i> Error</span>`
      );
    }
  } catch (err) {
    console.error('Autosave error:', err);
    updateSaveStatusUI(
      '<span class="text-danger"><i class="bi bi-wifi-off"></i> Network error</span>',
      '<span class="text-danger">Offline</span>'
    );
  }
}

// Drawer & Collapsible AI Tools controls (< 1200px)
function toggleBuilderDrawer(forceOpen) {
  const drawer = document.getElementById('builderLeftDrawer');
  const backdrop = document.getElementById('builderDrawerBackdrop');
  if (!drawer) return;
  const shouldOpen = typeof forceOpen === 'boolean' ? forceOpen : !drawer.classList.contains('show-drawer');
  drawer.classList.toggle('show-drawer', shouldOpen);
  if (backdrop) backdrop.classList.toggle('show', shouldOpen);
  document.body.style.overflow = shouldOpen ? 'hidden' : '';
}

function toggleMobileAiPanel(forceOpen) {
  const panel = document.getElementById('mobileAiPanel');
  const btn = document.getElementById('toggleAiDrawerBtn');
  if (!panel) return;
  const isCurrentlyHidden = panel.classList.contains('d-none');
  const shouldOpen = typeof forceOpen === 'boolean' ? forceOpen : isCurrentlyHidden;
  panel.classList.toggle('d-none', !shouldOpen);
  if (btn) btn.classList.toggle('btn-primary', shouldOpen);
  if (btn) btn.classList.toggle('btn-outline-secondary', !shouldOpen);
}

// Tab navigation within the builder center pane
function showBuilderSection(secId) {
  document.querySelectorAll('.builder-section-pane').forEach(el => el.classList.add('d-none'));
  document.querySelectorAll('.builder-section-item').forEach(el => el.classList.remove('active'));

  const targetPane = document.getElementById(`section-${secId}`);
  const targetNav = document.getElementById(`nav-${secId}`);
  if (targetPane) targetPane.classList.remove('d-none');
  if (targetNav) {
    targetNav.classList.add('active');
    const secLabel = targetNav.querySelector('span')?.textContent?.trim();
    const labelEl = document.getElementById('currentSectionLabel');
    if (labelEl && secLabel) labelEl.textContent = secLabel;
  }

  // Ensure form tab is visible when selecting a section on mobile/tablet
  if (window.innerWidth < 1200) {
    switchBuilderView('form');
    toggleBuilderDrawer(false);
  }
}

// Helper: Add Experience Item
function addExperienceItem() {
  const container = document.getElementById('experienceItemsContainer');
  if (!container) return;
  const html = `
    <div class="experience-item-block border rounded-3 p-3 mb-3 bg-light position-relative">
      <div class="d-flex justify-content-end gap-1 mb-2">
        <button type="button" class="btn btn-xs btn-light border" onclick="moveItemBlock(this, '.experience-item-block', -1)" title="Move Up"><i class="bi bi-arrow-up"></i></button>
        <button type="button" class="btn btn-xs btn-light border" onclick="moveItemBlock(this, '.experience-item-block', 1)" title="Move Down"><i class="bi bi-arrow-down"></i></button>
        <button type="button" class="btn btn-xs btn-light border" onclick="duplicateItemBlock(this, '.experience-item-block')" title="Duplicate"><i class="bi bi-copy"></i></button>
        <button type="button" class="btn btn-xs btn-outline-danger" onclick="removeItemAndSync(this, '.experience-item-block')" title="Delete"><i class="bi bi-trash"></i></button>
      </div>
      <div class="row g-2 mb-2">
        <div class="col-md-6">
          <label class="form-label small fw-semibold">Job Title</label>
          <input type="text" class="form-control form-control-sm exp-title" placeholder="e.g. Senior Software Engineer" oninput="triggerAutoSave()">
        </div>
        <div class="col-md-6">
          <label class="form-label small fw-semibold">Company Name</label>
          <input type="text" class="form-control form-control-sm exp-company" placeholder="e.g. Google LLC" oninput="triggerAutoSave()">
        </div>
        <div class="col-md-4">
          <label class="form-label small fw-semibold">Location</label>
          <input type="text" class="form-control form-control-sm exp-location" placeholder="San Francisco, CA" oninput="triggerAutoSave()">
        </div>
        <div class="col-md-4">
          <label class="form-label small fw-semibold">Start Date</label>
          <input type="text" class="form-control form-control-sm exp-start" placeholder="Jan 2022" oninput="triggerAutoSave()">
        </div>
        <div class="col-md-4">
          <label class="form-label small fw-semibold">End Date</label>
          <input type="text" class="form-control form-control-sm exp-end" placeholder="Present" oninput="triggerAutoSave()">
        </div>
      </div>
      <div>
        <div class="d-flex justify-content-between align-items-center mb-1">
          <label class="form-label small fw-semibold mb-0">Key Responsibilities & Bullet Points</label>
          <button type="button" class="btn btn-link btn-sm text-purple p-0 text-decoration-none" onclick="improveBulletPointsWithAI(this)">
            <i class="bi bi-stars"></i> AI Improve
          </button>
        </div>
        <textarea class="form-control form-control-sm exp-responsibilities" rows="3" placeholder="• Architected microservices with Django and Redis...&#10;• Increased performance by 35%..." oninput="triggerAutoSave()"></textarea>
      </div>
    </div>
  `;
  container.insertAdjacentHTML('beforeend', html);
  syncSectionCountsAndEmptyStates();
  triggerAutoSave();
}

// Helper: Add Internship Item
function addInternshipItem() {
  const container = document.getElementById('internshipItemsContainer');
  if (!container) return;
  const html = `
    <div class="internship-item-block border rounded-3 p-3 mb-3 bg-light position-relative">
      <div class="d-flex justify-content-end gap-1 mb-2">
        <button type="button" class="btn btn-xs btn-light border" onclick="moveItemBlock(this, '.internship-item-block', -1)" title="Move Up"><i class="bi bi-arrow-up"></i></button>
        <button type="button" class="btn btn-xs btn-light border" onclick="moveItemBlock(this, '.internship-item-block', 1)" title="Move Down"><i class="bi bi-arrow-down"></i></button>
        <button type="button" class="btn btn-xs btn-light border" onclick="duplicateItemBlock(this, '.internship-item-block')" title="Duplicate"><i class="bi bi-copy"></i></button>
        <button type="button" class="btn btn-xs btn-outline-danger" onclick="removeItemAndSync(this, '.internship-item-block')" title="Delete"><i class="bi bi-trash"></i></button>
      </div>
      <div class="row g-2 mb-2">
        <div class="col-md-6">
          <label class="form-label small fw-semibold">Role / Internship Title</label>
          <input type="text" class="form-control form-control-sm intern-title" placeholder="e.g. Software Engineering Intern" oninput="triggerAutoSave()">
        </div>
        <div class="col-md-6">
          <label class="form-label small fw-semibold">Organization / Company</label>
          <input type="text" class="form-control form-control-sm intern-org" placeholder="e.g. Microsoft" oninput="triggerAutoSave()">
        </div>
        <div class="col-md-4">
          <label class="form-label small fw-semibold">Location</label>
          <input type="text" class="form-control form-control-sm intern-location" placeholder="Remote / Seattle" oninput="triggerAutoSave()">
        </div>
        <div class="col-md-4">
          <label class="form-label small fw-semibold">Start Date</label>
          <input type="text" class="form-control form-control-sm intern-start" placeholder="May 2024" oninput="triggerAutoSave()">
        </div>
        <div class="col-md-4">
          <label class="form-label small fw-semibold">End Date</label>
          <input type="text" class="form-control form-control-sm intern-end" placeholder="Aug 2024" oninput="triggerAutoSave()">
        </div>
      </div>
      <div>
        <label class="form-label small fw-semibold">Responsibilities & Contributions</label>
        <textarea class="form-control form-control-sm intern-desc" rows="3" placeholder="• Built automated testing pipelines and REST API endpoints..." oninput="triggerAutoSave()"></textarea>
      </div>
    </div>
  `;
  container.insertAdjacentHTML('beforeend', html);
  syncSectionCountsAndEmptyStates();
  triggerAutoSave();
}

// Helper: Add Education Item
function addEducationItem() {
  const container = document.getElementById('educationItemsContainer');
  if (!container) return;
  const html = `
    <div class="education-item-block border rounded-3 p-3 mb-3 bg-light position-relative">
      <div class="d-flex justify-content-end gap-1 mb-2">
        <button type="button" class="btn btn-xs btn-light border" onclick="moveItemBlock(this, '.education-item-block', -1)" title="Move Up"><i class="bi bi-arrow-up"></i></button>
        <button type="button" class="btn btn-xs btn-light border" onclick="moveItemBlock(this, '.education-item-block', 1)" title="Move Down"><i class="bi bi-arrow-down"></i></button>
        <button type="button" class="btn btn-xs btn-light border" onclick="duplicateItemBlock(this, '.education-item-block')" title="Duplicate"><i class="bi bi-copy"></i></button>
        <button type="button" class="btn btn-xs btn-outline-danger" onclick="removeItemAndSync(this, '.education-item-block')" title="Delete"><i class="bi bi-trash"></i></button>
      </div>
      <div class="row g-2">
        <div class="col-md-6">
          <label class="form-label small fw-semibold">Degree / Program</label>
          <input type="text" class="form-control form-control-sm edu-degree" placeholder="e.g. B.S. in Computer Science" oninput="triggerAutoSave()">
        </div>
        <div class="col-md-6">
          <label class="form-label small fw-semibold">Institution / University</label>
          <input type="text" class="form-control form-control-sm edu-institution" placeholder="e.g. Stanford University" oninput="triggerAutoSave()">
        </div>
        <div class="col-md-4">
          <label class="form-label small fw-semibold">Location</label>
          <input type="text" class="form-control form-control-sm edu-location" placeholder="City, State" oninput="triggerAutoSave()">
        </div>
        <div class="col-md-4">
          <label class="form-label small fw-semibold">Start Date</label>
          <input type="text" class="form-control form-control-sm edu-start" placeholder="2020" oninput="triggerAutoSave()">
        </div>
        <div class="col-md-4">
          <label class="form-label small fw-semibold">End Date (or 'Present')</label>
          <input type="text" class="form-control form-control-sm edu-end" placeholder="2024" oninput="triggerAutoSave()">
        </div>
      </div>
    </div>
  `;
  container.insertAdjacentHTML('beforeend', html);
  syncSectionCountsAndEmptyStates();
  triggerAutoSave();
}

// Helper: Add Project Item
function addProjectItem() {
  const container = document.getElementById('projectItemsContainer');
  if (!container) return;
  const html = `
    <div class="project-item-block border rounded-3 p-3 mb-3 bg-light position-relative">
      <div class="d-flex justify-content-end gap-1 mb-2">
        <button type="button" class="btn btn-xs btn-light border" onclick="moveItemBlock(this, '.project-item-block', -1)" title="Move Up"><i class="bi bi-arrow-up"></i></button>
        <button type="button" class="btn btn-xs btn-light border" onclick="moveItemBlock(this, '.project-item-block', 1)" title="Move Down"><i class="bi bi-arrow-down"></i></button>
        <button type="button" class="btn btn-xs btn-light border" onclick="duplicateItemBlock(this, '.project-item-block')" title="Duplicate"><i class="bi bi-copy"></i></button>
        <button type="button" class="btn btn-xs btn-outline-danger" onclick="removeItemAndSync(this, '.project-item-block')" title="Delete"><i class="bi bi-trash"></i></button>
      </div>
      <div class="row g-2 mb-2">
        <div class="col-md-6">
          <label class="form-label small fw-semibold">Project Title</label>
          <input type="text" class="form-control form-control-sm proj-title" placeholder="e.g. Distributed Task Scheduler" oninput="triggerAutoSave()">
        </div>
        <div class="col-md-6">
          <label class="form-label small fw-semibold">Tech Stack</label>
          <input type="text" class="form-control form-control-sm proj-tech" placeholder="Python, Django, Celery, Redis" oninput="triggerAutoSave()">
        </div>
      </div>
      <div>
        <label class="form-label small fw-semibold">Project Description</label>
        <textarea class="form-control form-control-sm proj-desc" rows="2" placeholder="Briefly describe what you built, key contributions and results..." oninput="triggerAutoSave()"></textarea>
      </div>
    </div>
  `;
  container.insertAdjacentHTML('beforeend', html);
  syncSectionCountsAndEmptyStates();
  triggerAutoSave();
}

// Helper: Add Certification Item
function addCertificationItem() {
  const container = document.getElementById('certItemsContainer');
  if (!container) return;
  const html = `
    <div class="cert-item-block border rounded-3 p-3 mb-3 bg-light">
      <div class="d-flex justify-content-end gap-1 mb-2">
        <button type="button" class="btn btn-xs btn-light border" onclick="moveItemBlock(this, '.cert-item-block', -1)" title="Move Up"><i class="bi bi-arrow-up"></i></button>
        <button type="button" class="btn btn-xs btn-light border" onclick="moveItemBlock(this, '.cert-item-block', 1)" title="Move Down"><i class="bi bi-arrow-down"></i></button>
        <button type="button" class="btn btn-xs btn-light border" onclick="duplicateItemBlock(this, '.cert-item-block')" title="Duplicate"><i class="bi bi-copy"></i></button>
        <button type="button" class="btn btn-xs btn-outline-danger" onclick="removeItemAndSync(this, '.cert-item-block')" title="Delete"><i class="bi bi-trash"></i></button>
      </div>
      <div class="row g-2">
        <div class="col-md-5">
          <label class="form-label small fw-semibold">Certification Name</label>
          <input type="text" class="form-control form-control-sm cert-name" placeholder="e.g. AWS Solutions Architect" oninput="triggerAutoSave()">
        </div>
        <div class="col-md-4">
          <label class="form-label small fw-semibold">Issuing Organization</label>
          <input type="text" class="form-control form-control-sm cert-org" placeholder="e.g. Amazon Web Services" oninput="triggerAutoSave()">
        </div>
        <div class="col-md-3">
          <label class="form-label small fw-semibold">Issue Date</label>
          <input type="text" class="form-control form-control-sm cert-date" placeholder="2025" oninput="triggerAutoSave()">
        </div>
      </div>
    </div>
  `;
  container.insertAdjacentHTML('beforeend', html);
  syncSectionCountsAndEmptyStates();
  triggerAutoSave();
}

// Helper: Add Achievement Item
function addAchievementItem() {
  const container = document.getElementById('achievementItemsContainer');
  if (!container) return;
  const html = `
    <div class="achievement-item-block border rounded-3 p-3 mb-3 bg-light">
      <div class="d-flex justify-content-end gap-1 mb-2">
        <button type="button" class="btn btn-xs btn-light border" onclick="moveItemBlock(this, '.achievement-item-block', -1)" title="Move Up"><i class="bi bi-arrow-up"></i></button>
        <button type="button" class="btn btn-xs btn-light border" onclick="moveItemBlock(this, '.achievement-item-block', 1)" title="Move Down"><i class="bi bi-arrow-down"></i></button>
        <button type="button" class="btn btn-xs btn-light border" onclick="duplicateItemBlock(this, '.achievement-item-block')" title="Duplicate"><i class="bi bi-copy"></i></button>
        <button type="button" class="btn btn-xs btn-outline-danger" onclick="removeItemAndSync(this, '.achievement-item-block')" title="Delete"><i class="bi bi-trash"></i></button>
      </div>
      <div class="row g-2 mb-2">
        <div class="col-md-5">
          <label class="form-label small fw-semibold">Achievement / Award Title</label>
          <input type="text" class="form-control form-control-sm ach-title" placeholder="e.g. National Hackathon Winner" oninput="triggerAutoSave()">
        </div>
        <div class="col-md-4">
          <label class="form-label small fw-semibold">Issuer / Organization</label>
          <input type="text" class="form-control form-control-sm ach-issuer" placeholder="e.g. TechCrunch" oninput="triggerAutoSave()">
        </div>
        <div class="col-md-3">
          <label class="form-label small fw-semibold">Date / Year</label>
          <input type="text" class="form-control form-control-sm ach-date" placeholder="2025" oninput="triggerAutoSave()">
        </div>
      </div>
      <div>
        <label class="form-label small fw-semibold">Impact Description (Optional)</label>
        <textarea class="form-control form-control-sm ach-desc" rows="2" placeholder="Briefly explain the recognition or outcome..." oninput="triggerAutoSave()"></textarea>
      </div>
    </div>
  `;
  container.insertAdjacentHTML('beforeend', html);
  syncSectionCountsAndEmptyStates();
  triggerAutoSave();
}

// Helper: Add Language Item
function addLanguageItem() {
  const container = document.getElementById('languageItemsContainer');
  if (!container) return;
  const html = `
    <div class="language-item-block border rounded-3 p-3 mb-3 bg-light">
      <div class="d-flex justify-content-end gap-1 mb-2">
        <button type="button" class="btn btn-xs btn-light border" onclick="moveItemBlock(this, '.language-item-block', -1)" title="Move Up"><i class="bi bi-arrow-up"></i></button>
        <button type="button" class="btn btn-xs btn-light border" onclick="moveItemBlock(this, '.language-item-block', 1)" title="Move Down"><i class="bi bi-arrow-down"></i></button>
        <button type="button" class="btn btn-xs btn-light border" onclick="duplicateItemBlock(this, '.language-item-block')" title="Duplicate"><i class="bi bi-copy"></i></button>
        <button type="button" class="btn btn-xs btn-outline-danger" onclick="removeItemAndSync(this, '.language-item-block')" title="Delete"><i class="bi bi-trash"></i></button>
      </div>
      <div class="row g-2">
        <div class="col-md-6">
          <label class="form-label small fw-semibold">Language</label>
          <input type="text" class="form-control form-control-sm lang-name" placeholder="e.g. English, German" oninput="triggerAutoSave()">
        </div>
        <div class="col-md-6">
          <label class="form-label small fw-semibold">Proficiency Level</label>
          <select class="form-select form-select-sm lang-proficiency" onchange="triggerAutoSave()">
            <option value="native">Native / Bilingual</option>
            <option value="fluent" selected>Fluent</option>
            <option value="professional">Professional Working</option>
            <option value="conversational">Conversational</option>
            <option value="basic">Basic / Elementary</option>
          </select>
        </div>
      </div>
    </div>
  `;
  container.insertAdjacentHTML('beforeend', html);
  syncSectionCountsAndEmptyStates();
  triggerAutoSave();
}

// Helper: Add Additional Section Item
function addAdditionalSectionItem() {
  const container = document.getElementById('additionalItemsContainer');
  if (!container) return;
  const html = `
    <div class="additional-item-block border rounded-3 p-3 mb-3 bg-light">
      <div class="d-flex justify-content-end gap-1 mb-2">
        <button type="button" class="btn btn-xs btn-light border" onclick="moveItemBlock(this, '.additional-item-block', -1)" title="Move Up"><i class="bi bi-arrow-up"></i></button>
        <button type="button" class="btn btn-xs btn-light border" onclick="moveItemBlock(this, '.additional-item-block', 1)" title="Move Down"><i class="bi bi-arrow-down"></i></button>
        <button type="button" class="btn btn-xs btn-light border" onclick="duplicateItemBlock(this, '.additional-item-block')" title="Duplicate"><i class="bi bi-copy"></i></button>
        <button type="button" class="btn btn-xs btn-outline-danger" onclick="removeItemAndSync(this, '.additional-item-block')" title="Delete"><i class="bi bi-trash"></i></button>
      </div>
      <div class="row g-2 mb-2">
        <div class="col-md-6">
          <label class="form-label small fw-semibold">Section Heading</label>
          <input type="text" class="form-control form-control-sm add-sec-title" placeholder="e.g. Open Source Volunteering" oninput="triggerAutoSave()">
        </div>
        <div class="col-md-6">
          <label class="form-label small fw-semibold">Section Category</label>
          <select class="form-select form-select-sm add-sec-type" onchange="triggerAutoSave()">
            <option value="publication">Publication</option>
            <option value="volunteer">Volunteer Experience</option>
            <option value="leadership">Leadership Experience</option>
            <option value="hobby">Interest / Hobby</option>
            <option value="custom" selected>Custom Section</option>
          </select>
        </div>
      </div>
      <div>
        <label class="form-label small fw-semibold">Section Details</label>
        <textarea class="form-control form-control-sm add-sec-content" rows="3" placeholder="Provide section entries or summary..." oninput="triggerAutoSave()"></textarea>
      </div>
    </div>
  `;
  container.insertAdjacentHTML('beforeend', html);
  syncSectionCountsAndEmptyStates();
  triggerAutoSave();
}

// Helper: Add Skill Tag safely without HTML injection / quote corruption
function addSkillTag(skillName = '', explicitCat = '') {
  const container = document.getElementById('skillsBadgeContainer');
  const inputField = document.getElementById('newSkillInput');
  const catSelect = document.getElementById('newSkillCategory');
  const inputVal = (skillName || inputField?.value || '').trim();
  const catVal = explicitCat || catSelect?.value || 'technical';
  const catLabel = catSelect ? (catSelect.options[catSelect.selectedIndex]?.text || 'Technical') : 'Technical';
  if (!container || !inputVal) return;

  const wrapper = document.createElement('span');
  wrapper.className = 'badge bg-light text-dark border p-2 d-inline-flex align-items-center gap-2 me-2 mb-2';

  const label = document.createElement('span');
  label.textContent = inputVal;

  const catTag = document.createElement('span');
  catTag.className = 'text-xs text-muted';
  catTag.textContent = `(${catVal === 'soft_skills' ? 'Soft Skill' : catLabel.split(' ')[0]})`;

  const hiddenName = document.createElement('input');
  hiddenName.type = 'hidden';
  hiddenName.className = 'skill-tag-input';
  hiddenName.value = inputVal;

  const hiddenCat = document.createElement('input');
  hiddenCat.type = 'hidden';
  hiddenCat.className = 'skill-cat-input';
  hiddenCat.value = catVal;

  const removeIcon = document.createElement('i');
  removeIcon.className = 'bi bi-x-circle text-danger cursor-pointer';
  removeIcon.addEventListener('click', () => removeSkillBadge(removeIcon));

  wrapper.appendChild(label);
  wrapper.appendChild(catTag);
  wrapper.appendChild(hiddenName);
  wrapper.appendChild(hiddenCat);
  wrapper.appendChild(removeIcon);
  container.appendChild(wrapper);

  if (!skillName && inputField) {
    inputField.value = '';
    inputField.focus();
  }
  syncSectionCountsAndEmptyStates();
  triggerAutoSave();
}

// AI Assistant Hook: Generate Summary
async function generateSummaryWithAI() {
  const jobRole = document.getElementById('targetRoleInput')?.value || document.getElementById('profTitleInput')?.value || 'Software Engineer';
  const btn = document.getElementById('aiSummaryBtn');
  if (btn) {
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span> Generating...';
  }

  try {
    const res = await fetch('/ai/api/generate/', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRFToken': getCookie('csrftoken')
      },
      body: JSON.stringify({
        feature_type: 'summary_generation',
        role: jobRole
      })
    });
    const json = await res.json();
    if (json.status === 'success' && json.content) {
      document.getElementById('summaryTextarea').value = json.content;
      triggerAutoSave();
      if (window.showToast) window.showToast('AI generated an updated summary! Review before keeping.', 'success');
    } else if (window.showToast) {
      window.showToast(json.message || 'Unable to generate summary.', 'danger');
    }
  } catch (err) {
    console.error('AI summary error:', err);
    if (window.showToast) window.showToast('Network error contacting AI service.', 'danger');
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = '<i class="bi bi-stars"></i> Generate with AI';
    }
  }
}

// AI Assistant Hook: Improve Bullet Points
async function improveBulletPointsWithAI(btnElement) {
  const textarea = btnElement.closest('.experience-item-block')?.querySelector('.exp-responsibilities');
  if (!textarea) return;
  const originalText = textarea.value.trim();
  if (!originalText) {
    if (window.showToast) window.showToast('Please enter rough bullet points first.', 'warning');
    return;
  }

  btnElement.disabled = true;
  btnElement.innerHTML = '<span class="spinner-border spinner-border-sm"></span> Improving...';

  try {
    const res = await fetch('/ai/api/improve/', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRFToken': getCookie('csrftoken')
      },
      body: JSON.stringify({
        content: originalText,
        tone: 'professional'
      })
    });
    const json = await res.json();
    if (json.status === 'success' && json.content) {
      textarea.value = json.content;
      triggerAutoSave();
      if (window.showToast) window.showToast('Bullet points enhanced! Please verify accuracy.', 'success');
    }
  } catch (err) {
    console.error('AI improve error:', err);
    if (window.showToast) window.showToast('Network error contacting AI service.', 'danger');
  } finally {
    btnElement.disabled = false;
    btnElement.innerHTML = '<i class="bi bi-stars"></i> AI Improve';
  }
}

document.addEventListener('DOMContentLoaded', () => {
  const activeTplSelect = document.getElementById('activeTemplateSelect');
  if (activeTplSelect) activeTplSelect.addEventListener('change', () => triggerAutoSave());

  const primaryPicker = document.getElementById('primaryColorPicker');
  if (primaryPicker) primaryPicker.addEventListener('change', () => triggerAutoSave());

  const accentPicker = document.getElementById('accentColorPicker');
  if (accentPicker) accentPicker.addEventListener('change', () => triggerAutoSave());

  const fontSelect = document.getElementById('fontFamilySelect');
  if (fontSelect) fontSelect.addEventListener('change', () => triggerAutoSave());

  if (window.innerWidth < 1200) {
    switchBuilderView('form');
  }

  // Push initial history state for Undo/Redo
  pushUndoSnapshot();
  syncSectionCountsAndEmptyStates();
  updateA4PreviewScale();
});

function updateZoomReadout(scale) {
  const readout = document.getElementById('builderZoomReadout');
  if (readout) {
    readout.textContent = `${Math.round(scale * 100)}%`;
  }
}

function applyBuilderA4Scale(scale) {
  const previewSheet = document.getElementById('liveResumePreview');
  const sizer = document.getElementById('builderA4Sizer');
  if (!previewSheet) return;
  previewSheet.style.setProperty('--resume-scale', scale.toFixed(3));
  if (sizer) {
    sizer.style.width = `${Math.round(794 * scale)}px`;
    sizer.style.height = `${Math.round(previewSheet.scrollHeight * scale)}px`;
  }
  updateZoomReadout(scale);
}

// Dynamic A4 Proportion Scaling to fit any screen from 320px to 1920px without distortion
function updateA4PreviewScale() {
  const previewSheet = document.getElementById('liveResumePreview');
  const container = document.querySelector('.preview-scroll-area');
  if (!previewSheet || !container) return;

  const a4WidthPx = 794;
  const availableWidth = container.clientWidth - 16;
  if (availableWidth > 0) {
    const scale = Math.min(1.0, Math.max(0.30, availableWidth / a4WidthPx));
    applyBuilderA4Scale(scale);
  }
}
window.addEventListener('resize', () => {
  updateA4PreviewScale();
  if (window.innerWidth >= 1200) {
    toggleBuilderDrawer(false);
    switchBuilderView('form');
  } else {
    const tabBtnPreview = document.getElementById('tabBtnPreview');
    switchBuilderView(tabBtnPreview && tabBtnPreview.classList.contains('active') ? 'preview' : 'form');
  }
});

document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    toggleBuilderDrawer(false);
  }
});

// Manual Zoom Controls in Preview Toolbar
function adjustPreviewZoom(delta) {
  const previewSheet = document.getElementById('liveResumePreview');
  if (!previewSheet) return;
  let current = parseFloat(getComputedStyle(previewSheet).getPropertyValue('--resume-scale')) || 0.50;
  let newScale = Math.min(1.20, Math.max(0.25, current + delta));
  applyBuilderA4Scale(newScale);
}

// Tablet & Mobile View Switcher (Form vs. Preview) — pure CSS classes so desktop media queries never break
function switchBuilderView(viewName) {
  const centerPane = document.querySelector('.builder-center-pane');
  const rightPane = document.querySelector('.builder-right-pane');
  const tabBtnForm = document.getElementById('tabBtnForm');
  const tabBtnPreview = document.getElementById('tabBtnPreview');
  const bottomBtn = document.getElementById('mobileBottomPreviewBtn');

  if (viewName === 'preview' && window.innerWidth < 1200) {
    if (centerPane) centerPane.classList.add('mobile-preview-hidden');
    if (rightPane) rightPane.classList.add('mobile-preview-active');
    if (tabBtnForm) tabBtnForm.classList.remove('active');
    if (tabBtnPreview) tabBtnPreview.classList.add('active');
    if (bottomBtn) bottomBtn.innerHTML = '<i class="bi bi-pencil-square"></i> Edit';
    setTimeout(updateA4PreviewScale, 50);
  } else {
    if (centerPane) centerPane.classList.remove('mobile-preview-hidden');
    if (rightPane) rightPane.classList.remove('mobile-preview-active');
    if (tabBtnForm) tabBtnForm.classList.add('active');
    if (tabBtnPreview) tabBtnPreview.classList.remove('active');
    if (bottomBtn) bottomBtn.innerHTML = '<i class="bi bi-eye"></i> Preview';
  }
}

/* ==========================================================================
   RESUME TEMPLATE SWITCHING & LIVE PREVIEW ENGINE
   - Dropdown selection with modal confirmation
   - Enforces CSRF protection and Pro plan validation
   - Atomic database persistence with zero content loss
   - Instant live preview refresh & page reload persistence
   ========================================================================== */

let pendingTemplateSwitch = null;

function showTemplateChangeAlert(message, type = 'info') {
  const alertEl = document.getElementById('templateChangeAlert');
  if (!alertEl) return;
  alertEl.className = `alert alert-${type} py-2 px-3 small rounded-3 mb-3`;
  alertEl.innerHTML = `<i class="bi bi-info-circle me-1"></i> ${message}`;
  alertEl.classList.remove('d-none');
}

function hideTemplateChangeAlert() {
  const alertEl = document.getElementById('templateChangeAlert');
  if (alertEl) alertEl.classList.add('d-none');
}

function updateTemplateSummaryUI(templateData) {
  if (!templateData) return;
  const nameLabel = document.getElementById('activeTemplateNameLabel');
  const tierBadge = document.getElementById('activeTemplateTierBadge');
  const atsBadge = document.getElementById('activeTemplateAtsBadge');
  const categoryLabel = document.getElementById('activeTemplateCategoryLabel');
  const layoutLabel = document.getElementById('activeTemplateLayoutLabel');

  if (nameLabel) nameLabel.textContent = templateData.name;
  if (categoryLabel && templateData.category) categoryLabel.textContent = templateData.category;
  if (layoutLabel && (templateData.layout_type_display || templateData.layout_type)) {
    layoutLabel.textContent = templateData.layout_type_display || templateData.layout_type;
  }

  if (tierBadge) {
    if (templateData.is_premium) {
      tierBadge.className = 'badge bg-warning text-dark';
      tierBadge.textContent = 'PRO';
    } else {
      tierBadge.className = 'badge bg-success-subtle text-success border border-success-subtle';
      tierBadge.textContent = 'FREE';
    }
  }

  if (atsBadge) {
    if (templateData.ats_optimized) {
      atsBadge.classList.remove('d-none');
    } else {
      atsBadge.classList.add('d-none');
    }
  }

  // Also sync dropdown selection if different
  const dropdown = document.getElementById('activeTemplateSelect');
  if (dropdown && templateData.code && dropdown.value !== templateData.code) {
    dropdown.value = templateData.code;
  }
}

function applySelectedTemplateFromDropdown() {
  const dropdown = document.getElementById('activeTemplateSelect');
  if (!dropdown) return;
  const selectedOption = dropdown.options[dropdown.selectedIndex];
  if (!selectedOption) return;

  const tplId = selectedOption.getAttribute('data-id');
  const tplCode = selectedOption.value;
  const tplName = selectedOption.getAttribute('data-name') || selectedOption.text;
  const isPremium = selectedOption.getAttribute('data-premium') === 'true';

  requestTemplateSwitch(tplId, tplCode, tplName, isPremium);
}

function requestTemplateSwitch(tplId, tplCode, tplName, isPremium) {
  pendingTemplateSwitch = {
    template_id: tplId ? parseInt(tplId) : null,
    template_code: tplCode,
    name: tplName,
    is_premium: isPremium
  };

  const nameEl = document.getElementById('modalTargetTemplateName');
  const tierEl = document.getElementById('modalTargetTemplateTier');
  if (nameEl) nameEl.textContent = tplName;
  if (tierEl) {
    tierEl.className = isPremium ? 'badge bg-warning text-dark' : 'badge bg-success-subtle text-success border border-success-subtle';
    tierEl.textContent = isPremium ? 'PRO' : 'FREE';
  }

  const modalEl = document.getElementById('switchTemplateConfirmModal');
  if (modalEl && typeof bootstrap !== 'undefined' && bootstrap.Modal) {
    const modal = bootstrap.Modal.getInstance(modalEl) || new bootstrap.Modal(modalEl);
    modal.show();
  } else {
    // Fallback if modal not present
    confirmTemplateSwitchAction();
  }
}

async function confirmTemplateSwitchAction() {
  if (!pendingTemplateSwitch) return;
  const resumeId = document.getElementById('resumeIdInput')?.value;
  if (!resumeId) return;

  const confirmBtn = document.getElementById('confirmSwitchTemplateBtn');
  const spinner = document.getElementById('modalSwitchSpinner');
  const icon = document.getElementById('modalSwitchIcon');
  const applyBtn = document.getElementById('applyTemplateBtn');
  const applyDropdownBtn = document.getElementById('applyTemplateDropdownBtn');

  if (confirmBtn) confirmBtn.disabled = true;
  if (spinner) spinner.classList.remove('d-none');
  if (icon) icon.classList.add('d-none');
  if (applyBtn) {
    applyBtn.disabled = true;
    applyBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span> Applying...';
  }
  if (applyDropdownBtn) applyDropdownBtn.disabled = true;

  updateSaveStatusUI(
    '<span class="text-primary"><i class="bi bi-arrow-repeat"></i> Updating template...</span>',
    '<span class="text-primary">Applying...</span>'
  );

  const csrfToken = getCookie('csrftoken');

  try {
    const res = await fetch(`/resumes/${resumeId}/switch-template/`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRFToken': csrfToken
      },
      body: JSON.stringify({
        template_id: pendingTemplateSwitch.template_id,
        template_code: pendingTemplateSwitch.template_code
      })
    });

    const result = await res.json();

    // Close modal if open
    const modalEl = document.getElementById('switchTemplateConfirmModal');
    if (modalEl && typeof bootstrap !== 'undefined' && bootstrap.Modal) {
      const modal = bootstrap.Modal.getInstance(modalEl);
      if (modal) modal.hide();
    }

    if (res.ok && (result.status === 'success' || result.success)) {
      showTemplateChangeAlert(`Template successfully changed to <strong>${result.template_name || pendingTemplateSwitch.name}</strong>. All resume content was preserved.`, 'success');
      if (result.template) {
        updateTemplateSummaryUI(result.template);
      }

      // Update live preview HTML immediately
      const previewContainer = document.getElementById('liveResumePreview');
      if (previewContainer && result.rendered_html) {
        previewContainer.innerHTML = result.rendered_html;
        updateA4PreviewScale();
      }

      updateSaveStatusUI(
        `<span class="text-success"><i class="bi bi-check-circle"></i> Template saved</span>`,
        `<span class="text-success"><i class="bi bi-cloud-check"></i> Saved</span>`
      );

      if (window.showToast) {
        window.showToast(`Switched template to '${result.template_name || pendingTemplateSwitch.name}'!`, 'success');
      }
    } else if (result.upgrade_required) {
      showTemplateChangeAlert(`<strong>Pro Template:</strong> ${result.message} <a href="/subscriptions/plans/" class="alert-link ms-1">Upgrade to Pro</a>`, 'warning');
      if (window.showToast) {
        window.showToast(result.message, 'warning');
      }
    } else {
      showTemplateChangeAlert(`Error switching template: ${result.message || 'Unable to update template.'}`, 'danger');
      if (window.showToast) {
        window.showToast(result.message || 'Error updating template', 'danger');
      }
    }
  } catch (err) {
    console.error('Template switch network error:', err);
    showTemplateChangeAlert('Network error while switching template. Please check your connection and try again.', 'danger');
  } finally {
    if (confirmBtn) confirmBtn.disabled = false;
    if (spinner) spinner.classList.add('d-none');
    if (icon) icon.classList.remove('d-none');
    if (applyBtn) {
      applyBtn.disabled = false;
      applyBtn.innerHTML = '<i class="bi bi-check2-circle me-1"></i> Apply Template';
    }
    if (applyDropdownBtn) applyDropdownBtn.disabled = false;
    pendingTemplateSwitch = null;
  }
}

// Wire template dropdown change listener
document.addEventListener('DOMContentLoaded', () => {
  const dropdown = document.getElementById('activeTemplateSelect');
  if (dropdown) {
    dropdown.addEventListener('change', () => {
      const selectedOption = dropdown.options[dropdown.selectedIndex];
      if (selectedOption) {
        const hint = document.getElementById('templateSelectHint');
        const isPremium = selectedOption.getAttribute('data-premium') === 'true';
        if (hint) {
          hint.innerHTML = `<span class="badge ${isPremium ? 'bg-warning text-dark' : 'bg-success-subtle text-success'} me-1">${isPremium ? 'PRO' : 'FREE'}</span> Click <strong>"Apply Template"</strong> to save`;
        }
      }
    });
  }
});

/* ==========================================================================
   RESUME PDF DOWNLOAD ENGINE (DESKTOP, TABLET, MOBILE)
   - Shows loading state and prevents duplicate requests
   - Fetches blob from /resumes/<id>/export/pdf/ or /resumes/<id>/download-pdf/
   - Triggers native browser download and cleans up memory
   ========================================================================== */

let isPdfGenerating = false;

async function triggerPdfDownload(btnElement, resumeId) {
  if (isPdfGenerating) return;
  if (!resumeId) {
    const hiddenId = document.getElementById('resumeIdInput')?.value;
    resumeId = hiddenId;
  }
  if (!resumeId) return;

  isPdfGenerating = true;
  const originalHtml = btnElement ? btnElement.innerHTML : null;
  if (btnElement) {
    btnElement.disabled = true;
    btnElement.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span> <span class="d-none d-sm-inline">Generating PDF...</span>';
  }

  if (window.showToast) {
    window.showToast('Preparing your A4 PDF resume...', 'info');
  }

  try {
    const res = await fetch(`/resumes/${resumeId}/download-pdf/`, {
      method: 'GET',
      headers: {
        'Accept': 'application/pdf, text/html, */*'
      }
    });

    if (!res.ok) {
      throw new Error(`PDF generation returned status ${res.status}`);
    }

    const contentType = res.headers.get('content-type') || '';
    if (!contentType.includes('application/pdf')) {
      // Server returned an error page or redirect
      const text = await res.text();
      throw new Error('Received non-PDF response from server.');
    }

    const blob = await res.blob();
    const disposition = res.headers.get('content-disposition') || '';
    let filename = 'ResumeAI_Resume.pdf';
    const match = disposition.match(/filename="?([^";]+)"?/i);
    if (match && match[1]) {
      filename = match[1].trim();
    }

    // Trigger browser download via temporary blob object URL
    const blobUrl = window.URL.createObjectURL(blob);
    const downloadAnchor = document.createElement('a');
    downloadAnchor.style.display = 'none';
    downloadAnchor.href = blobUrl;
    downloadAnchor.download = filename;
    document.body.appendChild(downloadAnchor);
    downloadAnchor.click();

    setTimeout(() => {
      document.body.removeChild(downloadAnchor);
      window.URL.revokeObjectURL(blobUrl);
    }, 2000);

    if (window.showToast) {
      window.showToast('PDF downloaded successfully!', 'success');
    }
  } catch (err) {
    console.error('PDF download error:', err);
    if (window.showToast) {
      window.showToast('Failed to download PDF. Falling back to direct link...', 'warning');
    }
    // Fallback: direct window location
    window.location.href = `/resumes/${resumeId}/export/pdf/`;
  } finally {
    isPdfGenerating = false;
    if (btnElement && originalHtml) {
      btnElement.disabled = false;
      btnElement.innerHTML = originalHtml;
    }
  }
}


