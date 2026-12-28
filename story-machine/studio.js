(() => {
  const LOOP_SECONDS = 10;
  const collections = {
    learn: [
      {slot:'collection_learn_1',label:'EXPLAINER',title:'Make the unseen visible',description:'Turn a difficult idea into a clear visual story.',fallbackImage:'/clip-types/animated-explainer.jpg',href:'/animated-explainer-video-maker/'},
      {slot:'collection_learn_2',label:'HISTORY',title:'Open a window in time',description:'Give a moment from the past shape and momentum.',fallbackImage:'/clip-types/historical-story.jpg',href:'/guides/how-to-make-history-shorts/'},
      {slot:'collection_learn_3',label:'GEOGRAPHY',title:'Follow the land',description:'Make a place, map or journey easy to feel.',fallbackImage:'/clip-types/maps-geography.jpg',href:'/video-ideas/'}
    ],
    story: [
      {slot:'collection_story_1',label:'MINI STORY',title:'Tell it in a minute',description:'A complete beginning, turn and ending.',fallbackImage:'/clip-types/mini-story-fable.jpg',href:'/animated-story-video-maker/'},
      {slot:'collection_story_2',label:'MYSTERY',title:'Follow one clue',description:'A small question with a strong pull.',fallbackImage:'/clip-types/mystery-suspense.jpg',href:'/guides/animated-mystery-story-ideas/'},
      {slot:'collection_story_3',label:'HORROR SHORT',title:'Let the quiet work',description:'Build tension through atmosphere and reveal.',fallbackImage:'/clip-types/horror-short.jpg',href:'/video-ideas/'}
    ],
    engage: [
      {slot:'collection_engage_1',label:'VISUAL QUIZ',title:'Make them look twice',description:'Set a question that invites a second glance.',fallbackImage:'/clip-types/quiz-visual-puzzle.jpg',href:'/video-quiz-maker/'},
      {slot:'collection_engage_2',label:'WHAT-IF',title:'Change one rule',description:'Explore an unlikely idea visually.',fallbackImage:'/clip-types/what-if-simulation.jpg',href:'/video-ideas/'},
      {slot:'collection_engage_3',label:'TRANSFORMATION',title:'Show the shift',description:'Turn a before and after into a story.',fallbackImage:'/clip-types/architecture-transformation.jpg',href:'/video-ideas/'}
    ]
  };

  // Auto-play the first 10 seconds of every clip in an infinite loop while its area is on screen.
  const clipGroups = new Map();
  const visibleGroups = new Set();

  function playClip(video) {
    if (!video.isConnected || video.error || !video.paused) return;
    video.muted = true;
    video.preload = 'auto';
    video.play().catch(() => {});
  }

  function playVisibleClips() {
    if (document.hidden) return;
    visibleGroups.forEach(group => clipGroups.get(group)?.forEach(playClip));
  }

  const videoObserver = 'IntersectionObserver' in window
    ? new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
          const clips = clipGroups.get(entry.target);
          if (!clips) return;
          if (entry.isIntersecting) {
            visibleGroups.add(entry.target);
            clips.forEach(playClip);
          } else {
            visibleGroups.delete(entry.target);
            clips.forEach(video => video.pause());
          }
        });
      }, { rootMargin: '200px 0px' })
    : null;

  // Browsers in power-saving modes can block autoplay until the visitor interacts.
  ['pointerdown', 'keydown', 'touchstart', 'scroll'].forEach(type => addEventListener(type, playVisibleClips, { passive: true }));
  document.addEventListener('visibilitychange', playVisibleClips);

  function createClip(url, hostElement, group) {
    const video = document.createElement('video');
    video.muted = true;
    video.defaultMuted = true;
    video.setAttribute('muted', '');
    video.setAttribute('playsinline', '');
    video.setAttribute('webkit-playsinline', '');
    video.playsInline = true;
    video.loop = true;
    video.preload = 'metadata';
    video.disablePictureInPicture = true;
    video.classList.add('sr-loop-video');
    if (hostElement) hostElement.classList.add('is-auto-looping');

    const area = group || hostElement || video;
    video.addEventListener('timeupdate', () => {
      if (video.currentTime >= LOOP_SECONDS) {
        video.currentTime = 0;
        playClip(video);
      }
    });
    video.addEventListener('canplay', () => {
      if (visibleGroups.has(area)) playClip(video);
    });

    if (!clipGroups.has(area)) {
      clipGroups.set(area, new Set());
      if (videoObserver) videoObserver.observe(area);
      else visibleGroups.add(area);
    }
    clipGroups.get(area).add(video);
    video.src = url;
    queueMicrotask(() => { if (visibleGroups.has(area)) playClip(video); });
    return video;
  }

  function releaseClip(video) {
    if (!video) return;
    clipGroups.forEach((clips, area) => {
      if (!clips.delete(video) || clips.size) return;
      clipGroups.delete(area);
      visibleGroups.delete(area);
      videoObserver?.unobserve(area);
    });
    video.pause();
    video.removeAttribute('src');
    video.load();
  }

  // Admin-placed clips stay on the landing page when clicked.
  function setClipMode(card, active) {
    if (!card || card.tagName !== 'A') return;
    if (active) {
      if (card.hasAttribute('href')) {
        card.dataset.href = card.getAttribute('href');
        card.removeAttribute('href');
      }
      card.classList.add('is-placed-clip');
    } else {
      if (card.dataset.href) card.setAttribute('href', card.dataset.href);
      delete card.dataset.href;
      card.classList.remove('is-placed-clip');
    }
  }

  document.addEventListener('click', (event) => {
    const card = event.target instanceof Element && event.target.closest('.is-placed-clip');
    if (!card) return;
    event.preventDefault();
    const video = card.querySelector('video');
    if (video) playClip(video);
  });

  let landingMedia = [];
  function render(category) {
    const grid = document.querySelector('#collection-grid');
    if (!grid) return;
    grid.replaceChildren(...collections[category].map(item => {
      const article = document.createElement('article');
      article.className = 'collection-item';
      const visual = document.createElement('a'); visual.className = 'collection-visual'; visual.href = item.href; visual.setAttribute('aria-label',`Explore ${item.label.toLowerCase()} shorts`);
      visual.style.backgroundImage = `url("${item.fallbackImage}")`;
      const asset = landingMedia.find(media => media.slot === item.slot && media.mediaKind === 'image');
      if (asset?.mediaUrl) { const image = document.createElement('img'); image.src = asset.mediaUrl; image.alt = asset.title; image.loading = 'lazy'; image.addEventListener('error',() => image.remove(),{once:true}); visual.append(image); }
      const label = document.createElement('small'); label.textContent = item.label;
      const title = document.createElement('h3'); title.textContent = item.title;
      const description = document.createElement('p'); description.textContent = item.description;
      article.append(visual,label,title,description);
      return article;
    }));
  }
  const requestedCategory = new URLSearchParams(location.search).get('collection');
  const initialCategory = Object.hasOwn(collections, requestedCategory) ? requestedCategory : 'learn';
  document.querySelectorAll('[data-category]').forEach(button => {
    button.setAttribute('aria-pressed', String(button.dataset.category === initialCategory));
    button.addEventListener('click', () => {
      document.querySelectorAll('[data-category]').forEach(other => other.setAttribute('aria-pressed', String(other === button)));
      render(button.dataset.category);
    });
  });
  render(initialCategory);

  const configuredApiBase = document.documentElement.dataset.apiBase || '';
  const apiBase = configuredApiBase.includes('__SHORTCLIPR_API_URL__') ? '' : configuredApiBase.replace(/\/$/, '');
  const localMediaPreview = !apiBase && ['127.0.0.1','localhost','[::1]'].includes(location.hostname);

  const landingSlots = [...document.querySelectorAll('[data-landing-slot]')];
  const landingBackgrounds = [...document.querySelectorAll('[data-landing-background]')];
  const originalLandingSlots = new Map(landingSlots.map(element => [element.dataset.landingSlot,element.innerHTML]));

  function renderLandingBackground(asset, element) {
    element.classList.add('has-admin-background');
    element.style.setProperty('--admin-background-image', asset.mediaKind === 'image' ? `url("${asset.mediaUrl}")` : 'none');
    if (asset.mediaKind !== 'video') return;
    const video = createClip(asset.mediaUrl, null, element);
    video.classList.add('landing-background-video');
    element.prepend(video);
  }

  function resetLandingSlot(element) {
    releaseClip(element.querySelector('video'));
    element.innerHTML = originalLandingSlots.get(element.dataset.landingSlot);
    element.classList.remove('has-admin-media', 'is-auto-looping');
    const card = element.closest('a');
    setClipMode(card, false);
    const meta = card?.querySelector('.sr-short-meta');
    if (meta?.dataset.original) meta.innerHTML = meta.dataset.original;
  }

  function renderLandingSlot(asset, element) {
    const card = element.closest('a');
    let media;
    if (asset.mediaKind === 'image') {
      media = document.createElement('img');
      media.src = asset.mediaUrl;
      media.alt = asset.title;
      media.loading = 'lazy';
    } else {
      media = createClip(asset.mediaUrl, element);
      media.setAttribute('aria-label', asset.title);
    }
    media.addEventListener('error', () => { if (element.contains(media)) resetLandingSlot(element); }, {once: true});
    const visual = document.createElement('div'); visual.className = 'landing-media-visual'; visual.append(media);
    element.replaceChildren(visual);
    element.classList.add('has-admin-media');
    setClipMode(card, true);
    const meta = card?.querySelector('.sr-short-meta');
    if (meta && asset.title) {
      meta.dataset.original ??= meta.innerHTML;
      meta.querySelector('h3').textContent = asset.title;
      meta.querySelector('p').textContent = asset.caption || '9:16 short';
    }
  }

  function renderThumbnails(media) {
    // Query dynamically so both the original rotating strip AND its cloned seamless-loop copy get live videos.
    const cards = [...document.querySelectorAll('[data-thumbnail-slot]')];
    const strip = document.querySelector('#live-reel');
    let replacements = 0;
    cards.forEach(card => {
      if (!card.dataset.originalLabel) {
        card.dataset.originalLabel = (card.querySelector('small')?.textContent || '').replace('↗', '').trim();
      }
      if (!card.dataset.originalTitle) {
        card.dataset.originalTitle = (card.querySelector('strong')?.textContent || '').trim();
      }
      if (!card.dataset.originalAria) card.dataset.originalAria = card.getAttribute('aria-label') || '';
      const asset = media.find(item => item.slot === card.dataset.thumbnailSlot && item.mediaUrl);
      const poster = card.querySelector('.example-poster');
      const titleEl = card.querySelector('strong');
      const label = card.querySelector('small');
      if (!poster) return;
      releaseClip(poster.querySelector('video'));
      poster.replaceChildren();
      card.classList.remove('is-auto-looping');
      const show = (entry) => {
        setClipMode(card, Boolean(entry));
        card.setAttribute('aria-label', entry?.title || card.dataset.originalAria);
        if (titleEl) titleEl.textContent = entry?.title ? entry.title.slice(0, 56) : card.dataset.originalTitle;
        if (label) {
          const text = document.createTextNode((entry?.caption || card.dataset.originalLabel).slice(0, 40));
          if (entry) label.replaceChildren(text);
          else {
            const arrow = document.createElement('span'); arrow.textContent = '↗';
            label.replaceChildren(text, arrow);
          }
        }
      };
      show(asset);
      if (!asset) return;
      let element;
      if (asset.mediaKind === 'video') {
        element = createClip(asset.mediaUrl, card, strip);
        element.setAttribute('aria-hidden', 'true');
      } else {
        element = document.createElement('img');
        element.src = asset.mediaUrl; element.alt = asset.title; element.loading = 'lazy';
      }
      element.addEventListener('error', () => {
        if (!poster.contains(element)) return;
        if (element instanceof HTMLVideoElement) releaseClip(element);
        element.remove();
        card.classList.remove('is-auto-looping');
        show(null);
      }, {once: true});
      poster.append(element);
      if (!card.closest('[aria-hidden=true]')) replacements++;
    });
    const caption = document.querySelector('#reel-caption');
    if (caption) caption.textContent = replacements ? (replacements === 6 ? 'Live auto-looping 9:16 videos' : 'Live 9:16 videos & visual concepts') : 'Illustrative story concepts';
  }

  const heroCards = [...document.querySelectorAll('[data-hero-card-slot]')].map(card => ({
    card,
    media: card.querySelector('.sr-hero-card-media'),
    title: card.querySelector('.sr-hero-card-caption strong'),
    caption: card.querySelector('.sr-hero-card-caption small'),
  })).filter(item => item.media && item.title && item.caption).map(item => ({
    ...item,
    fallback: item.media.innerHTML,
    defaultTitle: item.title.textContent,
    defaultCaption: item.caption.textContent,
    defaultLabel: item.card.getAttribute('aria-label'),
    url: '',
  }));

  function renderHeroCards(media) {
    heroCards.forEach(item => {
      const asset = media.find(entry => entry.slot === item.card.dataset.heroCardSlot && entry.mediaUrl);
      const url = asset ? asset.mediaUrl : '';
      // Never show an internal placement name on the public card.
      const title = /^hero (left|right) video \d$/i.test(asset?.title || '') ? '' : asset?.title;
      item.title.textContent = title || item.defaultTitle;
      item.caption.textContent = asset?.caption || item.defaultCaption;
      item.card.setAttribute('aria-label', title || item.defaultLabel);
      if (url === item.url) return;
      item.url = url;
      releaseClip(item.media.querySelector('video'));
      item.card.classList.remove('is-auto-looping');
      setClipMode(item.card, Boolean(asset));
      if (!asset) {
        item.media.innerHTML = item.fallback;
        return;
      }
      const restore = () => {
        if (item.url !== url) return;
        releaseClip(item.media.querySelector('video'));
        item.card.classList.remove('is-auto-looping');
        item.media.innerHTML = item.fallback;
        item.title.textContent = item.defaultTitle;
        item.caption.textContent = item.defaultCaption;
        item.card.setAttribute('aria-label', item.defaultLabel);
        setClipMode(item.card, false);
      };
      let element;
      if (asset.mediaKind === 'video') {
        element = createClip(url, item.card, item.card.closest('.sr-hero'));
        element.setAttribute('aria-hidden', 'true');
      } else {
        element = document.createElement('img');
        element.src = url;
        element.alt = '';
      }
      element.addEventListener('error', restore, {once: true});
      item.media.replaceChildren(element);
    });
  }

  let appliedMedia = '';
  function applyLandingMedia(media) {
    if (!Array.isArray(media)) return;
    // Keep playing clips running when the same media is reloaded on focus.
    const signature = JSON.stringify(media.map(item => [item.slot, item.mediaUrl, item.mediaKind, item.title, item.caption]));
    if (signature === appliedMedia) return;
    appliedMedia = signature;
    landingMedia = media;
    render(document.querySelector('[data-category][aria-pressed=true]')?.dataset.category || 'learn');
    renderThumbnails(media);
    renderHeroCards(media);
    landingSlots.forEach(element => {
      resetLandingSlot(element);
      const asset = media.find(item => item.slot === element.dataset.landingSlot && item.mediaUrl);
      if (asset) renderLandingSlot(asset, element);
    });
    landingBackgrounds.forEach(element => {
      element.classList.remove('has-admin-background');
      element.style.removeProperty('--admin-background-image');
      const previous = element.querySelector('.landing-background-video');
      releaseClip(previous);
      previous?.remove();
      const asset = media.find(item => item.slot === element.dataset.landingBackground && item.mediaUrl);
      if (asset) renderLandingBackground(asset, element);
    });
  }

  async function loadLandingMedia() {
    if (localMediaPreview) {
      if (!window.shortcliprLocalMedia) return;
      applyLandingMedia(await window.shortcliprLocalMedia.readLocalMedia());
    } else {
      const response = await fetch(`${apiBase}/v1/landing-media`);
      if (response.ok) applyLandingMedia(await response.json());
    }
  }

  loadLandingMedia().catch(() => {});
  if (localMediaPreview && window.shortcliprLocalMedia) window.shortcliprLocalMedia.subscribeLocalMedia(() => loadLandingMedia().catch(() => {}));
  addEventListener('focus', () => loadLandingMedia().catch(() => {}));
})();
