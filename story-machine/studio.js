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

  // Auto-play first 10 seconds in an infinite loop when visible in viewport
  const videoObserver = 'IntersectionObserver' in window
    ? new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
          const vid = entry.target;
          if (!(vid instanceof HTMLVideoElement)) return;
          if (entry.isIntersecting) {
            vid.play().catch(() => {});
          } else if (vid.dataset.fullPlay !== 'true') {
            vid.pause();
          }
        });
      }, { threshold: 0.25 })
    : null;

  function attachTenSecondAutoLoop(video, hostElement) {
    video.muted = true;
    video.autoplay = true;
    video.loop = true;
    video.playsInline = true;
    video.preload = 'metadata';
    video.classList.add('sr-loop-video');
    if (hostElement) hostElement.classList.add('is-auto-looping');

    video.addEventListener('timeupdate', () => {
      if (video.dataset.fullPlay !== 'true' && video.currentTime >= LOOP_SECONDS) {
        video.currentTime = 0;
        if (video.paused) video.play().catch(() => {});
      }
    });

    if (videoObserver) videoObserver.observe(video);
    else video.play().catch(() => {});
  }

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

  const track = document.querySelector('#live-reel-track');
  const configuredApiBase = document.documentElement.dataset.apiBase || '';
  const apiBase = configuredApiBase.includes('__SHORTCLIPR_API_URL__') ? '' : configuredApiBase.replace(/\/$/, '');
  const localMediaPreview = !apiBase && ['127.0.0.1','localhost','[::1]'].includes(location.hostname);

  function reelCard(clip) {
    const item = document.createElement('article');
    item.className = 'live-reel-card is-auto-looping';
    item.dataset.clipId = clip.id;
    const visual = document.createElement('div');
    visual.className = 'live-reel-visual';
    const video = document.createElement('video');
    video.src = clip.videoUrl;
    video.setAttribute('aria-label', `Auto-looping preview of ${clip.title}`);
    if (clip.posterUrl) video.poster = clip.posterUrl;
    attachTenSecondAutoLoop(video, item);
    visual.append(video);

    const loopTag = document.createElement('span');
    loopTag.className = 'sr-loop-badge';
    loopTag.textContent = '10s LOOP';
    visual.append(loopTag);

    const play = document.createElement('button');
    play.type = 'button';
    play.className = 'clip-play-button';
    play.textContent = '🔊';
    play.title = 'Watch full video with sound';
    play.setAttribute('aria-label', `Watch ${clip.title} with sound`);
    play.addEventListener('click', async () => {
      if (video.dataset.fullPlay !== 'true') {
        video.dataset.fullPlay = 'true';
        video.muted = false;
        video.controls = true;
        video.currentTime = 0;
        loopTag.textContent = 'FULL PLAY';
        play.textContent = '🔇';
        try { await video.play(); } catch { /* native controls handle playback */ }
      } else {
        video.dataset.fullPlay = 'false';
        video.muted = true;
        video.controls = false;
        video.currentTime = 0;
        loopTag.textContent = '10s LOOP';
        play.textContent = '🔊';
        video.play().catch(() => {});
      }
    });
    visual.append(play);

    const caption = document.createElement('div');
    caption.className = 'live-reel-caption';
    const title = document.createElement('b');
    title.textContent = clip.title;
    const detail = document.createElement('small');
    const departmentLabels = {learn:'LEARN & EXPLAIN',story:'STORY & SPECTACLE',engage:'ENGAGE & TRANSFORM'};
    detail.textContent = `${departmentLabels[clip.department] || String(clip.department).toUpperCase()} / 9:16 SHORT`;
    caption.append(title, detail);
    item.append(visual, caption);
    return item;
  }

  fetch(`${apiBase}/v1/landing-reel`).then(response => response.ok ? response.json() : []).then(clips => {
    if (!Array.isArray(clips) || !track) return;
    const verticalClips = clips.filter(clip => clip.aspectRatio === '9:16' && clip.videoUrl);
    if (!verticalClips.length) return;
    const curated = document.querySelector('#curated-reel');
    if (curated) curated.hidden = false;
    track.replaceChildren(...verticalClips.map(reelCard));
  }).catch(() => {});

  const landingSlots = [...document.querySelectorAll('[data-landing-slot]')];
  const landingBackgrounds = [...document.querySelectorAll('[data-landing-background]')];
  const originalLandingSlots = new Map(landingSlots.map(element => [element.dataset.landingSlot,element.innerHTML]));

  function renderLandingBackground(asset, element) {
    element.classList.add('has-admin-background');
    element.style.setProperty('--admin-background-image', asset.mediaKind === 'image' ? `url("${asset.mediaUrl}")` : 'none');
    if (asset.mediaKind !== 'video') return;
    element.querySelector('.landing-background-video')?.remove();
    const video = document.createElement('video');
    video.className = 'landing-background-video'; video.src = asset.mediaUrl;
    attachTenSecondAutoLoop(video);
    element.prepend(video);
  }

  function renderLandingSlot(asset, element) {
    const media = document.createElement(asset.mediaKind === 'video' ? 'video' : 'img');
    media.src = asset.mediaUrl;
    if (asset.mediaKind === 'image') {
      media.alt = asset.title;
      media.loading = 'lazy';
    } else {
      media.setAttribute('aria-label', asset.title);
      attachTenSecondAutoLoop(media, element);
    }
    const visual = document.createElement('div'); visual.className = 'landing-media-visual'; visual.append(media);
    element.replaceChildren(visual);
    element.classList.add('has-admin-media');
  }

  function renderThumbnails(media) {
    // Query dynamically so both the original rotating strip AND its cloned seamless-loop copy get live videos.
    const cards = [...document.querySelectorAll('[data-thumbnail-slot]')];
    let replacements = 0;
    cards.forEach(card => {
      if (!card.dataset.originalLabel) {
        card.dataset.originalLabel = (card.querySelector('small')?.textContent || '').replace('↗', '').trim();
      }
      if (!card.dataset.originalTitle) {
        card.dataset.originalTitle = (card.querySelector('strong')?.textContent || '').trim();
      }
      const asset = media.find(item => item.slot === card.dataset.thumbnailSlot && item.mediaUrl);
      const poster = card.querySelector('.example-poster');
      const titleEl = card.querySelector('strong');
      const label = card.querySelector('small');
      if (!poster) return;
      poster.replaceChildren();
      card.classList.remove('is-auto-looping');
      if (asset) {
        if (asset.mediaKind === 'video') {
          const vid = document.createElement('video');
          vid.src = asset.mediaUrl;
          vid.setAttribute('aria-label', asset.title);
          attachTenSecondAutoLoop(vid, card);
          poster.append(vid);
        } else {
          const img = document.createElement('img');
          img.src = asset.mediaUrl; img.alt = asset.title; img.loading = 'lazy';
          img.addEventListener('error', () => img.remove(), {once:true});
          poster.append(img);
        }
        if (titleEl && asset.title) titleEl.textContent = asset.title.slice(0, 56);
        if (!card.closest('[aria-hidden=true]')) replacements++;
      } else if (titleEl && card.dataset.originalTitle) {
        titleEl.textContent = card.dataset.originalTitle;
      }
      if (label) {
        const arrow = document.createElement('span'); arrow.textContent = '↗';
        label.replaceChildren(document.createTextNode((asset?.caption || card.dataset.originalLabel).slice(0, 40)), arrow);
      }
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
      // Keep a playing video running when the same media is reloaded on focus.
      if (url === item.url) return;
      item.url = url;
      const previous = item.media.querySelector('video');
      if (previous && videoObserver) videoObserver.unobserve(previous);
      item.card.classList.remove('is-auto-looping');
      if (!asset) {
        item.media.innerHTML = item.fallback;
        return;
      }
      const restore = () => {
        if (item.url !== url) return;
        item.card.classList.remove('is-auto-looping');
        item.media.innerHTML = item.fallback;
      };
      let element;
      if (asset.mediaKind === 'video') {
        element = document.createElement('video');
        element.src = url;
        element.setAttribute('aria-hidden', 'true');
        attachTenSecondAutoLoop(element, item.card);
      } else {
        element = document.createElement('img');
        element.src = url;
        element.alt = '';
      }
      element.addEventListener('error', restore, {once: true});
      item.media.replaceChildren(element);
    });
  }

  function applyLandingMedia(media) {
    if (!Array.isArray(media)) return;
    landingMedia = media;
    render(document.querySelector('[data-category][aria-pressed=true]')?.dataset.category || 'learn');
    renderThumbnails(media);
    renderHeroCards(media);
    landingSlots.forEach(element => {
      element.innerHTML = originalLandingSlots.get(element.dataset.landingSlot);
      element.classList.remove('has-admin-media', 'is-auto-looping');
      const asset = media.find(item => item.slot === element.dataset.landingSlot && item.mediaUrl);
      if (asset) renderLandingSlot(asset, element);
    });
    landingBackgrounds.forEach(element => {
      element.classList.remove('has-admin-background');
      element.style.removeProperty('--admin-background-image');
      element.querySelector('.landing-background-video')?.remove();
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
