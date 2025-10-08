(function () {
  let scrollEnhancementsAttached = false;

  const addScrollEnhancements = () => {
    if (scrollEnhancementsAttached) {
      return;
    }

    const header = document.querySelector('.main-header');
    const backToTop = document.querySelector('.back-to-top');

    const onScroll = () => {
      const scrolled = window.scrollY > 12;
      if (header) {
        header.classList.toggle('scrolled', scrolled);
      }
      if (backToTop) {
        backToTop.classList.toggle('active', window.scrollY > 200);
      }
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
    const inputs = form.querySelectorAll('input, select');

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
        resultContainer.innerHTML = '<i class="fas fa-circle-check fa-lg me-2"></i> Cam on ban! Chung toi se lien he trong thoi gian som nhat.';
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
          resultContainer.innerHTML = '<i class="fas fa-triangle-exclamation fa-lg me-2"></i> Rat tiec, co loi xay ra. Vui long thu lai sau.';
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
      window.htmx.ajax('GET', `${window.location.pathname}?course=__clear__`, {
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
    enhanceForm();
    addScrollEnhancements();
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
