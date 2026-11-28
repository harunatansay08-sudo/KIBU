/* =====================================================================
   KİBU — main.js (vanilla JavaScript, no libraries)

   IMPORTANT: JavaScript here only improves the user experience.
   Every security decision (who can see or change what) is made by Flask
   on the server. If JavaScript is disabled, all forms still work.

   Sections:
     1. Toast notifications (flash messages)
     2. Modal windows (open / close / Escape)
     3. Confirmation dialog for dangerous actions (data-confirm)
     4. Client-side form validation (data-validate)
     5. Small helpers: auto-submit selects, role fields, chat, CV size
   ===================================================================== */
'use strict';

document.addEventListener('DOMContentLoaded', () => {
  initToasts();
  initModals();
  initConfirmForms();
  initValidation();
  initAutoSubmit();
  initRolePicker();
  initChat();
  initCharCounters();
  initCvInput();
  preventDoubleSubmit();
});

/* ---------- 1. Toasts --------------------------------------------- */
function initToasts() {
  document.querySelectorAll('.toast').forEach((toast, index) => {
    const hide = () => {
      toast.classList.remove('visible');
      setTimeout(() => toast.remove(), 250);
    };
    toast.querySelector('.toast-close')?.addEventListener('click', hide);
    setTimeout(hide, 4200 + index * 600);   // stacked toasts disappear one by one
  });
}

/** Create a toast from JavaScript, e.g. showToast('Kaydedildi', 'success') */
function showToast(text, category = 'success') {
  let stack = document.querySelector('.toast-stack');
  const toast = document.createElement('div');
  toast.className = `toast toast-${category}`;
  toast.setAttribute('role', 'status');
  const span = document.createElement('span');
  span.textContent = text;                 // textContent: never interpret as HTML
  toast.appendChild(span);
  stack.appendChild(toast);
  requestAnimationFrame(() => toast.classList.add('visible'));
  setTimeout(() => { toast.classList.remove('visible'); setTimeout(() => toast.remove(), 250); }, 3500);
}

/* ---------- 2. Modals --------------------------------------------- */
let lastFocused = null;

function openModal(modal) {
  lastFocused = document.activeElement;
  modal.hidden = false;
  document.body.classList.add('modal-open');
  const first = modal.querySelector('input, textarea, select, button');
  first?.focus();
}

function closeModal(modal) {
  modal.hidden = true;
  document.body.classList.remove('modal-open');
  lastFocused?.focus();
}

function initModals() {
  // Buttons with data-modal-open="id" open that modal.
  document.querySelectorAll('[data-modal-open]').forEach(btn => {
    btn.addEventListener('click', () => {
      const modal = document.getElementById(btn.dataset.modalOpen);
      if (modal) openModal(modal);
    });
  });
  // Close buttons, and clicking on the dark overlay itself.
  document.querySelectorAll('.modal-overlay').forEach(overlay => {
    overlay.addEventListener('click', e => {
      if (e.target === overlay || e.target.closest('[data-modal-close]')) closeModal(overlay);
    });
    if (!overlay.hidden) document.body.classList.add('modal-open');  // opened by the server (form errors)
  });
  // Escape closes the open modal.
  document.addEventListener('keydown', e => {
    if (e.key !== 'Escape') return;
    const open = document.querySelector('.modal-overlay:not([hidden])');
    if (open) closeModal(open);
  });
}

/* ---------- 3. Confirmation dialog -------------------------------- */
function initConfirmForms() {
  const dialog = document.getElementById('confirm-modal');
  if (!dialog) return;
  const text = dialog.querySelector('#confirm-text');
  const okButton = dialog.querySelector('[data-confirm-ok]');
  let pendingForm = null;

  document.querySelectorAll('form[data-confirm]').forEach(form => {
    form.addEventListener('submit', e => {
      if (form.dataset.confirmed === 'yes') return;   // user already said yes
      e.preventDefault();
      pendingForm = form;
      text.textContent = form.dataset.confirm;
      openModal(dialog);
    });
  });

  okButton.addEventListener('click', () => {
    if (!pendingForm) return;
    pendingForm.dataset.confirmed = 'yes';
    closeModal(dialog);
    pendingForm.requestSubmit();     // submit again; this time it goes through
  });
}

/* ---------- 4. Form validation ------------------------------------ */
const MESSAGES = {
  valueMissing: 'Bu alan zorunludur.',
  typeMismatch: 'Lütfen geçerli bir değer girin.',
  tooShort: el => `En az ${el.minLength} karakter girin.`,
  tooLong: el => `En fazla ${el.maxLength} karakter girebilirsiniz.`,
};

function fieldMessage(el) {
  const v = el.validity;
  if (v.valueMissing) return MESSAGES.valueMissing;
  if (v.typeMismatch) return el.type === 'email' ? 'Geçerli bir e-posta adresi girin.' : MESSAGES.typeMismatch;
  if (v.tooShort) return MESSAGES.tooShort(el);
  if (v.tooLong) return MESSAGES.tooLong(el);
  // Custom rules (the browser does not know these):
  if (el.hasAttribute('data-password') && el.value && (!/[A-Za-z]/.test(el.value) || !/\d/.test(el.value))) {
    return 'Şifre harf ve rakam içermeli.';
  }
  if (el.dataset.match) {
    const other = document.getElementById(el.dataset.match);
    if (other && el.value !== other.value) return 'Şifreler eşleşmiyor.';
  }
  if (el.hasAttribute('data-future') && el.value && new Date(el.value) <= new Date()) {
    return 'Gelecekte bir tarih seçin.';
  }
  return '';
}

function showFieldError(el, message) {
  const group = el.closest('.formgroup') || el.parentElement;
  let box = group.querySelector('.error-text.js');
  if (!message) {
    el.classList.remove('invalid');
    el.removeAttribute('aria-invalid');
    box?.remove();
    return;
  }
  el.classList.add('invalid');
  el.setAttribute('aria-invalid', 'true');
  if (!box) {
    group.querySelector('.error-text')?.remove();   // replace the server message
    box = document.createElement('div');
    box.className = 'error-text js';
    group.appendChild(box);
  }
  box.textContent = message;
}

function validateField(el) {
  if (el.closest('[hidden]') || el.disabled || el.type === 'hidden') return true;
  const message = fieldMessage(el);
  showFieldError(el, message);
  return !message;
}

function initValidation() {
  document.querySelectorAll('form[data-validate]').forEach(form => {
    const fields = form.querySelectorAll('input, textarea, select');
    fields.forEach(el => {
      el.addEventListener('blur', () => validateField(el));
      el.addEventListener('input', () => { if (el.classList.contains('invalid')) validateField(el); });
    });
    form.addEventListener('submit', e => {
      let firstInvalid = null;
      fields.forEach(el => { if (!validateField(el) && !firstInvalid) firstInvalid = el; });
      if (firstInvalid) {
        e.preventDefault();
        e.stopImmediatePropagation();      // do not run the double-submit guard
        firstInvalid.focus();
        showToast('Lütfen formdaki hataları düzeltin.', 'error');
      }
    });
  });
}

/* ---------- 5. Helpers -------------------------------------------- */

// <select data-autosubmit>: submit the surrounding form when the value changes.
function initAutoSubmit() {
  document.querySelectorAll('select[data-autosubmit]').forEach(select => {
    select.addEventListener('change', () => select.form.requestSubmit());
  });
}

// Register page: show "Ad soyad" for seekers, "Şirket adı" for employers.
function initRolePicker() {
  const radios = document.querySelectorAll('input[name="role"]');
  if (!radios.length) return;
  const update = () => {
    const role = document.querySelector('input[name="role"]:checked')?.value || 'seeker';
    document.querySelectorAll('[data-role-field]').forEach(group => {
      const active = group.dataset.roleField === role;
      group.hidden = !active;
      const input = group.querySelector('input');
      input.required = active;
    });
  };
  radios.forEach(r => r.addEventListener('change', update));
  update();
}

// Messages page: scroll to the newest message; Enter sends, Shift+Enter = new line.
function initChat() {
  const body = document.getElementById('chat-body');
  if (body) body.scrollTop = body.scrollHeight;

  const form = document.querySelector('form[data-chat-form]');
  if (!form) return;
  const textarea = form.querySelector('textarea');
  const autoGrow = () => { textarea.style.height = 'auto'; textarea.style.height = textarea.scrollHeight + 'px'; };
  textarea.addEventListener('input', autoGrow);
  textarea.addEventListener('keydown', e => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      if (textarea.value.trim()) form.requestSubmit();
    }
  });
  form.addEventListener('submit', e => {
    if (!textarea.value.trim()) { e.preventDefault(); textarea.focus(); }
  });
  if (window.matchMedia('(min-width: 741px)').matches) textarea.focus();
}

// Live "120 / 1000" counter under textareas that have a maxlength.
function initCharCounters() {
  document.querySelectorAll('.formgroup textarea[maxlength]').forEach(area => {
    const counter = document.createElement('div');
    counter.className = 'char-count';
    const update = () => { counter.textContent = `${area.value.length} / ${area.maxLength}`; };
    area.after(counter);
    area.addEventListener('input', update);
    update();
  });
}

// CV upload: warn about wrong type / size before uploading (server checks again).
function initCvInput() {
  const input = document.querySelector('input[type="file"][data-max-bytes]');
  if (!input) return;
  input.addEventListener('change', () => {
    const file = input.files[0];
    if (!file) return;
    if (!file.name.toLowerCase().endsWith('.pdf')) {
      showToast('Yalnızca PDF dosyası seçebilirsiniz.', 'error');
      input.value = '';
    } else if (file.size > Number(input.dataset.maxBytes)) {
      showToast('Dosya 2 MB sınırını aşıyor.', 'error');
      input.value = '';
    }
  });
}

// Disable the submit button after the first click (avoids duplicate requests).
function preventDoubleSubmit() {
  document.querySelectorAll('form[method="post"]').forEach(form => {
    form.addEventListener('submit', e => {
      if (e.defaultPrevented) return;
      const button = form.querySelector('button[type="submit"]');
      if (!button) return;
      setTimeout(() => { button.disabled = true; }, 0);   // after the browser collects form data
    });
  });
}
