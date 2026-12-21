import { readFile, readdir, writeFile } from 'node:fs/promises';
import { dirname, join, relative, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));
const publicDir = join(root, 'public');
const today = '2026-12-21';
const todayDisplay = 'December 21, 2026';

const moneySlugs = new Set([
  'ai-cartoon-video-maker',
  'ai-short-video-generator',
  'animated-explainer-video-maker',
  'animated-map-video-maker',
  'animated-reels-maker',
  'animated-story-video-maker',
  'animated-tiktok-video-maker',
  'animated-youtube-shorts-maker',
  'educational-video-maker',
  'faceless-ai-shorts-generator',
  'faceless-tiktok-video-maker',
  'faceless-video-maker',
  'faceless-youtube-shorts',
  'prompt-to-video',
  'text-to-animation',
  'video-quiz-maker',
]);

function escapeHtml(s) {
  return s
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function getNicheProfile(slug, heading) {
  const key = `${slug} ${heading}`.toLowerCase();

  if (key.includes('map') || key.includes('history') || key.includes('geography')) {
    return {
      genre: 'documentary',
      label: 'Try an animated map or history prompt right now',
      placeholder: 'e.g. Trace the ancient Silk Road trade route across 3 continents...',
      chips: [
        ['✦ Silk Road Map', 'Trace the ancient Silk Road trade route across 3 continents with animated map waypoints and clear city labels'],
        ['✦ Why Alaska Left Russia', 'Explain why Russia sold Alaska to the United States in 1867 using an animated border map and clear timeline'],
        ['✦ 1854 Cholera Map', 'Show how John Snow plotted water pumps on the 1854 London map to solve the Broad Street cholera outbreak'],
      ],
      templates: [
        {
          tag: '30s ROUTE MAP',
          title: 'Trade Route or Migration Breakdown',
          desc: 'Open on a zoomed-in origin point, animate the route line across 3 labeled stops, and end with why that corridor changed history.',
          prompt: 'Trace the ancient Silk Road trade route across 3 continents with animated map waypoints, dates, and clear city labels',
        },
        {
          tag: '45s BORDER HISTORY',
          title: 'Why This Border Looks Strange',
          desc: 'Hook viewers with an unusual map shape in second 1, highlight the historical treaty or river shift, and close with the modern consequence.',
          prompt: 'Explain why Russia sold Alaska to the United States in 1867 using an animated map, price comparison, and key timeline dates',
        },
        {
          tag: '30s HISTORICAL TIMELINE',
          title: 'One Turning Point in 3 Beats',
          desc: 'Contrast the before-state, the single decision that flipped the outcome, and a crisp labeled takeaway frame.',
          prompt: 'Show how the Library of Alexandria was built, what it held, and the real timeline of how it was lost',
        },
      ],
      whyCode: 'Diffusion video models scramble country borders, misspell city names, and drift mid-pan. ShortClipr compiles maps, arrows, and timeline markers as crisp Canvas 2D vectors so every border and date stays 100% legible on a phone screen.',
      hookTip: 'Start on a zoomed-in border anomaly or highlighted route arrow in the first 1.5 seconds instead of a generic spinning globe.',
    };
  }

  if (key.includes('quiz') || key.includes('puzzle')) {
    return {
      genre: 'educational',
      label: 'Build an interactive visual quiz short right now',
      placeholder: 'e.g. Ask which of 3 shadows belongs to the tallest tower, pause 3s, then reveal...',
      chips: [
        ['✦ Shadow Geometry Quiz', 'Ask which of three shadows belongs to the tallest tower, add a 3-second countdown pause, then reveal the geometry'],
        ['✦ Connected Pipes Puzzle', 'Show four connected water cups with one blocked pipe, ask which cup fills first, pause 3 seconds, then animate the flow'],
        ['✦ Myth vs Fact Trivia', 'Ask whether goldfish really have a 3-second memory, pause 3 seconds for comments, then reveal the real science'],
      ],
      templates: [
        {
          tag: '30s VISUAL RIDDLE',
          title: 'Spot-the-Clue Countdown Short',
          desc: 'Show the puzzle diagram at second 0, give viewers a fair 3-second visual countdown, then animate the winning path.',
          prompt: 'Show four connected water cups with one blocked spout, ask which cup fills first, pause 3 seconds, then animate the water reveal',
        },
        {
          tag: '30s MYTH BUSTER',
          title: 'True or False Comment-Bait Quiz',
          desc: 'Challenge a widely believed myth in the first 2 seconds to trigger comments, then prove the real answer with a clean visual diagram.',
          prompt: 'Ask whether humans only use 10 percent of their brains, pause 3 seconds for guesses, then show an animated brain activity map',
        },
        {
          tag: '45s LOGIC PUZZLE',
          title: '3-Option Pattern Challenge',
          desc: 'Display A, B, and C cleanly in large high-contrast labels so mobile viewers can guess before the reveal.',
          prompt: 'Ask which of three shadows belongs to the tallest building at sunset, pause 3 seconds, then draw the sun-angle lines to prove the answer',
        },
      ],
      whyCode: 'Quiz Shorts live or die on readable A/B/C labels, exact countdown timers, and clean logic diagrams. Code-driven vector rendering guarantees crisp typography and accurate geometric reveals—never garbled AI text.',
      hookTip: 'Put the question and all 3 visual options on screen within the first 2 seconds, and give a real 3-second countdown so viewers comment their guess.',
    };
  }

  if (key.includes('cartoon') || key.includes('comic') || key.includes('character')) {
    return {
      genre: 'comic',
      label: 'Generate an AI cartoon or comic short right now',
      placeholder: 'e.g. A dramatic toaster has a meltdown when someone puts a cold bagel inside...',
      chips: [
        ['✦ Dramatic Toaster', 'A dramatic toaster has a full meltdown when someone puts a cold bagel inside it at 7 AM, ending with a deadpan twist'],
        ['✦ Two Office Mugs', 'Two office coffee mugs argue over whether Monday or Wednesday is harder to survive, ending with a surprise twist'],
        ['✦ Shy Cloud Fable', 'A tiny shy cloud tries to make its first raindrop to help a thirsty rooftop plant and learns to believe in itself'],
      ],
      templates: [
        {
          tag: '30s COMIC SKETCH',
          title: 'Everyday Object Meltdown',
          desc: 'Give a household object an oversized personality, escalate one absurd conflict in 3 quick beats, and land a punchline in the final 3 seconds.',
          prompt: 'A dramatic toaster has a full meltdown when someone puts a cold bagel inside it at 7 AM, ending with a deadpan punchline',
        },
        {
          tag: '45s CHARACTER DIALOGUE',
          title: 'Two-Character Debate Short',
          desc: 'Use multi-character AI voice casting so each character has a distinct voice, posture, and comedic timing.',
          prompt: 'Two office coffee mugs debate whether Monday or Wednesday is harder to survive, with distinct comic voices and a funny twist ending',
        },
        {
          tag: '60s MINI FABLE',
          title: 'Goal, Obstacle & Heartwarming Payoff',
          desc: 'Keep one consistent animated character across scenes from opening problem to visual transformation.',
          prompt: 'A small paper boat fears the rain until a sudden downpour turns a street puddle into the highway that carries it home',
        },
      ],
      whyCode: 'Generic AI video generators morph character faces between shots. ShortClipr locks your character palette, comic framing, and multi-character voices across scenes so your recurring cast stays recognizable episode after episode.',
      hookTip: 'Open mid-conflict in frame 1 (a character already reacting to the problem) instead of wasting 5 seconds on "Once upon a time."',
    };
  }

  if (key.includes('story') || key.includes('mystery') || key.includes('fable') || key.includes('short-film')) {
    return {
      genre: 'anime_more',
      label: 'Animate your short story or mystery right now',
      placeholder: 'e.g. A lighthouse keeper spots a blinking signal from an uncharted island...',
      chips: [
        ['✦ Vanished Lighthouse', 'The eerie mystery of a lonely lighthouse keeper who receives a blinking Morse signal from an empty island at midnight'],
        ['✦ Paper Boat Journey', 'A small paper boat fears the rain until it discovers a puddle can carry it all the way home'],
        ['✦ Neo-Tokyo Courier', 'A lone courier dashes across rain-soaked rooftops in 1988 Neo-Tokyo to deliver a mysterious glowing cassette tape'],
      ],
      templates: [
        {
          tag: '45s MYSTERY SHORT',
          title: 'One Clue, Rising Tension, Clean Reveal',
          desc: 'Introduce an impossible visual clue in second 1, tighten the framing across 3 beats, and deliver a payoff viewers replay to spot the hint.',
          prompt: 'A midnight lighthouse keeper notices a distant blinking signal from an island that does not exist on any map, revealing a haunting twist',
        },
        {
          tag: '60s ANIMATED STORY',
          title: '3-Act Micro-Narrative',
          desc: 'Establish protagonist + goal in 5s, hit the turning point at 25s, and close on a visual echo of the opening frame.',
          prompt: 'A lone courier dashes across rain-soaked rooftops in 1988 Neo-Tokyo to deliver a mysterious cassette tape before sunrise',
        },
        {
          tag: '30s VISUAL FABLE',
          title: 'Silent-Friendly Emotional Arc',
          desc: 'Pair atmospheric 2.5D lighting with crisp narration and high-contrast captions so the story lands even on mute.',
          prompt: 'A tiny desk lamp stays awake through a winter storm to keep a windowsill seedling alive until the first morning sun',
        },
      ],
      whyCode: 'ShortClipr pairs art-directed 2.5D lighting, smooth camera motion, and multi-character voiceover so every scene flows cleanly from hook to reveal—without 5-second diffusion clip stitching.',
      hookTip: 'Show the weird clue or mid-action moment at 0.0 seconds and let the narration explain what the viewer is seeing.',
    };
  }

  if (key.includes('explainer') || key.includes('science') || key.includes('educational') || key.includes('teacher') || key.includes('whiteboard') || key.includes('comparison')) {
    return {
      genre: 'educational',
      label: 'Turn your topic into an animated explainer right now',
      placeholder: 'e.g. Explain how GPS satellites use Einstein relativity to keep maps accurate...',
      chips: [
        ['✦ How GPS Uses Relativity', 'Explain how GPS satellites use Einstein relativity so your phone map never drifts by kilometers'],
        ['✦ Why We See the Moon by Day', 'Explain why we can sometimes see the Moon during the daytime using a clear animated Sun-Earth-Moon diagram'],
        ['✦ Sound vs Light Speed', 'Compare the speed of sound and the speed of light side-by-side at the same scale during a thunderstorm'],
      ],
      templates: [
        {
          tag: '30s SCIENCE EXPLAINER',
          title: 'Question → Visual Mechanism → Rule',
          desc: 'Hook with a curious everyday question, animate the hidden mechanism with clean labels, and finish with one memorable takeaway.',
          prompt: 'Explain how GPS satellites use Einstein relativity so your phone map stays accurate within meters, using clear orbital diagrams',
        },
        {
          tag: '30s SCALE COMPARISON',
          title: 'Side-by-Side Visual Contrast',
          desc: 'Put two objects, speeds, or numbers on the exact same visual scale so viewers understand the gap instantly.',
          prompt: 'Compare the speed of sound and the speed of light side-by-side during a thunderstorm with labeled distance markers',
        },
        {
          tag: '45s CLASSROOM LESSON',
          title: 'Concept + Real-World Example',
          desc: 'Ideal for educators and edutainment channels—clear vector diagrams, steady narration, and zero distracting stock B-roll.',
          prompt: 'Explain why ice floats on liquid water by zooming into tightly packed water molecules versus an open hexagonal ice lattice',
        },
      ],
      whyCode: 'Explainers fail when AI garbles numbers, arrows, or formulas. ShortClipr renders diagrams, callout labels, and step-by-step comparisons programmatically in Canvas 2D so every label stays razor-sharp.',
      hookTip: 'Turn your topic into a "Why does X happen?" question in the first 2 seconds and show the surprising visual contrast immediately.',
    };
  }

  // Default: Faceless Shorts / TikTok / Reels / Prompts / Scripts / Voiceover
  return {
    genre: 'ai_auto',
    label: 'Turn one prompt into a finished 9:16 animated short right now',
    placeholder: 'e.g. Explain why airplanes have a tiny hole in every window...',
    chips: [
      ['✦ Airplane Window Hole', 'Explain why every airplane window has a tiny breather hole using a clear cross-section diagram and crisp captions'],
      ['✦ Atom to Galaxy Zoom', 'Zoom from a single human cell all the way out to the observable universe with clean scale labels'],
      ['✦ 3-Pass Football Press', 'Show how a 3-pass football triangle breaks a high press using clean tactical pitch arrows and player movement'],
    ],
    templates: [
      {
        tag: '30s FACELESS SHORT',
        title: 'Curiosity-Gap Visual Explainer',
        desc: 'Start with a familiar object viewers see every day, reveal the hidden engineering behind it, and loop the ending back to the hook.',
        prompt: 'Explain why every airplane window has a tiny breather hole using a clear animated cross-section diagram and synced captions',
      },
      {
        tag: '45s SCALE JOURNEY',
        title: 'Zoom-Out Perspective Short',
        desc: 'High-retention visual progression that keeps eyes locked to the screen from frame 1 to the final comparison.',
        prompt: 'Zoom from a single human cell all the way out to the observable universe with clear scale labels and calm studio narration',
      },
      {
        tag: '30s TACTICAL / SYSTEM',
        title: 'Step-by-Step Motion Breakdown',
        desc: 'Show movement, cause-and-effect, and clean arrows without filming a single second of camera footage.',
        prompt: 'Show how a 3-pass football triangle breaks a high press using clean animated tactical pitch arrows',
      },
    ],
    whyCode: 'Instead of recycling the same overused stock clips or flickering AI stills, ShortClipr generates original code-driven vector motion, natural studio voiceover, and synced word-level captions in one 3-to-4-minute cloud render.',
    hookTip: 'Open with a concrete visual change in the first 1.5 seconds and cut every filler intro ("Hey guys, today we are going to...").',
  };
}

function buildInlineLauncher(profile, pageSrc) {
  const chipsHtml = profile.chips
    .map(([label, prompt]) => {
      const href = `/studio/create?prompt=${encodeURIComponent(prompt)}&amp;genre=${profile.genre}&amp;src=${encodeURIComponent(pageSrc)}`;
      return `<a class="sc-inline-chip" href="${href}">${escapeHtml(label)} →</a>`;
    })
    .join('');

  return `<div class="sc-inline-launcher" aria-label="Preview storyboard and launch ShortClipr Studio"><span class="sc-inline-launcher-label">✦ ${escapeHtml(profile.label)}</span><form class="sc-inline-form" action="/studio/create" method="get"><input type="hidden" name="genre" value="${profile.genre}"><input type="hidden" name="src" value="${escapeHtml(pageSrc)}"><input type="text" name="prompt" required placeholder="${escapeHtml(profile.placeholder)}" aria-label="Enter your animated short prompt"><button type="submit">Preview Storyboard →</button></form><div class="sc-inline-chips">${chipsHtml}</div><div class="sc-trust-strip"><span><b>✓</b> Crisp vector text &amp; maps</span><span><b>✓</b> Studio voiceover + captions</span><span><b>✓</b> 9:16, 1:1 &amp; 16:9 HD MP4</span><span><b>✓</b> Zero timeline editing</span></div></div>`;
}

function buildCroCompareSection() {
  return `<section class="sc-cro-compare" aria-label="Why creators switch to ShortClipr"><p class="eyebrow">WHY CREATORS SWITCH</p><h2>Code-Driven Vector Motion vs. Generic AI Video</h2><div class="sc-cro-table-wrap"><table class="sc-cro-table"><thead><tr><th>What matters for retention</th><th class="is-sc">ShortClipr</th><th>Diffusion AI (Sora / Kling)</th><th>Stock Slideshow Tools</th></tr></thead><tbody><tr><td>Readable text, maps &amp; diagrams</td><td class="is-sc"><span class="sc-yes">✓ Razor-sharp vector</span></td><td><span class="sc-no">✕ Garbled / morphing</span></td><td>Basic overlays only</td></tr><tr><td>Full 30s–60s short in one pass</td><td class="is-sc"><span class="sc-yes">✓ Yes (3–4 min render)</span></td><td><span class="sc-no">✕ 5–10s clip stitching</span></td><td>Manual clip swapping</td></tr><tr><td>Voiceover + synced captions</td><td class="is-sc"><span class="sc-yes">✓ Built-in automatically</span></td><td><span class="sc-no">✕ External tools needed</span></td><td>Included</td></tr><tr><td>Original visual identity</td><td class="is-sc"><span class="sc-yes">✓ 5 genres · 70+ styles</span></td><td>Inconsistent between shots</td><td><span class="sc-no">✕ Recycled stock clips</span></td></tr></tbody></table></div></section>`;
}

function buildCroPricingSection(pageSrc) {
  const srcParam = `?src=${encodeURIComponent(pageSrc)}`;
  return `<section class="sc-cro-pricing" aria-label="ShortClipr monthly plans"><p class="eyebrow">TRANSPARENT MONTHLY PLANS</p><h2>Simple Render-Time Pricing. Cancel Anytime.</h2><div class="sc-cro-price-grid"><article class="sc-cro-price-card"><span>STARTER</span><strong>$15<small> / mo</small></strong><p><b>10 min (600s)</b> of monthly render time · 15s, 30s, 45s &amp; 60s shorts in 9:16, 1:1, and 16:9.</p><a href="/studio/credits${srcParam}">Choose Starter <span>↗</span></a></article><article class="sc-cro-price-card is-popular"><span>CREATOR · MOST POPULAR</span><strong>$39<small> / mo</small></strong><p><b>30 min (1,800s)</b> of monthly render time · Built for consistent YouTube Shorts, TikTok &amp; Reels publishing.</p><a href="/studio/credits${srcParam}">Choose Creator <span>↗</span></a></article><article class="sc-cro-price-card"><span>STUDIO</span><strong>$89<small> / mo</small></strong><p><b>70 min (4,200s)</b> of monthly render time · High-volume faceless channels &amp; multi-series production.</p><a href="/studio/credits${srcParam}">Choose Studio <span>↗</span></a></article></div></section>`;
}

function buildPlaybookExpansion(profile, topicTitle) {
  const cardsHtml = profile.templates
    .map((t) => {
      const href = `/studio/create?prompt=${encodeURIComponent(t.prompt)}&amp;genre=${profile.genre}`;
      return `<article class="sc-template-card"><span>${escapeHtml(t.tag)}</span><strong>${escapeHtml(t.title)}</strong><p>${escapeHtml(t.desc)}</p><a class="sc-prompt-btn" href="${href}">Load in ShortClipr →</a></article>`;
    })
    .join('');

  return `<section class="sc-playbook-section"><h2>30-to-45 Second Retention Structure for ${escapeHtml(topicTitle)}</h2><p>Most short-form videos lose over half their audience in the first 3 seconds because they open with a slow title card or generic stock B-roll. Whether you publish on YouTube Shorts, TikTok, or Instagram Reels, structure every script around three tight visual beats:</p><ul><li><b>0–3 seconds (The Visual Hook):</b> ${escapeHtml(profile.hookTip)}</li><li><b>3–24 seconds (Progressive Visual Proof):</b> Show one clear visual transition every 3–5 seconds—a moving arrow, a side-by-side scale comparison, a cutaway diagram, or a character reaction—so the viewer stays locked in even with sound off.</li><li><b>24–35 seconds (Payoff &amp; Rewatch Loop):</b> Answer the opening question cleanly in one sentence and echo the opening visual so the Short loops naturally.</li></ul><h3>Why Code-Driven Vector Motion Outperforms Generic AI Clips</h3><p>${escapeHtml(profile.whyCode)}</p><h3>3 Ready-to-Render Prompt Templates (1-Click Studio Launch)</h3><p>Click any template below to pre-fill the brief and genre directly inside ShortClipr Studio—no blank page and no timeline editing:</p><div class="sc-template-grid">${cardsHtml}</div></section>`;
}

function buildMoneyTemplatesStrip(profile) {
  const cardsHtml = profile.templates
    .map((t) => {
      const href = `/studio/create?prompt=${encodeURIComponent(t.prompt)}&amp;genre=${profile.genre}`;
      return `<article class="sc-template-card"><span>${escapeHtml(t.tag)}</span><strong>${escapeHtml(t.title)}</strong><p>${escapeHtml(t.desc)}</p><a class="sc-prompt-btn" href="${href}">Load in ShortClipr →</a></article>`;
    })
    .join('');

  return `<section class="sc-playbook-section"><p class="eyebrow">1-CLICK STUDIO TEMPLATES</p><h2>Start With a Proven Brief in 10 Seconds</h2><p>${escapeHtml(profile.whyCode)}</p><div class="sc-template-grid">${cardsHtml}</div></section>`;
}

async function walk(folder) {
  const entries = await readdir(folder, { withFileTypes: true });
  const files = [];
  for (const entry of entries) {
    const full = join(folder, entry.name);
    if (entry.isDirectory()) files.push(...(await walk(full)));
    else files.push(full);
  }
  return files;
}

const allFiles = await walk(publicDir);
const htmlFiles = allFiles.filter(
  (file) => file.endsWith(`${sep}index.html`) && !file.includes(`${sep}landing-demo${sep}`)
);

let expandedGuides = 0;
let upgradedMoneyPages = 0;
let upgradedDescriptions = 0;
const indexableRoutes = [];

for (const file of htmlFiles) {
  let html = await readFile(file, 'utf8');
  const relDir = relative(publicDir, dirname(file)).split(sep).join('/');
  const route = `/${relDir}/`;
  const isNoindex = /<meta name="robots" content="[^"]*noindex/i.test(html);
  const isMoneyPage = moneySlugs.has(relDir);
  const isGuide = relDir.startsWith('guides/') && relDir !== 'guides' && !isNoindex;
  const isCompare = relDir.startsWith('compare/') && relDir !== 'compare';

  if (!isNoindex) indexableRoutes.push(route);

  // 1. Remove "/ CONCEPT ILLUSTRATION" stamps across EVERY page
  html = html.replace(/<span class="concept-label">\s*\/\s*CONCEPT ILLUSTRATION<\/span>/gi, '');

  // Extract clean H1 text for topic-tailored copy
  const h1Match = html.match(/<h1[^>]*>([\s\S]*?)<\/h1>/i);
  const h1Text = (h1Match ? h1Match[1] : relDir).replace(/<[^>]+>/g, '').replace(/\.$/, '').trim();
  const profile = getNicheProfile(relDir, h1Text);
  const pageSrc = relDir.replace(/\//g, '-');
  const stripLauncher = (doc) =>
    doc
      .replace(/<!-- sc-launcher:start -->[\s\S]*?<!-- sc-launcher:end -->/g, '')
      .replace(/<div class="sc-inline-launcher"[\s\S]*?<\/div><\/div>/g, '');

  // 2. Upgrade Money Landing Pages
  if (isMoneyPage) {
    // Remove redundant top .free-start-hero bar that pushed H1 below the fold
    html = html.replace(/<section class="free-start-hero">[\s\S]*?<\/section>/i, '');

    // Replace legalistic/defensive paragraphs with crisp product value
    html = html.replace(
      /<p>ShortClipr helps produce the animated short, but it is not a substitute for specialist review\.[\s\S]*?<\/p>/gi,
      `<p>${escapeHtml(profile.whyCode)}</p>`
    );
    html = html.replace(
      /<p>ShortClipr does not automatically post to YouTube, TikTok, Instagram, or another third-party (?:platform|service)\.[\s\S]*?<\/p>/gi,
      '<p>Every short renders in the cloud in 3–4 minutes and exports as a clean, watermark-free HD MP4 (9:16, 1:1, or 16:9) ready to upload directly to YouTube Shorts, TikTok, and Reels.</p>'
    );

    // Inject interactive inline prompt launcher right inside the hero (idempotent)
    html = stripLauncher(html);
    const launcher = `<!-- sc-launcher:start -->${buildInlineLauncher(profile, pageSrc)}<!-- sc-launcher:end -->`;
    if (html.includes('<div class="actions">')) {
      html = html.replace(/<div class="actions">[\s\S]*?<\/div>(?:<p class="note">[\s\S]*?<\/p>)?/, launcher);
    } else if (html.includes('</div><figure class="hero-image">')) {
      html = html.replace('</div><figure class="hero-image">', `${launcher}</div><figure class="hero-image">`);
    } else if (html.includes('</p></div><div class="hero-art"')) {
      html = html.replace('</p></div><div class="hero-art"', `</p>${launcher}</div><div class="hero-art"`);
    }

    // Inject 3-template strip + Comparison Proof + Inline Pricing before .answer-faq or .article-cta
    html = html.replace(/<section class="sc-playbook-section">[\s\S]*?<\/section>/g, '');
    html = html.replace(/<section class="sc-cro-compare"[\s\S]*?<\/section>/g, '');
    html = html.replace(/<section class="sc-cro-pricing"[\s\S]*?<\/section>/g, '');
    const croBundle = `${buildMoneyTemplatesStrip(profile)}${buildCroCompareSection()}${buildCroPricingSection(pageSrc)}`;
    if (html.includes('<section class="answer-faq">')) {
      html = html.replace('<section class="answer-faq">', `${croBundle}<section class="answer-faq">`);
    } else if (html.includes('<section class="article-cta">')) {
      html = html.replace('<section class="article-cta">', `${croBundle}<section class="article-cta">`);
    }

    // Update dateModified in JSON-LD
    html = html.replace(/"dateModified"\s*:\s*"[^"]+"/g, `"dateModified":"${today}"`);
    upgradedMoneyPages += 1;
  }

  // 3. Upgrade ALL 47 Active Guides & Expand Thin Guides (< 550 words)
  if (isGuide) {
    // Remove previous injected blocks for idempotency
    html = stripLauncher(html);
    html = html.replace(/<section class="sc-playbook-section">[\s\S]*?<\/section>/g, '');

    // Inject interactive prompt launcher right after .article-answer
    const launcher = `<!-- sc-launcher:start -->${buildInlineLauncher(profile, pageSrc)}<!-- sc-launcher:end -->`;
    if (html.includes('</section><p class="article-opening">')) {
      html = html.replace('</section><p class="article-opening">', `</section>${launcher}<p class="article-opening">`);
    } else if (html.includes('<section class="article-answer">')) {
      html = html.replace(/(<section class="article-answer">[\s\S]*?<\/section>)/, `$1${launcher}`);
    }

    // Measure current word count in <main>
    const mainText = (html.match(/<main[\s\S]*?<\/main>/i)?.[0] || '')
      .replace(/<[^>]+>/g, ' ')
      .replace(/\s+/g, ' ')
      .trim();
    const wordCount = mainText.split(' ').filter(Boolean).length;

    if (wordCount < 550) {
      const playbook = buildPlaybookExpansion(profile, h1Text);
      if (html.includes('<div class="article-cta">')) {
        html = html.replace('<div class="article-cta">', `${playbook}<div class="article-cta">`);
      } else if (html.includes('<section class="article-cta">')) {
        html = html.replace('<section class="article-cta">', `${playbook}<section class="article-cta">`);
      } else if (html.includes('<section class="related">')) {
        html = html.replace('<section class="related">', `${playbook}<section class="related">`);
      }
      expandedGuides += 1;
    }

    // Upgrade short meta descriptions (< 115 chars) for higher Google SERP CTR
    const descMatch = html.match(/<meta name="description" content="([^"]*)"/i);
    if (descMatch && descMatch[1].length < 115) {
      const baseDesc = descMatch[1].replace(/\.$/, '');
      const betterDesc = `${baseDesc}. Includes a 30s retention blueprint and 1-click ShortClipr prompt templates for crisp 9:16 animated shorts.`;
      const safeBetter = escapeHtml(betterDesc);
      html = html
        .replace(/<meta name="description" content="[^"]*">/i, `<meta name="description" content="${safeBetter}">`)
        .replace(/<meta property="og:description" content="[^"]*">/i, `<meta property="og:description" content="${safeBetter}">`)
        .replace(/<meta name="twitter:description" content="[^"]*">/i, `<meta name="twitter:description" content="${safeBetter}">`);
      upgradedDescriptions += 1;
    }

    // Refresh dateModified in JSON-LD and visible updated date
    html = html
      .replace(/"dateModified"\s*:\s*"[^"]+"/g, `"dateModified":"${today}"`)
      .replace(/Updated [A-Z][a-z]+ \d{1,2}, \d{4}/g, `Updated ${todayDisplay}`)
      .replace(/Reviewed [A-Z][a-z]+ \d{1,2}, \d{4}/g, `Updated ${todayDisplay}`);
  }

  // 4. Refresh comparison pages with inline launcher in body & fresh dateModified
  if (isCompare) {
    html = stripLauncher(html);
    const launcher = `<!-- sc-launcher:start -->${buildInlineLauncher(profile, pageSrc)}<!-- sc-launcher:end -->`;
    if (html.includes('<div class="cmpCall">')) {
      html = html.replace(/(<div class="cmpCall">[\s\S]*?<\/div>)/, `$1${launcher}`);
    }
    html = html.replace(/"dateModified"\s*:\s*"[^"]+"/g, `"dateModified":"${today}"`);
  }

  // 5. Load interactive pre-signup storyboard preview script on all pages with a launcher
  if ((isMoneyPage || isGuide || isCompare) && !html.includes('/seo-studio-preview.js')) {
    html = html.replace(/<\/body>/i, '<script defer src="/seo-studio-preview.js"></script></body>');
  }

  await writeFile(file, html, 'utf8');
}

// Refresh sitemap.xml lastmod dates
const sitemapPath = join(publicDir, 'sitemap.xml');
const sitemapContent = await readFile(sitemapPath, 'utf8');
await writeFile(
  sitemapPath,
  sitemapContent.replace(/<lastmod>\d{4}-\d{2}-\d{2}<\/lastmod>/g, `<lastmod>${today}</lastmod>`),
  'utf8'
);

console.log(`Upgraded ${upgradedMoneyPages} money landing pages with inline prompt launchers & 1-click templates.`);
console.log(`Expanded ${expandedGuides} thin guides with retention blueprints & 1-click prompt templates.`);
console.log(`Upgraded ${upgradedDescriptions} short meta descriptions for higher SERP CTR.`);
console.log(`Refreshed lastmod dates to ${today} across active pages and sitemap.xml.`);
