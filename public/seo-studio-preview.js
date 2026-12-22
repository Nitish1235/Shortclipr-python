(() => {
  const GENRE_META = {
    documentary: {
      style: 'Animated Map & Timeline Vector',
      voice: 'Deepgram Flux · Documentary Narrator',
      hookVisual: 'Zoom-in vector map highlight + date callout',
      midVisual: 'Animated route path with crisp waypoint labels',
      endVisual: 'Full-scale timeline recap + smooth loop frame',
    },
    educational: {
      style: 'Crisp Diagram & Explainer Motion',
      voice: 'Deepgram Flux · Clear Explainer Voice',
      hookVisual: 'High-contrast visual question + diagram reveal',
      midVisual: 'Step-by-step labeled vector cutaway & arrows',
      endVisual: 'One-line visual rule + rewatchable closing beat',
    },
    comic: {
      style: 'Expressive Comic Rig & Panel Motion',
      voice: 'Deepgram Flux · Multi-Character Cast',
      hookVisual: 'Close-up character reaction at peak conflict',
      midVisual: 'Snappy 2-character banter with dynamic poses',
      endVisual: 'Deadpan visual punchline + caption pop',
    },
    anime_more: {
      style: 'Atmospheric 2.5D Storyboard Cinema',
      voice: 'Deepgram Flux · Cinematic Storyteller',
      hookVisual: 'Moody establishing frame + mysterious clue',
      midVisual: 'Layered parallax motion & rising tension beat',
      endVisual: 'Twist reveal echoing the opening visual',
    },
    ai_auto: {
      style: 'AI Auto · Best-Fit Vector Motion',
      voice: 'Deepgram Flux · Auto-Cast Studio Voice',
      hookVisual: 'Scroll-stopping visual contrast in frame 1',
      midVisual: 'Clean animated diagram & synced word captions',
      endVisual: 'Crisp payoff + seamless 9:16 rewatch loop',
    },
  };

  function cleanTopic(raw) {
    return raw.trim().replace(/\s+/g, ' ').slice(0, 220);
  }

  function escapeText(s) {
    return s.replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  }

  function renderPreview(launcher, promptText, genre, src) {
    const topic = cleanTopic(promptText);
    if (!topic) return;
    const meta = GENRE_META[genre] || GENRE_META.ai_auto;
    const shortTopic = topic.length > 96 ? `${topic.slice(0, 93)}...` : topic;
    const studioUrl = `/studio/create?prompt=${encodeURIComponent(topic)}&genre=${encodeURIComponent(genre)}${src ? `&src=${encodeURIComponent(src)}` : ''}`;

    let box = launcher.querySelector('.sc-preview-card');
    if (!box) {
      box = document.createElement('div');
      box.className = 'sc-preview-card';
      box.setAttribute('aria-live', 'polite');
      launcher.appendChild(box);
    }

    box.innerHTML = `
      <div class="sc-preview-head">
        <div>
          <span class="sc-preview-badge">✦ INSTANT 9:16 STORYBOARD PREVIEW</span>
          <strong>${escapeText(shortTopic)}</strong>
        </div>
        <span class="sc-preview-meta">${escapeText(meta.style)}</span>
      </div>
      <div class="sc-preview-scenes">
        <div class="sc-preview-scene">
          <span>00–03s · HOOK</span>
          <b>${escapeText(meta.hookVisual)}</b>
          <p>Opens immediately on your core hook with synced bold captions—zero slow intro.</p>
        </div>
        <div class="sc-preview-scene">
          <span>03–22s · CORE MOTION</span>
          <b>${escapeText(meta.midVisual)}</b>
          <p>Our fastest 60-second AI animation model keeps every label, number, and character sharp—fully ready to post.</p>
        </div>
        <div class="sc-preview-scene">
          <span>22–30s · PAYOFF</span>
          <b>${escapeText(meta.endVisual)}</b>
          <p>${escapeText(meta.voice)} · Ready to download as 1080×1920 HD MP4.</p>
        </div>
      </div>
      <div class="sc-preview-foot">
        <span>No timeline editing · Renders in ~3–4 min in cloud studio</span>
        <a class="sc-preview-cta" href="${studioUrl}">Render Full HD MP4 in Studio →</a>
      </div>
    `;
    box.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }

  document.addEventListener('DOMContentLoaded', () => {
    const launchers = document.querySelectorAll('.sc-inline-launcher');
    launchers.forEach((launcher) => {
      const form = launcher.querySelector('.sc-inline-form');
      const input = form?.querySelector('input[name="prompt"]');
      const genreInput = form?.querySelector('input[name="genre"]');
      const srcInput = form?.querySelector('input[name="src"]');
      const genre = genreInput?.value || 'ai_auto';
      const src = srcInput?.value || location.pathname.replace(/^\/|\/$/g, '').replace(/\//g, '-');

      if (form && input) {
        form.addEventListener('submit', (event) => {
          const val = cleanTopic(input.value);
          if (!val) return;
          // First click reveals instant storyboard preview; user then clicks "Render Full HD MP4"
          if (!launcher.dataset.previewShown || launcher.dataset.lastPrompt !== val) {
            event.preventDefault();
            launcher.dataset.previewShown = '1';
            launcher.dataset.lastPrompt = val;
            renderPreview(launcher, val, genre, src);
          }
        });
      }

      launcher.querySelectorAll('.sc-inline-chip').forEach((chip) => {
        chip.addEventListener('click', (event) => {
          const href = chip.getAttribute('href') || '';
          const url = new URL(href, location.origin);
          const chipPrompt = url.searchParams.get('prompt');
          if (!chipPrompt || !input) return;
          event.preventDefault();
          input.value = chipPrompt;
          launcher.dataset.previewShown = '1';
          launcher.dataset.lastPrompt = cleanTopic(chipPrompt);
          renderPreview(launcher, chipPrompt, url.searchParams.get('genre') || genre, src);
        });
      });
    });
  });
})();
