/* ═══════════════════════════════════════════════════════════════
   EXAMIFY — Core JavaScript
   Handles: theme, sidebar, CSRF, toasts, utilities
   ═══════════════════════════════════════════════════════════════ */

// ─── CSRF ─────────────────────────────────────────────────────────────────────
function getCookie(name) {
  const value = `; ${document.cookie}`;
  const parts = value.split(`; ${name}=`);
  if (parts.length === 2) return parts.pop().split(';').shift();
  return '';
}

// ─── THEME ────────────────────────────────────────────────────────────────────
(function initTheme() {
  const saved = localStorage.getItem('examify-theme') || 'light';
  document.documentElement.setAttribute('data-theme', saved);
  updateThemeIcon(saved);
})();

function toggleTheme() {
  const current = document.documentElement.getAttribute('data-theme');
  const next = current === 'dark' ? 'light' : 'dark';
  document.documentElement.setAttribute('data-theme', next);
  localStorage.setItem('examify-theme', next);
  updateThemeIcon(next);
}

function updateThemeIcon(theme) {
  const icon = document.getElementById('theme-icon');
  if (!icon) return;
  icon.className = theme === 'dark' ? 'bi bi-sun-fill' : 'bi bi-moon-fill';
}

// ─── SIDEBAR ──────────────────────────────────────────────────────────────────
function toggleSidebar() {
  const layout = document.querySelector('.examify-layout');
  const sidebar = document.getElementById('sidebar');
  if (window.innerWidth <= 768) {
    sidebar?.classList.toggle('open');
  } else if (layout) {
    layout.classList.toggle('sidebar-collapsed');
    localStorage.setItem('examify-sidebar-collapsed', layout.classList.contains('sidebar-collapsed') ? '1' : '0');
  }
}

// Restore desktop sidebar state
document.addEventListener('DOMContentLoaded', () => {
  if (window.innerWidth > 768 && localStorage.getItem('examify-sidebar-collapsed') === '1') {
    document.querySelector('.examify-layout')?.classList.add('sidebar-collapsed');
  }
});

// Close sidebar on outside click (mobile)
document.addEventListener('click', (e) => {
  const sidebar = document.getElementById('sidebar');
  const toggle  = document.querySelector('.sidebar-toggle');
  if (sidebar && !sidebar.contains(e.target) && toggle && !toggle.contains(e.target)) {
    sidebar.classList.remove('open');
  }
});

// ─── TOAST NOTIFICATIONS ──────────────────────────────────────────────────────
function showToast(message, type = 'success', duration = 3500) {
  const colors = {
    success: 'rgba(16,185,129,0.95)',
    danger:  'rgba(239,68,68,0.95)',
    warning: 'rgba(245,158,11,0.95)',
    info:    'rgba(6,182,212,0.95)',
  };
  const icons = {
    success: 'check-circle-fill',
    danger:  'exclamation-circle-fill',
    warning: 'exclamation-triangle-fill',
    info:    'info-circle-fill',
  };

  const toast = document.createElement('div');
  toast.className = 'proctor-warning-toast';
  toast.style.background = colors[type] || colors.info;
  toast.innerHTML = `<i class="bi bi-${icons[type] || 'info-circle-fill'} me-2"></i>${message}`;
  document.body.appendChild(toast);

  requestAnimationFrame(() => toast.classList.add('show'));

  setTimeout(() => {
    toast.classList.remove('show');
    setTimeout(() => toast.remove(), 400);
  }, duration);
}

// ─── AUTO-DISMISS ALERTS ──────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.alert.alert-success, .alert.alert-info').forEach(alert => {
    setTimeout(() => {
      const bsAlert = bootstrap.Alert.getOrCreateInstance(alert);
      bsAlert?.close();
    }, 4000);
  });

  // Animate stat values while preserving suffixes like '%'
  document.querySelectorAll('.stat-value').forEach(el => {
    const raw = el.textContent.trim();
    const suffix = el.dataset.suffix || (raw.endsWith('%') ? '%' : '');
    const target = parseInt(raw, 10);
    if (isNaN(target) || target === 0) return;
    let current = 0;
    const step = Math.max(1, Math.ceil(target / 40));
    const timer = setInterval(() => {
      current = Math.min(current + step, target);
      el.textContent = current + suffix;
      if (current >= target) clearInterval(timer);
    }, 30);
  });
});

// ─── PROGRESS RING ANIMATION ──────────────────────────────────────────────────
function animateRing(svgCircle, targetPercent) {
  const circumference = 2 * Math.PI * 68;  // r=68
  const offset = circumference - (targetPercent / 100) * circumference;
  svgCircle.style.transition = 'stroke-dashoffset 1.2s cubic-bezier(0.4,0,0.2,1)';
  svgCircle.style.strokeDasharray = circumference;
  svgCircle.style.strokeDashoffset = circumference;
  setTimeout(() => { svgCircle.style.strokeDashoffset = offset; }, 100);
}

document.addEventListener('DOMContentLoaded', () => {
  const ring = document.querySelector('.result-score-ring circle:last-child');
  if (ring) {
    const pct = parseFloat(ring.closest('.result-score-ring')
      ?.querySelector('.score-percentage')?.textContent) || 0;
    animateRing(ring, pct);
  }
});

// ─── CONFIRM DIALOG (nicer than browser default) ─────────────────────────────
function examifyConfirm(message, onConfirm) {
  const modal = document.createElement('div');
  modal.innerHTML = `
    <div class="modal fade" tabindex="-1">
      <div class="modal-dialog modal-sm modal-dialog-centered">
        <div class="modal-content" style="background:var(--bg-surface);border-color:var(--border);">
          <div class="modal-body text-center py-4 px-4">
            <div style="font-size:2.5rem;margin-bottom:12px;">⚠️</div>
            <p style="font-weight:600;color:var(--text-primary);margin-bottom:20px;">${message}</p>
            <div class="d-flex gap-2 justify-content-center">
              <button class="btn btn-outline-secondary btn-sm px-4" id="cancelBtn">Cancel</button>
              <button class="btn btn-danger btn-sm px-4" id="confirmBtn">Confirm</button>
            </div>
          </div>
        </div>
      </div>
    </div>`;
  document.body.appendChild(modal);
  const bsModal = new bootstrap.Modal(modal.querySelector('.modal'));
  bsModal.show();
  modal.querySelector('#cancelBtn').onclick = () => bsModal.hide();
  modal.querySelector('#confirmBtn').onclick = () => { bsModal.hide(); onConfirm(); };
  modal.querySelector('.modal').addEventListener('hidden.bs.modal', () => modal.remove());
}

// ─── LOADING BUTTON HELPER ────────────────────────────────────────────────────
function setButtonLoading(btn, isLoading, originalText) {
  if (isLoading) {
    btn.disabled = true;
    btn.dataset.originalText = btn.innerHTML;
    btn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>Loading…`;
  } else {
    btn.disabled = false;
    btn.innerHTML = originalText || btn.dataset.originalText || btn.innerHTML;
  }
}

// ─── FORM VALIDATION HELPER ───────────────────────────────────────────────────
function validateForm(formEl) {
  let valid = true;
  formEl.querySelectorAll('[required]').forEach(field => {
    if (!field.value.trim()) {
      field.classList.add('is-invalid');
      valid = false;
    } else {
      field.classList.remove('is-invalid');
    }
  });
  return valid;
}

// ─── AJAX WITH CSRF ───────────────────────────────────────────────────────────
async function apiPost(url, data = {}) {
  const response = await fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRFToken': getCookie('csrftoken'),
      'X-Requested-With': 'XMLHttpRequest',
    },
    body: JSON.stringify(data),
  });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

// ─── KEYBOARD SHORTCUT: SIDEBAR TOGGLE ───────────────────────────────────────
document.addEventListener('keydown', (e) => {
  if (e.key === '\\' && (e.ctrlKey || e.metaKey)) {
    toggleSidebar();
    e.preventDefault();
  }
});
