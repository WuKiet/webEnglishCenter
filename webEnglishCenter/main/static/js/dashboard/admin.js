(function () {
  const ADMIN_THEME_KEY = 'admin-theme';
  let clockIntervalId = null;
  let systemThemeListenerAttached = false;
  let scrollObserver = null;

  const getStoredAdminTheme = () => {
    try {
      return localStorage.getItem(ADMIN_THEME_KEY);
    } catch (error) {
      return null;
    }
  };

  const updateThemeToggleUI = (theme) => {
    const toggle = document.getElementById('adminThemeToggle');
    if (!toggle) {
      return;
    }
    toggle.dataset.themePreference = theme;
    const icon = toggle.querySelector('i');
    const label = toggle.querySelector('.admin-theme-toggle__label');
    if (theme === 'dark') {
      if (icon) {
        icon.classList.remove('fa-moon');
        icon.classList.add('fa-sun');
      }
      if (label) {
        label.textContent = 'Sáng';
      }
    } else {
      if (icon) {
        icon.classList.remove('fa-sun');
        icon.classList.add('fa-moon');
      }
      if (label) {
        label.textContent = 'Tối';
      }
    }
  };

  const applyAdminTheme = (theme, persist = true) => {
    const normalized = theme === 'dark' ? 'dark' : 'light';
    document.documentElement.dataset.adminTheme = normalized;
    document.documentElement.setAttribute('data-admin-theme', normalized);
    document.documentElement.setAttribute('data-bs-theme', normalized === 'dark' ? 'dark' : 'light');
    if (document.body) {
      document.body.setAttribute('data-admin-theme', normalized);
    }
    if (persist) {
      try {
        localStorage.setItem(ADMIN_THEME_KEY, normalized);
      } catch (error) {
        // ignore storage errors
      }
    }
    updateThemeToggleUI(normalized);
  };

  const handleSystemThemeChange = (event) => {
    const stored = getStoredAdminTheme();
    if (stored) {
      return;
    }
    applyAdminTheme(event.matches ? 'dark' : 'light', false);
  };

  const initThemeToggle = () => {
    const toggle = document.getElementById('adminThemeToggle');
    const prefersDark =
      typeof window.matchMedia === 'function' && window.matchMedia('(prefers-color-scheme: dark)').matches;
    const stored = getStoredAdminTheme();
    const initialTheme = stored || (prefersDark ? 'dark' : 'light');
    applyAdminTheme(initialTheme, Boolean(stored));
    if (!toggle) {
      return;
    }
    if (toggle.dataset.initialized === 'true') {
      updateThemeToggleUI(document.documentElement.dataset.adminTheme || initialTheme);
      return;
    }
    toggle.dataset.initialized = 'true';
    updateThemeToggleUI(document.documentElement.dataset.adminTheme || initialTheme);
    toggle.addEventListener('click', () => {
      const nextTheme = document.documentElement.dataset.adminTheme === 'dark' ? 'light' : 'dark';
      applyAdminTheme(nextTheme);
    });
    if (!systemThemeListenerAttached && typeof window.matchMedia === 'function') {
      const mediaQuery = window.matchMedia('(prefers-color-scheme: dark)');
      if (typeof mediaQuery.addEventListener === 'function') {
        mediaQuery.addEventListener('change', handleSystemThemeChange);
      } else if (typeof mediaQuery.addListener === 'function') {
        mediaQuery.addListener(handleSystemThemeChange);
      }
      systemThemeListenerAttached = true;
    }
  };

  const formatClock = () => {
    const now = new Date();
    return now.toLocaleTimeString('vi-VN', {
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  const initLiveClock = () => {
    const clock = document.getElementById('adminLiveClock');
    if (!clock) {
      if (clockIntervalId) {
        clearInterval(clockIntervalId);
        clockIntervalId = null;
      }
      return;
    }
    clock.textContent = formatClock();
    clock.title = new Date().toLocaleString('vi-VN');
    if (clockIntervalId) {
      clearInterval(clockIntervalId);
    }
    clockIntervalId = window.setInterval(() => {
      clock.textContent = formatClock();
      clock.title = new Date().toLocaleString('vi-VN');
    }, 30000);
  };

  const initScrollAnimations = () => {
    document
      .querySelectorAll('.admin-card:not([data-admin-animate])')
      .forEach((card) => card.setAttribute('data-admin-animate', 'card'));
    document
      .querySelectorAll('.admin-summary-card:not([data-admin-animate])')
      .forEach((item) => item.setAttribute('data-admin-animate', 'summary'));

    const animateElements = Array.from(document.querySelectorAll('[data-admin-animate]'));
    if (!animateElements.length) {
      return;
    }

    const prefersReducedMotion =
      typeof window.matchMedia === 'function' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    if (prefersReducedMotion || !('IntersectionObserver' in window)) {
      animateElements.forEach((element) => element.classList.add('is-visible'));
      return;
    }

    if (scrollObserver) {
      scrollObserver.disconnect();
    }

    let index = 0;
    scrollObserver = new IntersectionObserver(
      (entries, observer) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add('is-visible');
            entry.target.style.removeProperty('--admin-animate-delay');
            observer.unobserve(entry.target);
          }
        });
      },
      {
        rootMargin: '0px 0px -12%',
        threshold: 0.12,
      }
    );

    animateElements.forEach((element) => {
      if (element.classList.contains('is-visible')) {
        return;
      }
      element.style.setProperty('--admin-animate-delay', `${Math.min(index * 70, 420)}ms`);
      index += 1;
      scrollObserver.observe(element);
    });
  };

  const sanitizeCurrencyValue = (value) => String(value ?? '').replace(/[^\d]/g, '');

  const formatCurrencyValue = (digits) => {
    if (!digits) {
      return '';
    }
    const parsed = Number.parseInt(digits, 10);
    if (Number.isNaN(parsed)) {
      return '';
    }
    return parsed.toLocaleString('vi-VN');
  };

  const enhanceCurrencyInput = (input) => {
    if (input.dataset.currencyEnhanced === 'true') {
      return;
    }
    input.dataset.currencyEnhanced = 'true';

    const applyFormattedDisplay = () => {
      const digits = sanitizeCurrencyValue(input.value);
      input.value = formatCurrencyValue(digits);
      input.dataset.lastRawValue = digits;
    };

    const stripFormatting = () => {
      input.value = sanitizeCurrencyValue(input.value);
    };

    input.addEventListener('focus', stripFormatting);
    input.addEventListener('blur', applyFormattedDisplay);
    input.addEventListener('input', () => {
      const rawDigits = sanitizeCurrencyValue(input.value);
      input.value = rawDigits;
      input.dataset.lastRawValue = rawDigits;
    });

    applyFormattedDisplay();
  };

  const sanitizePhoneValue = (value) => String(value ?? '').replace(/[^\d+]/g, '');

  const normalizePhoneDigits = (value) => {
    let digits = String(value ?? '').replace(/[^\d]/g, '');
    if (digits.startsWith('84') && digits.length === 11) {
      digits = `0${digits.slice(2)}`;
    }
    if (digits.startsWith('+84') && digits.length === 13) {
      digits = `0${digits.slice(3)}`;
    }
    return digits;
  };

  const formatPhoneValue = (digits) => {
    if (!digits) {
      return '';
    }
    const normalized = normalizePhoneDigits(digits);
    if (normalized.length === 10) {
      return normalized.replace(/(\d{3})(\d{3})(\d{4})/, '$1 $2 $3');
    }
    if (normalized.length === 11) {
      return normalized.replace(/(\d{4})(\d{3})(\d{4})/, '$1 $2 $3');
    }
    return normalized;
  };

  const enhancePhoneInput = (input) => {
    if (input.dataset.phoneEnhanced === 'true') {
      return;
    }
    input.dataset.phoneEnhanced = 'true';

    const formatForDisplay = () => {
      input.value = formatPhoneValue(input.value);
    };

    input.addEventListener('focus', () => {
      input.value = normalizePhoneDigits(input.value);
    });
    input.addEventListener('blur', formatForDisplay);
    input.addEventListener('input', () => {
      input.value = normalizePhoneDigits(input.value);
    });

    formatForDisplay();
  };

  const initFlatpickrInputs = (root = document) => {
    if (typeof window.flatpickr !== 'function') {
      return;
    }
    const locale = window.flatpickr.l10ns?.vn || window.flatpickr.l10ns?.default;
    root.querySelectorAll('.flatpickr:not([data-flatpickr-attached])').forEach((element) => {
      element.dataset.flatpickrAttached = 'true';
      window.flatpickr(element, {
        dateFormat: 'd/m/Y',
        locale,
        allowInput: true,
        clickOpens: true,
        disableMobile: true,
      });
    });
  };

  const initCurrencyInputs = (root = document) => {
    root.querySelectorAll('.currency-input').forEach((input) => enhanceCurrencyInput(input));
  };

  const initPhoneInputs = (root = document) => {
    root.querySelectorAll('.phone-input').forEach((input) => enhancePhoneInput(input));
  };

  const initFormEnhancements = (root = document) => {
    initCurrencyInputs(root);
    initPhoneInputs(root);
    initFlatpickrInputs(root);
  };

  const sanitizeFormBeforeSubmit = (form) => {
    form.querySelectorAll('.currency-input').forEach((input) => {
      input.value = sanitizeCurrencyValue(input.value);
    });
    form.querySelectorAll('.phone-input').forEach((input) => {
      input.value = normalizePhoneDigits(input.value);
    });
  };

  const getNavButton = (section) =>
    document.querySelector('.admin-nav-button[data-section="' + section + '"]');

  const setActiveNav = (section) => {
    document.querySelectorAll('.admin-nav-button').forEach((button) => {
      button.classList.toggle('active', button.dataset.section === section);
    });
  };

  const updateSectionMeta = (section, source) => {
    if (!section) {
      return;
    }
    document.body.dataset.adminSection = section;
    const headerTitle = document.getElementById('admin-section-title');
    const headerBadge = document.getElementById('admin-section-badge');
    const navButton = source || getNavButton(section);
    const title = navButton && navButton.dataset ? navButton.dataset.title : undefined;
    const badge = navButton && navButton.dataset ? navButton.dataset.badge : undefined;
    if (headerTitle && title) {
      headerTitle.textContent = title;
    }
    if (headerBadge && badge) {
      headerBadge.textContent = badge;
    }
  };

  const renderMonthlyChart = () => {
    if (typeof Chart === 'undefined') {
      return;
    }
    const dataScript = document.getElementById('monthly-registration-data');
    const canvas = document.getElementById('students-per-month-chart');
    if (!dataScript || !canvas) {
      return;
    }
    if (!canvas.dataset.fixedHeight) {
      canvas.style.height = '320px';
      canvas.style.maxHeight = '360px';
      canvas.dataset.fixedHeight = 'true';
    }
    const chartData = JSON.parse(dataScript.textContent);
    const existing = Chart.getChart(canvas);
    if (existing) {
      existing.destroy();
    }
    const ctx = canvas.getContext('2d');
    const gradient = ctx.createLinearGradient(0, 0, 0, canvas.offsetHeight || 320);
    gradient.addColorStop(0, 'rgba(43, 89, 255, 0.35)');
    gradient.addColorStop(1, 'rgba(43, 89, 255, 0.05)');

    new Chart(ctx, {
      type: 'line',
      data: {
        labels: chartData.labels,
        datasets: [
          {
            label: 'Học viên mới',
            data: chartData.counts,
            borderColor: '#2b59ff',
            backgroundColor: gradient,
            borderWidth: 3,
            tension: 0.35,
            fill: 'origin',
            pointRadius: 4,
            pointHoverRadius: 6,
            pointBackgroundColor: '#2b59ff',
            pointBorderWidth: 0,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: {
          duration: 600,
          easing: 'easeOutQuart',
        },
        scales: {
          y: {
            beginAtZero: true,
            grid: {
              color: 'rgba(15, 23, 42, 0.07)',
              drawBorder: false,
            },
            ticks: {
              precision: 0,
              color: 'rgba(31, 42, 68, 0.7)',
            },
          },
          x: {
            grid: {
              display: false,
            },
            ticks: {
              maxRotation: 0,
              color: 'rgba(31, 42, 68, 0.7)',
            },
          },
        },
        interaction: {
          intersect: false,
          mode: 'index',
        },
        plugins: {
          legend: {
            display: false,
          },
          tooltip: {
            backgroundColor: '#0f172a',
            titleColor: '#ffffff',
            bodyColor: '#f8fafc',
            displayColors: false,
            padding: 12,
            callbacks: {
              label: (context) => `${context.parsed.y} học viên mới`,
            },
          },
        },
      },
    });
  };

  const renderScheduleCalendar = () => {
    if (typeof FullCalendar === 'undefined') {
      return;
    }
    const dataScript = document.getElementById('schedule-events-data');
    const calendarElement = document.getElementById('admin-schedule-calendar');
    if (!dataScript || !calendarElement) {
      return;
    }
    const events = JSON.parse(dataScript.textContent || '[]');
    if (calendarElement._calendar) {
      calendarElement._calendar.destroy();
    }
    const calendar = new FullCalendar.Calendar(calendarElement, {
      initialView: 'dayGridMonth',
      height: '100%',
      events,
      headerToolbar: {
        left: 'prev,next today',
        center: 'title',
        right: 'dayGridMonth,timeGridWeek,timeGridDay',
      },
    });
    calendar.render();
    calendarElement._calendar = calendar;
  };

  const getAdminModalInstance = () => {
    const modalElement = document.getElementById('adminModal');
    if (!modalElement || typeof bootstrap === 'undefined') {
      return null;
    }
    return bootstrap.Modal.getOrCreateInstance(modalElement);
  };

  const clearAdminModalContent = () => {
    const content = document.getElementById('admin-modal-content');
    if (content) {
      content.innerHTML = '';
    }
  };

  const initSidebarToggle = () => {
    const toggleButton = document.getElementById('sidebarToggle');
    if (!toggleButton) {
      return;
    }
    toggleButton.addEventListener('click', () => {
      document.body.classList.toggle('sidebar-collapsed');
    });
  };

  const initDashboardWidgets = () => {
    renderMonthlyChart();
    renderScheduleCalendar();
  };

  const updateDayCheckboxState = (checkbox) => {
    const label = checkbox.closest('label');
    if (!label) {
      return;
    }
    label.classList.toggle('is-checked', checkbox.checked);
  };

  const initDaysOfWeekControls = (root = document) => {
    const checkboxes = root.querySelectorAll('.days-of-week-options input[type="checkbox"]');
    checkboxes.forEach((checkbox) => {
      updateDayCheckboxState(checkbox);
      checkbox.addEventListener('change', () => updateDayCheckboxState(checkbox));
    });
  };

  const studentPanelPlaceholderHTML = () => `
    <div id="student-form-panel" class="admin-form-panel">
      <div class="admin-form-placeholder">
        <div class="admin-form-placeholder-icon">
          <i class="fas fa-clipboard-user"></i>
        </div>
        <div>
          <strong>Bắt đầu quản lý học viên</strong>
          <p class="text-muted mb-0">Chọn “Thêm học viên” hoặc biểu tượng chỉnh sửa trong danh sách để mở biểu mẫu chi tiết.</p>
        </div>
      </div>
    </div>
  `;

  const resetStudentPanel = () => {
    const panel = document.getElementById('student-form-panel');
    if (!panel) {
      return;
    }
    panel.outerHTML = studentPanelPlaceholderHTML();
  };

  document.body.addEventListener('submit', (event) => {
    const form = event.target.closest ? event.target.closest('form') : event.target;
    if (!form || !form.classList || !form.classList.contains('admin-entity-form')) {
      return;
    }
    sanitizeFormBeforeSubmit(form);
  });

  document.addEventListener('DOMContentLoaded', () => {
    const initialSection = document.body.dataset.adminSection || 'overview';
    setActiveNav(initialSection);
    updateSectionMeta(initialSection, getNavButton(initialSection));
    initSidebarToggle();
    initThemeToggle();
    initLiveClock();
    initDashboardWidgets();
    initScrollAnimations();
    initDaysOfWeekControls();
    initFormEnhancements();
  });

  document.body.addEventListener('htmx:beforeRequest', (event) => {
    const triggerElement = event.detail && event.detail.triggeringEvent ? event.detail.triggeringEvent.target : null;
    const navButton = triggerElement && triggerElement.closest ? triggerElement.closest('.admin-nav-button') : null;
    const section =
      (navButton && navButton.dataset ? navButton.dataset.section : null) ||
      (event.detail && event.detail.requestConfig && event.detail.requestConfig.parameters
        ? event.detail.requestConfig.parameters.section
        : null);
    if (section) {
      setActiveNav(section);
      updateSectionMeta(section, navButton);
    }
  });

  document.body.addEventListener('htmx:afterSwap', (event) => {
    if (event.target && event.target.id === 'admin-modal-content') {
      const modal = getAdminModalInstance();
      if (modal) {
        modal.show();
      }
      return;
    }
    if (event.target && event.target.id === 'admin-content') {
      const section =
        (event.detail && event.detail.requestConfig && event.detail.requestConfig.parameters
          ? event.detail.requestConfig.parameters.section
          : null) || document.body.dataset.adminSection;
      if (section) {
        setActiveNav(section);
        updateSectionMeta(section, getNavButton(section));
      }
      initThemeToggle();
      initLiveClock();
      initDashboardWidgets();
      initScrollAnimations();
    }
  });

  document.body.addEventListener('admin-modal-close', () => {
    const modal = getAdminModalInstance();
    if (modal) {
      modal.hide();
    }
    clearAdminModalContent();
  });

  document.addEventListener('hidden.bs.modal', (event) => {
    if (event.target && event.target.id === 'adminModal') {
      clearAdminModalContent();
    }
  });

  document.body.addEventListener('click', (event) => {
    const closeTrigger = event.target.closest('[data-admin-close-panel]');
    if (!closeTrigger) {
      return;
    }
    event.preventDefault();
    resetStudentPanel();
  });

  document.body.addEventListener('student-form-close', () => {
    resetStudentPanel();
  });

  document.body.addEventListener('htmx:afterSwap', (event) => {
    if (event.target) {
      initFormEnhancements(event.target);
    }
    if (event.target && event.target.id === 'student-form-panel') {
      const panel = document.getElementById('student-form-panel');
      if (panel) {
        panel.classList.add('active');
        panel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        const focusable =
          panel.querySelector('input:not([type="hidden"]), select, textarea');
        if (focusable && typeof focusable.focus === 'function') {
          focusable.focus({ preventScroll: true });
        }
        initDaysOfWeekControls(panel);
        initScrollAnimations();
      }
      return;
    }

    if (event.target && event.target.id && event.target.matches('.students-section, .teachers-section, .finance-section, .courses-section, .classes-section')) {
      const wrapper = event.target;
      const focusable = wrapper.querySelector('form input:not([type="hidden"]), form select, form textarea');
      if (focusable && typeof focusable.focus === 'function') {
        focusable.focus({ preventScroll: true });
      }
      initDaysOfWeekControls(wrapper);
      wrapper.scrollIntoView({ behavior: 'smooth', block: 'start' });
      initScrollAnimations();
    }
  });
})();



