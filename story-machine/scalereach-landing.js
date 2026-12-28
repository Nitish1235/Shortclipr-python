(() => {
  const hero = document.querySelector('.sr-hero');
  const floatingBar = document.querySelector('#sr-floating-bar');
  const footer = document.querySelector('.sr-footer');

  function bindPromptForm(form) {
    if (!form) return;
    form.addEventListener('submit', (event) => {
      event.preventDefault();
      const input = form.querySelector('input[name="prompt"]');
      const value = (input?.value || '').trim();
      const target = value
        ? `/studio/create?prompt=${encodeURIComponent(value)}`
        : '/studio/create';
      window.location.href = target;
    });
  }

  bindPromptForm(document.querySelector('#hero-prompt-form'));
  bindPromptForm(document.querySelector('#sr-floating-bar'));

  // Close desktop nav dropdowns on outside click or Escape
  const dropdowns = [...document.querySelectorAll('.sr-nav-dropdown')];
  document.addEventListener('click', (event) => {
    dropdowns.forEach((menu) => {
      if (menu.open && !menu.contains(event.target)) {
        menu.open = false;
      }
    });
  });
  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape') return;
    dropdowns.forEach((menu) => { menu.open = false; });
  });

  // Show sticky floating bottom prompt bar after scrolling past hero, hide near footer
  if (hero && floatingBar) {
    const updateFloatingBar = () => {
      const heroRect = hero.getBoundingClientRect();
      const footerRect = footer ? footer.getBoundingClientRect() : null;
      const pastHero = heroRect.bottom < 80;
      const nearFooter = footerRect ? footerRect.top < window.innerHeight - 40 : false;
      floatingBar.classList.toggle('is-visible', pastHero && !nearFooter);
    };
    window.addEventListener('scroll', updateFloatingBar, { passive: true });
    window.addEventListener('resize', updateFloatingBar, { passive: true });
    updateFloatingBar();
  }

  // Subtle opacity scroll-reveal for below-the-fold sections (respects reduced motion)
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (!reduceMotion && 'IntersectionObserver' in window) {
    const targets = document.querySelectorAll(
      '.sr-section-head, .sr-shorts-grid, .sr-node-stage, .sr-bento-wrap, .collection-grid, .sr-steps, .sr-compare-wrap, .sr-pricing-grid, .sr-faq-grid, .sr-cta-card'
    );
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add('is-in');
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.08, rootMargin: '0px 0px -32px 0px' }
    );

    targets.forEach((el) => {
      const rect = el.getBoundingClientRect();
      el.classList.add('sr-reveal');
      if (rect.top < window.innerHeight * 0.95) {
        el.classList.add('is-in');
      } else {
        observer.observe(el);
      }
    });
  }

  // #6 Interactive Style-Chip Hero Mood Shift
  const moods = {
    vector: { primary: 'rgba(37, 99, 235, 0.36)', warm: 'rgba(56, 189, 248, 0.18)' },
    paper: { primary: 'rgba(217, 119, 6, 0.28)', warm: 'rgba(37, 99, 235, 0.22)' },
    iso: { primary: 'rgba(16, 185, 129, 0.26)', warm: 'rgba(37, 99, 235, 0.24)' },
    comic: { primary: 'rgba(225, 29, 72, 0.26)', warm: 'rgba(59, 130, 246, 0.22)' },
    whiteboard: { primary: 'rgba(148, 163, 184, 0.24)', warm: 'rgba(59, 130, 246, 0.22)' },
    pixel: { primary: 'rgba(168, 85, 247, 0.30)', warm: 'rgba(56, 189, 248, 0.20)' },
    '3d': { primary: 'rgba(99, 102, 241, 0.34)', warm: 'rgba(56, 189, 248, 0.20)' },
  };
  const styleChips = [...document.querySelectorAll('.sr-style-chip[data-mood]')];
  if (hero && styleChips.length) {
    styleChips.forEach((chip) => {
      chip.addEventListener('click', () => {
        const mood = moods[chip.dataset.mood];
        if (!mood) return;
        styleChips.forEach((other) => {
          const active = other === chip;
          other.classList.toggle('is-active', active);
          other.setAttribute('aria-pressed', String(active));
        });
        hero.style.setProperty('--hero-mood-primary', mood.primary);
        hero.style.setProperty('--hero-mood-warm', mood.warm);
      });
    });
  }

  // Live Cycling Prompt Placeholder inside the Hero Prompt Bar
  const heroInput = document.querySelector('#hero-prompt-form input[name="prompt"]');
  if (heroInput && !reduceMotion) {
    const samplePrompts = [
      'Zoom from a human cell to the observable universe...',
      'Trace the ancient Silk Road across 3 continents...',
      'A shadow moves independently of its owner...',
      'How a 3-pass football triangle breaks a high press...',
      'An empty industrial loft becomes 3 micro-lofts...',
    ];
    let pIdx = 0;
    let charIdx = 0;
    let deleting = false;

    const tickPrompt = () => {
      if (document.activeElement !== heroInput && !heroInput.value) {
        const current = samplePrompts[pIdx];
        if (!deleting) {
          charIdx += 1;
          heroInput.placeholder = current.slice(0, charIdx);
          if (charIdx >= current.length) {
            deleting = true;
            window.setTimeout(tickPrompt, 1800);
            return;
          }
          window.setTimeout(tickPrompt, 46);
          return;
        }
        charIdx -= 1;
        heroInput.placeholder = current.slice(0, charIdx) || ' ';
        if (charIdx <= 0) {
          deleting = false;
          pIdx = (pIdx + 1) % samplePrompts.length;
          window.setTimeout(tickPrompt, 360);
          return;
        }
        window.setTimeout(tickPrompt, 24);
        return;
      }
      window.setTimeout(tickPrompt, 450);
    };

    window.setTimeout(tickPrompt, 900);
  }

  // B1: Kinetic Serif Word Roll in Hero H1
  const kineticWord = document.querySelector('#sr-kinetic-word');
  if (kineticWord && !reduceMotion) {
    const words = ['Animated Shorts', '2.5D Stories', 'Map Stories', 'Visual Quizzes', 'Horror Shorts', 'Crisp Explainers'];
    let wIdx = 0;
    window.setInterval(() => {
      kineticWord.classList.add('is-out');
      window.setTimeout(() => {
        wIdx = (wIdx + 1) % words.length;
        kineticWord.textContent = words[wIdx];
        kineticWord.classList.remove('is-out');
      }, 320);
    }, 2800);
  }

  // B5: 1-Click Starter Prompt Chips -> Fill & Flash Prompt Bar
  const promptBeamWrap = document.querySelector('#sr-prompt-beam-wrap');
  const starterChips = [...document.querySelectorAll('.sr-starter-chip[data-fill]')];
  if (heroInput && starterChips.length) {
    starterChips.forEach((chip) => {
      chip.addEventListener('click', () => {
        heroInput.value = chip.dataset.fill || '';
        heroInput.focus();
        if (promptBeamWrap) {
          promptBeamWrap.classList.add('is-flash');
          window.setTimeout(() => promptBeamWrap.classList.remove('is-flash'), 650);
        }
      });
    });
  }
  // 2.5D showcase: play the clip only while visible and switch between looks and formats
  const parallax = document.querySelector('#parallax');
  if (parallax) {
    const clip = parallax.querySelector('.sr-px-stage video');
    if (clip) {
      clip.muted = true;
      if (reduceMotion) {
        clip.controls = true;
        clip.preload = 'metadata';
      } else if ('IntersectionObserver' in window) {
        new IntersectionObserver(([entry]) => {
          if (entry.isIntersecting) clip.play().catch(() => {});
          else clip.pause();
        }, { threshold: 0.2 }).observe(clip);
      } else {
        clip.play().catch(() => {});
      }
    }

    const tabList = parallax.querySelector('.sr-px-tabs');
    const tabs = [...tabList.querySelectorAll('[role="tab"]')];
    const select = (tab) => {
      tabs.forEach((other) => {
        const active = other === tab;
        other.setAttribute('aria-selected', String(active));
        other.tabIndex = active ? 0 : -1;
        document.getElementById(other.getAttribute('aria-controls')).hidden = !active;
      });
    };
    tabs.forEach((tab, index) => {
      tab.addEventListener('click', () => select(tab));
      tab.addEventListener('keydown', (event) => {
        if (event.key !== 'ArrowRight' && event.key !== 'ArrowLeft') return;
        event.preventDefault();
        const next = tabs[(index + (event.key === 'ArrowRight' ? 1 : tabs.length - 1)) % tabs.length];
        select(next);
        next.focus();
      });
    });
    tabList.hidden = false;
    select(tabs[0]);
  }
})();
