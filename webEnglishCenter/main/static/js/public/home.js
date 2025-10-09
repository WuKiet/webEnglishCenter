(function () {
  const PUBLIC_THEME_KEY = 'public-theme';
  let scrollEnhancementsAttached = false;
  let revealObserver = null;
  let statsObserver = null;
  let systemThemeListenerAttached = false;
  const animatedStats = new WeakSet();

  const getStoredTheme = () => {
    try {
      return localStorage.getItem(PUBLIC_THEME_KEY);
    } catch (error) {
      return null;
    }
  };

  const updateThemeToggleAppearance = (theme) => {
    const toggle = document.getElementById('publicThemeToggle');
    if (!toggle) {
      return;
    }
    const icon = toggle.querySelector('i');
    toggle.dataset.themePreference = theme;
    if (theme === 'dark') {
      toggle.classList.add('is-dark');
      if (icon) {
        icon.classList.remove('fa-moon');
        icon.classList.add('fa-sun');
      }
    } else {
      toggle.classList.remove('is-dark');
      if (icon) {
        icon.classList.remove('fa-sun');
        icon.classList.add('fa-moon');
      }
    }
  };

  const applyTheme = (theme, persist = true) => {
    const normalized = theme === 'dark' ? 'dark' : 'light';
    document.documentElement.dataset.theme = normalized;
    document.documentElement.setAttribute('data-theme', normalized);
    if (persist) {
      try {
        localStorage.setItem(PUBLIC_THEME_KEY, normalized);
      } catch (error) {
        /* ignore */
      }
    }
    updateThemeToggleAppearance(normalized);
  };

  const handleSystemThemeChange = (event) => {
    if (getStoredTheme()) {
      return;
    }
    applyTheme(event.matches ? 'dark' : 'light', false);
  };

  const initThemeToggle = () => {
    const toggle = document.getElementById('publicThemeToggle');
    const prefersDark = typeof window.matchMedia === 'function' && window.matchMedia('(prefers-color-scheme: dark)').matches;
    const stored = getStoredTheme();
    const initialTheme = stored || document.documentElement.dataset.theme || (prefersDark ? 'dark' : 'light');
    applyTheme(initialTheme, Boolean(stored));

    if (!toggle) {
      return;
    }

    if (toggle.dataset.initialized === 'true') {
      updateThemeToggleAppearance(document.documentElement.dataset.theme || initialTheme);
    } else {
      toggle.dataset.initialized = 'true';
      updateThemeToggleAppearance(document.documentElement.dataset.theme || initialTheme);
      toggle.addEventListener('click', () => {
        const nextTheme = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
        applyTheme(nextTheme);
      });
    }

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

  const addScrollEnhancements = () => {
    if (scrollEnhancementsAttached) {
      return;
    }

    const header = document.querySelector('.main-header');
    const backToTop = document.querySelector('.back-to-top');
    const navLinks = Array.from(document.querySelectorAll('.navbar-nav .nav-link[href^="#"]'));
    const sections = navLinks
      .map((link) => {
        const target = document.querySelector(link.getAttribute('href'));
        return target ? { link, target } : null;
      })
      .filter(Boolean);

    const updateActiveNavigation = () => {
      if (!sections.length) {
        return;
      }
      const scrollPosition = window.scrollY + window.innerHeight * 0.25;
      let activeEntry = sections[0];
      sections.forEach((entry) => {
        if (entry.target.offsetTop <= scrollPosition) {
          activeEntry = entry;
        }
      });
      navLinks.forEach((link) => link.classList.remove('is-active'));
      activeEntry.link.classList.add('is-active');
    };

    const onScroll = () => {
      const scrolled = window.scrollY > 16;
      if (header) {
        header.classList.toggle('scrolled', scrolled);
      }
      if (backToTop) {
        backToTop.classList.toggle('active', window.scrollY > 260);
      }
      updateActiveNavigation();
    };

    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();
    scrollEnhancementsAttached = true;

    if (backToTop && !backToTop.dataset.enhanced) {
      backToTop.dataset.enhanced = 'true';
      backToTop.addEventListener('click', (event) => {
        event.preventDefault();
        const topAnchor = document.getElementById('top');
        if (topAnchor) {
          topAnchor.scrollIntoView({ behavior: 'smooth', block: 'start' });
        } else {
          window.scrollTo({ top: 0, behavior: 'smooth' });
        }
      });
    }
  };

  const initRevealOnScroll = () => {
    const elements = Array.from(document.querySelectorAll('[data-animate]'));
    if (!elements.length) {
      return;
    }

    const prefersReducedMotion = typeof window.matchMedia === 'function' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    if (prefersReducedMotion || !('IntersectionObserver' in window)) {
      elements.forEach((element) => element.classList.add('is-visible'));
      return;
    }

    if (revealObserver) {
      revealObserver.disconnect();
    }

    revealObserver = new IntersectionObserver(
      (entries, observer) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add('is-visible');
            observer.unobserve(entry.target);
          }
        });
      },
      {
        threshold: 0.15,
        rootMargin: '0px 0px -10%',
      }
    );

    elements.forEach((element, index) => {
      if (!element.style.getPropertyValue('--animate-index')) {
        element.style.setProperty('--animate-index', index.toString());
      }
      revealObserver.observe(element);
    });
  };

  const animateStatValue = (element, targetString) => {
    if (animatedStats.has(element)) {
      return;
    }

    const match = targetString.match(/[\d.,]+/);
    const numericPart = match ? match[0] : '0';
    const suffix = match ? targetString.replace(match[0], '') : targetString;
    const prefixMatch = targetString.match(/^[^0-9]*/);
    const prefix = prefixMatch ? prefixMatch[0] : '';
    const decimalPlaces = numericPart.includes('.') ? numericPart.split('.')[1].length : 0;
    const parsedTarget = parseFloat(numericPart.replace(/,/g, '')) || 0;
    const duration = 1400;
    const start = performance.now();

    const step = (timestamp) => {
      const progress = Math.min((timestamp - start) / duration, 1);
      const currentValue = parsedTarget * progress;
      element.textContent = ${prefix};
      if (progress < 1) {
        requestAnimationFrame(step);
      } else {
        element.textContent = targetString;
      }
    };

    animatedStats.add(element);
    requestAnimationFrame(step);
  };

  const initStatCounters = () => {
    const statElements = Array.from(document.querySelectorAll('.stat-number[data-target]'));
    if (!statElements.length) {
      return;
    }

    if (!('IntersectionObserver' in window)) {
      statElements.forEach((element) => animateStatValue(element, element.dataset.target));
      return;
    }

    if (statsObserver) {
      statsObserver.disconnect();
    }

    statsObserver = new IntersectionObserver(
      (entries, observer) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            animateStatValue(entry.target, entry.target.dataset.target || entry.target.textContent || '0');
            observer.unobserve(entry.target);
          }
        });
      },
      {
        rootMargin: '0px 0px -15%',
        threshold: 0.4,
      }
    );

    statElements.forEach((element) => statsObserver.observe(element));
  };

  const validateField = (input) => {
    if (!input.checkValidity()) {
      input.classList.add('is-invalid');
      return false;
    }
    input.classList.remove('is-invalid');
    return true;
  };

  const enhanceForm = () => {
    const form = document.getElementById('consultationForm');
    if (!form || form.dataset.enhanced === 'true') {
      return;
    }

    form.dataset.enhanced = 'true';

    const submitButton = document.getElementById('consultationSubmit');
    let resultContainer = document.getElementById('consultation-result');
    const inputs = form.querySelectorAll('input, select, textarea');

    inputs.forEach((input) => {
      input.addEventListener('blur', () => validateField(input));
      input.addEventListener('input', () => input.classList.remove('is-invalid'));
    });

    form.addEventListener('submit', (event) => {
      let isValid = true;

      inputs.forEach((input) => {
        if (!validateField(input)) {
          isValid = false;
        }
      });

      if (!isValid) {
        event.preventDefault();
        return;
      }

      if (!window.htmx && resultContainer) {
        event.preventDefault();
        resultContainer.classList.remove('visually-hidden');
        resultContainer.classList.add('alert', 'alert-success', 'mt-3', 'is-visible');
        resultContainer.innerHTML = '<i class="fas fa-circle-check fa-lg me-2"></i> Cảm ơn bạn! Chúng tôi sẽ liên hệ trong thời gian sớm nhất.';
        form.reset();
      }
    });

    if (window.htmx) {
      form.addEventListener('htmx:afterSwap', (event) => {
        if (event.target.id === 'consultation-result') {
          resultContainer = document.getElementById('consultation-result');
          resultContainer?.classList.add('is-visible');
          setTimeout(() => {
            resultContainer?.scrollIntoView({ behavior: 'smooth', block: 'center' });
          }, 120);
        }
      });

      form.addEventListener('htmx:responseError', () => {
        if (resultContainer) {
          resultContainer.classList.remove('visually-hidden');
          resultContainer.classList.add('alert', 'alert-danger', 'mt-3', 'is-visible');
          resultContainer.innerHTML = '<i class="fas fa-triangle-exclamation fa-lg me-2"></i> Rất tiếc, đã có lỗi xảy ra. Vui lòng thử lại sau.';
        }
        submitButton?.removeAttribute('disabled');
      });
    }
  };

  const wireCourseModal = () => {
    const modal = document.getElementById('course-modal');
    if (!modal || modal.dataset.wired === 'true') {
      return;
    }

    modal.dataset.wired = 'true';

    if (!modal.classList.contains('course-modal-overlay') || !window.htmx) {
      return;
    }

    const closeModal = () => {
      window.htmx.ajax('GET', ${window.location.pathname}?course=__clear__, {
        target: '#course-modal',
        swap: 'outerHTML',
      });
    };

    modal.addEventListener('click', (event) => {
      if (event.target === modal) {
        closeModal();
      }
    });

    document.addEventListener(
      'keydown',
      (event) => {
        if (event.key === 'Escape') {
          closeModal();
        }
      },
      { once: true }
    );
  };

  const init = () => {
    initThemeToggle();
    addScrollEnhancements();
    initRevealOnScroll();
    initStatCounters();
    enhanceForm();
    wireCourseModal();
  };

  document.addEventListener('DOMContentLoaded', init);

  document.body.addEventListener('htmx:afterSwap', (event) => {
    if (!event.target) {
      return;
    }

    if (event.target.id === 'page-content' || event.target.id === 'course-modal') {
      requestAnimationFrame(init);
    }
  });
})();
