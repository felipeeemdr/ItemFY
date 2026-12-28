'use strict';

(() => {
  const root = document.documentElement;
  const body = document.body;
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches || body.classList.contains('reduce-motion');
  const isFinePointer = window.matchMedia('(hover: hover) and (pointer: fine)').matches;

  // Scroll progress: no continuous animation, just a short width update on scroll.
  const progress = document.querySelector('.reading-progress span');
  let progressQueued = false;
  const updateProgress = () => {
    if (!progress) return;
    const maxScroll = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
    const ratio = Math.min(1, Math.max(0, window.scrollY / maxScroll));
    progress.style.width = `${ratio * 100}%`;
    progressQueued = false;
  };
  window.addEventListener('scroll', () => {
    if (progressQueued) return;
    progressQueued = true;
    window.requestAnimationFrame(updateProgress);
  }, { passive: true });
  window.addEventListener('resize', updateProgress, { passive: true });
  updateProgress();

  // Reveal content on entry and re-arm it after leaving the viewport.
  const revealTargets = [
    ...document.querySelectorAll('[data-reveal]'),
    ...document.querySelectorAll('main.page-content > *:not(.toast), .stats-grid, .content-section, .settings-card, .auth-card, .courier-main > *')
  ];
  const uniqueRevealTargets = [...new Set(revealTargets)];
  const staggerGroups = document.querySelectorAll('.how-steps, .home-principles, .faq-list, .record-grid');
  staggerGroups.forEach((group) => {
    [...group.children].forEach((child, index) => {
      child.style.setProperty('--reveal-delay', `${Math.min(index * 85, 255)}ms`);
      child.setAttribute('data-reveal', '');
      uniqueRevealTargets.push(child);
    });
  });
  root.classList.add('motion-ready');
  if (!reduceMotion && 'IntersectionObserver' in window) {
    const observer = new IntersectionObserver((entries, instance) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add('is-visible');
        } else {
          // Re-arm when the element leaves the viewport so the entrance can replay.
          entry.target.classList.remove('is-visible');
        }
      });
    }, { threshold: 0.14, rootMargin: '0px 0px -36px 0px' });
    [...new Set(uniqueRevealTargets)].forEach((element) => observer.observe(element));
  } else {
    uniqueRevealTargets.forEach((element) => element.classList.add('is-visible'));
  }

  // Ripple and cursor spotlight follow the exact pointer position.
  document.addEventListener('pointerdown', (event) => {
    const button = event.target.closest('.button[data-ripple], .button-primary');
    if (!button || button.hasAttribute('disabled') || event.pointerType === 'touch' && reduceMotion) return;
    const rect = button.getBoundingClientRect();
    const ripple = document.createElement('span');
    ripple.className = 'button-ripple';
    ripple.setAttribute('aria-hidden', 'true');
    ripple.style.left = `${event.clientX - rect.left}px`;
    ripple.style.top = `${event.clientY - rect.top}px`;
    button.appendChild(ripple);
    window.setTimeout(() => ripple.remove(), 620);
  });

  if (isFinePointer && !reduceMotion) {
    document.querySelectorAll('.button').forEach((button) => {
      button.addEventListener('pointermove', (event) => {
        const rect = button.getBoundingClientRect();
        const x = event.clientX - rect.left;
        const y = event.clientY - rect.top;
        button.style.setProperty('--pointer-x', `${x}px`);
        button.style.setProperty('--pointer-y', `${y}px`);
        if (!button.classList.contains('magnetic')) return;
        const dx = (x / rect.width - 0.5) * 5;
        const dy = (y / rect.height - 0.5) * 5;
        button.style.setProperty('--magnetic-x', `${dx}px`);
        button.style.setProperty('--magnetic-y', `${dy}px`);
      });
      button.addEventListener('pointerleave', () => {
        button.style.setProperty('--magnetic-x', '0px');
        button.style.setProperty('--magnetic-y', '0px');
        button.style.setProperty('--pointer-x', '50%');
        button.style.setProperty('--pointer-y', '50%');
      });
    });

    const art = document.querySelector('.home-art');
    if (art) {
      art.addEventListener('pointermove', (event) => {
        const rect = art.getBoundingClientRect();
        const px = (event.clientX - rect.left) / rect.width;
        const py = (event.clientY - rect.top) / rect.height;
        art.style.setProperty('--pointer-x', `${px * 100}%`);
        art.style.setProperty('--pointer-y', `${py * 100}%`);
        art.style.setProperty('--tilt-x', `${(0.5 - py) * 2.2}deg`);
        art.style.setProperty('--tilt-y', `${(px - 0.5) * 2.2}deg`);
        art.style.transform = 'perspective(1100px) rotateX(var(--tilt-x)) rotateY(var(--tilt-y))';
      });
      art.addEventListener('pointerleave', () => {
        art.style.transform = '';
        art.style.removeProperty('--tilt-x');
        art.style.removeProperty('--tilt-y');
      });
    }
  }

  // Invalid controls get a brief, local shake after native validation.
  document.addEventListener('invalid', (event) => {
    const field = event.target.closest('.field');
    if (!field || reduceMotion) return;
    field.classList.remove('is-invalid');
    void field.offsetWidth;
    field.classList.add('is-invalid');
    window.setTimeout(() => field.classList.remove('is-invalid'), 360);
  }, true);

  // Re-animate content added by live lists (offers, notifications and chat).
  if (!reduceMotion && 'MutationObserver' in window) {
    const liveObserver = new MutationObserver((records) => {
      records.forEach((record) => record.addedNodes.forEach((node) => {
        if (!(node instanceof HTMLElement)) return;
        const targets = [];
        if (node.matches?.('.item-card, .courier-job-card, .notification-row, .message, [data-live-reveal]')) targets.push(node);
        targets.push(...(node.querySelectorAll?.('.item-card, .courier-job-card, .notification-row, .message, [data-live-reveal]') || []));
        targets.forEach((target, index) => {
          target.classList.add('live-enter');
          target.style.setProperty('--live-delay', `${Math.min(index * 45, 180)}ms`);
          window.setTimeout(() => target.classList.remove('live-enter'), 720);
        });
      }));
    });
    liveObserver.observe(document.body, { childList: true, subtree: true });
  }

  // Native details/summary accordion remains keyboard and screen-reader accessible.
})();
