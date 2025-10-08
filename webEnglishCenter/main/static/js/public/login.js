(function () {
  const $ = (sel, root = document) => root.querySelector(sel);
  const $all = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  function bindPasswordToggle(root = document) {
    const btn = $('#passwordToggle', root);
    const input = $('#password', root);
    if (!btn || !input) return;

    btn.addEventListener('click', () => {
      const isPwd = input.getAttribute('type') === 'password';
      input.setAttribute('type', isPwd ? 'text' : 'password');
      const icon = btn.querySelector('i');
      if (icon) {
        icon.classList.toggle('fa-eye');
        icon.classList.toggle('fa-eye-slash');
      }
      input.focus();
    });
  }

  function bindFloatingLabels(root = document) {
    $all('.form-control', root).forEach((input) => {
      const parent = input.closest('.input-group') || input.parentElement;

      const sync = () => {
        if (!parent) return;
        if (input === document.activeElement || input.value) {
          parent.classList.add('focused', 'has-value');
        } else {
          parent.classList.remove('focused', 'has-value');
        }
      };

      input.addEventListener('focus', () => parent && parent.classList.add('focused'));
      input.addEventListener('blur', sync);
      input.addEventListener('input', sync);

      sync();
    });
  }

  function animateFormGroups(root = document) {
    $all('.form-group', root).forEach((group, idx) => {
      group.style.animationDelay = `${idx * 0.1}s`;
      group.classList.add('animate-in');
    });
  }

  function showError(message, root = document) {
    const existing = $('.alert-error', root);
    if (existing) existing.remove();

    const btn = $('#loginButton', root);
    if (!btn) return;

    const alertDiv = document.createElement('div');
    alertDiv.className = 'alert alert-error';
    alertDiv.innerHTML = `
      <i class="fas fa-exclamation-circle"></i>
      <span>${message}</span>
    `;
    btn.parentNode.insertBefore(alertDiv, btn);

    setTimeout(() => alertDiv.remove(), 5000);
  }

  function setLoadingState(form, isLoading) {
    const btn = form ? form.querySelector('#loginButton') : null;
    if (!btn) return;
    if (isLoading) {
      btn.classList.add('loading');
      btn.disabled = true;
      btn.setAttribute('aria-busy', 'true');
    } else {
      btn.classList.remove('loading');
      btn.disabled = false;
      btn.removeAttribute('aria-busy');
    }
  }

  function clientValidate(form) {
    const username = form.querySelector('#username');
    const password = form.querySelector('#password');
    const ok = !!(username && username.value.trim() && password && password.value.trim());
    if (!ok) {
      showError('Vui long dien day du thong tin dang nhap', form);
    }
    return ok;
  }

  function bindForm(root = document) {
    const form = $('#loginForm', root);
    if (!form) return;

    form.addEventListener('submit', (event) => {
      if (!clientValidate(form)) {
        event.preventDefault();
        return;
      }
      setLoadingState(form, true);
    });

    bindPasswordToggle(root);
    bindFloatingLabels(root);
    animateFormGroups(root);
  }

  document.addEventListener('DOMContentLoaded', () => {
    bindForm(document);
  });

  document.addEventListener('htmx:beforeRequest', (event) => {
    const target = event.target;
    if (target && target.id === 'loginForm') {
      if (!clientValidate(target)) {
        event.preventDefault();
        return;
      }
      setLoadingState(target, true);
    }
  });

  document.addEventListener('htmx:afterSwap', (event) => {
    const target = event.detail && event.detail.target;
    if (target && target.id === 'loginCard') {
      bindForm(target);
    }
  });

  document.addEventListener('htmx:afterRequest', (event) => {
    const target = event.target;
    if (target && target.id === 'loginForm') {
      setLoadingState(target, false);
    }
  });
})();
