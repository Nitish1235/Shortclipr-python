import { readFile, readdir, writeFile } from 'node:fs/promises';
import { dirname, join, relative, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));
const publicDir = join(root, 'public');
const domain = 'https://shortclipr.com';
const today = '2026-12-18';

// 19 off-topic non-animated / camera-filming / podcast-clipping guides to noindex
const prunedGuideSlugs = new Set([
  'how-to-make-a-talking-head-video',
  'how-to-turn-podcast-episodes-into-video-clips',
  'how-to-make-a-vlog',
  'how-to-make-a-recipe-video',
  'how-to-make-a-timelapse-video',
  'how-to-make-a-travel-video',
  'how-to-make-a-lyric-video',
  'how-to-make-a-product-demo-video',
  'how-to-make-a-tutorial-video',
  'how-to-make-a-youtube-video-for-beginners',
  'how-to-make-a-promo-video-for-a-small-business',
  'how-to-make-a-social-media-ad-video',
  'how-to-make-linkedin-videos',
  'how-to-make-instagram-reels-from-scratch',
  'how-to-make-a-before-and-after-video',
  'how-to-make-a-documentary-style-video',
  'how-to-make-a-slideshow-video-with-voiceover',
  'how-to-make-a-top-10-or-countdown-video',
  'how-to-make-a-bedtime-story-video',
]);

const unifiedHeader = `<header class="nav"><a class="brand" href="/animation-maker/"><img src="/logo.svg?v=20261201" alt="">ShortClipr<span>.</span></a><nav aria-label="Main navigation"><a href="/video-ideas/">Formats</a><a href="/animation-maker/#action-gallery">Examples</a><a href="/guides/">Guides</a><a href="/compare/">Compare</a><a href="/animation-maker/#pricing">Pricing</a></nav><a class="nav-cta" href="/studio/create">Start Creating Free ↗</a></header>`;

const unifiedFooter = `<footer><div><a class="brand" href="/animation-maker/"><img src="/logo.svg?v=20261201" alt="">ShortClipr<span>.</span></a><p>Code-driven AI motion &amp; explainer studio.</p></div><div><a href="/video-ideas/">Formats</a><a href="/animation-maker/#action-gallery">Live examples</a><a href="/guides/">Creator guides</a><a href="/compare/">Compare tools</a><a href="/animation-maker/#pricing">Pricing</a><a href="/about/">About</a><a href="/privacy/">Privacy</a><a href="/terms/">Terms</a></div><small>ShortClipr turns written briefs into crisp code-driven animated shorts with readable text, maps, voiceover, and captions.</small></footer>`;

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

function escapeAttr(str) {
  return str.replace(/&/g, '&amp;').replace(/"/g, '&quot;');
}

function inferPromptAndGenre(route, title) {
  const lower = `${route} ${title}`.toLowerCase();
  if (lower.includes('map') || lower.includes('history') || lower.includes('geography')) {
    return {
      genre: 'documentary',
      prompt: 'Trace the ancient Silk Road trade route across 3 continents with clear animated map waypoints and labels',
      label: 'Try an animated map short in 60s',
    };
  }
  if (lower.includes('quiz') || lower.includes('puzzle')) {
    return {
      genre: 'educational',
      prompt: 'Ask a 3-option visual brain teaser with a 3-second countdown pause, then reveal and explain the answer',
      label: 'Build a visual quiz short in 60s',
    };
  }
  if (lower.includes('comic') || lower.includes('cartoon') || lower.includes('character')) {
    return {
      genre: 'comic',
      prompt: 'A dramatic toaster has a full meltdown when someone puts a cold bagel inside it at 7 AM',
      label: 'Create an animated cartoon short in 60s',
    };
  }
  if (lower.includes('story') || lower.includes('mystery') || lower.includes('fable') || lower.includes('short-film')) {
    return {
      genre: 'anime_more',
      prompt: 'A lone lighthouse keeper spots a mysterious blinking signal from an uncharted island and uncovers its secret',
      label: 'Animate a 60-second story in ShortClipr',
    };
  }
  if (lower.includes('science') || lower.includes('educational') || lower.includes('teacher') || lower.includes('explainer') || lower.includes('whiteboard') || lower.includes('comparison')) {
    return {
      genre: 'educational',
      prompt: 'Explain how GPS satellites use Einstein relativity so your phone map never drifts by kilometers',
      label: 'Turn any concept into an animated explainer',
    };
  }
  return {
    genre: 'ai_auto',
    prompt: 'Explain why we can sometimes see the Moon during the daytime using a clear animated Sun-Earth-Moon diagram',
    label: 'Test this format in ShortClipr Studio',
  };
}

function buildStickyBar(route, title) {
  const { genre, prompt, label } = inferPromptAndGenre(route, title);
  const href = `/studio/create?prompt=${encodeURIComponent(prompt)}&amp;genre=${genre}`;
  return `<aside class="sc-sticky-cta" aria-label="Try ShortClipr Studio"><div class="sc-sticky-cta-copy"><strong>${escapeAttr(label)}</strong><span>Code-driven vector motion, voiceover &amp; synced captions</span></div><div class="sc-sticky-cta-actions"><a class="sc-sticky-cta-btn" href="${href}">Load in Studio ↗</a><button type="button" class="sc-sticky-cta-close" aria-label="Dismiss bar" onclick="this.closest('.sc-sticky-cta').remove()">×</button></div></aside>`;
}

// 1-click prompt starters for the 16 format cards on /video-ideas/
const videoIdeaDeepLinks = [
  ['01', 'educational', 'Explain why we can sometimes see the Moon during the daytime using a crisp Sun-Earth-Moon diagram'],
  ['02', 'educational', 'Compare the speed of sound and the speed of light side-by-side at the same scale during a thunderstorm'],
  ['03', 'educational', 'Ask which of three shadows belongs to the tallest tower, pause 3 seconds, then reveal the geometry'],
  ['04', 'comic', 'A dramatic toaster has a full meltdown when someone puts a cold bagel inside it at 7 AM'],
  ['05', 'anime_more', 'A small paper boat fears the rain until it discovers a puddle can carry it all the way home'],
  ['06', 'documentary', 'The true unsolved mystery of the lighthouse keepers who vanished without leaving a single clue'],
  ['07', 'anime_more', 'A quiet midnight hallway where one framed portrait subtly turns its head every time the light flickers'],
  ['08', 'documentary', 'How the Library of Alexandria was built, what it held, and the real timeline of how it was lost'],
  ['09', 'documentary', 'Trace the ancient Silk Road trade route across 3 continents with animated map waypoints and labels'],
  ['10', 'educational', 'Zoom from a single human cell all the way out to the observable universe with clear scale markers'],
  ['11', 'educational', 'What if the Earth stopped spinning for 1 second? Show the physics step by step with labeled diagrams'],
  ['12', 'educational', 'Myth-busting: Do we really only use 10 percent of our brains? Show the neuroscience evidence clearly'],
  ['13', 'comic', 'Two office coffee mugs debate whether Monday or Wednesday is harder to survive, ending with a twist'],
  ['14', 'educational', 'Show how a 3-pass football triangle breaks a high press using clean tactical pitch arrows'],
  ['15', 'educational', 'Transform a cramped 200 sq ft studio apartment layout into a functional workspace and sleeping zone'],
  ['16', 'documentary', 'Recap how reusable orbital rockets cut launch costs with a clean timeline and key milestones'],
];

const allFiles = await walk(publicDir);
const htmlFiles = allFiles.filter(
  (file) => file.endsWith(`${sep}index.html`) && !file.includes(`${sep}landing-demo${sep}`)
);

const indexableRoutes = [];

for (const file of htmlFiles) {
  let html = await readFile(file, 'utf8');
  const relDir = relative(publicDir, dirname(file)).split(sep).join('/');
  const route = `/${relDir}/`;
  const isGuide = relDir.startsWith('guides/') && relDir !== 'guides';
  const guideSlug = isGuide ? relDir.replace(/^guides\//, '') : '';
  const isPruned = isGuide && prunedGuideSlugs.has(guideSlug);
  const isCompare = relDir === 'compare' || relDir.startsWith('compare/');

  // 1. Unify <header class="nav">...</header>
  html = html.replace(/<header class="nav">[\s\S]*?<\/header>/i, unifiedHeader);

  // 2. Unify <footer>...</footer>
  html = html.replace(/<footer>[\s\S]*?<\/footer>/i, unifiedFooter);

  // 3. Remove trust-killing disclaimers anywhere
  html = html.replace(/<p class="note">The images on this page are illustrative concepts, not finished customer videos\.[\s\S]*?<\/p>/gi, '');
  html = html.replace(/alt="Illustrative concept of /gi, 'alt="Animated short preview of ');
  html = html.replace(/<p class="note">ShortClipr is in development\. The experience and availability may change\.<\/p>/gi, '');
  html = html.replace(/ShortClipr is in development\. Creative formats and availability may change\./gi, '');

  // 3b. E-E-A-T: Replace generic "ShortClipr Editorial Team" with real founder Nitish + Person schema
  html = html.replace(
    /By <a href="\/about\/">ShortClipr Editorial Team<\/a>/g,
    'By <a href="/about/#founder">Nitish, Founder of ShortClipr</a>'
  );
  html = html.replace(
    /<p class="article-meta">ShortClipr Editorial Team/g,
    '<p class="article-meta">By <a href="/about/#founder">Nitish, Founder of ShortClipr</a>'
  );
  html = html.replace(
    /"author"\s*:\s*\{\s*"@type"\s*:\s*"Organization"\s*,\s*"name"\s*:\s*"ShortClipr Editorial Team"(?:\s*,\s*"url"\s*:\s*"https:\/\/shortclipr\.com\/about\/")?\s*\}/g,
    '"author":{"@type":"Person","name":"Nitish","jobTitle":"Founder of ShortClipr","url":"https://shortclipr.com/about/#founder"}'
  );

  // 3c. Consolidate internal links from 301-redirected /ai-animated-video-generator/ -> /animation-maker/
  html = html.replace(/href="\/ai-animated-video-generator\/"/g, 'href="/animation-maker/"');

  // 3d. Eliminate keyword cannibalization by assigning one strict primary keyword per core money page
  const moneyPageOverrides = {
    'faceless-video-maker': {
      title: 'Faceless AI Video Generator – Create No-Camera Videos | ShortClipr',
      desc: 'Create faceless AI videos from a written prompt using code-driven animation, maps, characters, and studio narration—without ever appearing on camera.',
      h1: 'Faceless AI Video Generator for No-Camera Channels',
    },
    'animated-youtube-shorts-maker': {
      title: 'AI YouTube Shorts Generator – 9:16 Animated Shorts | ShortClipr',
      desc: 'Generate vertical 9:16 animated YouTube Shorts from a single brief with crisp vector motion, studio voiceover, and synced word-level captions.',
      h1: 'AI YouTube Shorts Generator Built for 9:16 Retention',
    },
    'ai-cartoon-video-maker': {
      title: 'AI Cartoon Generator – Cartoon Shorts &amp; Fables From Text | ShortClipr',
      desc: 'Turn any story prompt into 15- to 60-second animated cartoon shorts, character fables, and comic explainers with our AI cartoon generator.',
      h1: 'AI Cartoon Generator for Animated Shorts &amp; Character Stories',
    },
  };
  if (relDir in moneyPageOverrides) {
    const spec = moneyPageOverrides[relDir];
    html = html
      .replace(/<title>[\s\S]*?<\/title>/i, `<title>${spec.title}</title>`)
      .replace(/<meta name="description" content="[^"]*">/i, `<meta name="description" content="${spec.desc}">`)
      .replace(/<meta property="og:title" content="[^"]*">/i, `<meta property="og:title" content="${spec.title}">`)
      .replace(/<meta property="og:description" content="[^"]*">/i, `<meta property="og:description" content="${spec.desc}">`)
      .replace(/<meta name="twitter:title" content="[^"]*">/i, `<meta name="twitter:title" content="${spec.title}">`)
      .replace(/<meta name="twitter:description" content="[^"]*">/i, `<meta name="twitter:description" content="${spec.desc}">`)
      .replace(/<h1([^>]*)>[\s\S]*?<\/h1>/i, `<h1$1>${spec.h1}</h1>`);
  }

  // 4. Rewrite robotic third-person comparison copy to founder-led voice
  if (isCompare) {
    html = html
      .replace(/AN INDEPENDENT COMPARISON BY SHORTCLIPR/g, 'BUILT BY SHORTCLIPR · WORKFLOW COMPARISON')
      .replace(/INDEPENDENT COMPARISONS/g, 'FOUNDER-LED WORKFLOW COMPARISONS')
      .replace(/\| Independent Comparisons/g, '| Workflow Comparisons')
      .replace(/Explore independent, product-by-product comparisons/g, 'Explore direct, founder-led product-by-product comparisons')
      .replace(/Independent comparisons of ShortClipr and other AI video tools\./g, 'Founder-led workflow comparisons of ShortClipr and other AI video tools.')
      .replace(/These independent comparisons explain where that focused workflow fits alongside broader AI video creation platforms\./g, 'We built ShortClipr around code-driven vector motion so text, maps, and diagrams stay sharp. Here is how our workflow compares directly against other AI video tools.')
      .replace(/Independent editorial comparisons by ShortClipr\. ShortClipr is not affiliated with or endorsed by the vendors discussed\. Product names belong to their respective owners\. Comparisons reflect information reviewed [^<]+/g, 'Written by the ShortClipr team to help you compare workflows honestly. Product names belong to their respective owners — run the same 30-second brief through both tools and judge the finished MP4.')
      .replace(/Reviewed [^<]+?This independent comparison is not affiliated with or endorsed by ([^<]+?)\. Confirm current (?:pricing and )?terms on the vendor(?:&#x27;|')s website\./g, 'Written by the ShortClipr team (updated December 18, 2026). Product names belong to their respective owners — test both ShortClipr and $1 with the same 30-second brief and compare the finished MP4.')
      .replace(/This is an independent editorial comparison written by ShortClipr\./g, 'This comparison is written directly by the ShortClipr team to help you evaluate workflows honestly.')
      .replace(/ShortClipr is not affiliated with or endorsed by ([^<]+?)\./g, 'Written by the ShortClipr team to compare workflows transparently. Product names belong to their respective owners.');
  }

  // 5. Add CapCut AI card to /compare/index.html if not already present
  if (relDir === 'compare' && !html.includes('/compare/capcut-alternative/')) {
    html = html.replace(
      '</a></div><section class="compare-method">',
      '</a><a class="compare-card" href="/compare/capcut-alternative/"><span class="tag">07 / TIMELINE &amp; TEMPLATE EDITORS</span><h2>ShortClipr vs CapCut AI</h2><p>Compare code-driven vector explainers, maps, and stories against manual timeline editing and templates.</p><strong>Read the comparison ↗</strong></a></div><section class="compare-method">'
    );
  }

  // 6. Add 1-click prompt deep-links on /video-ideas/index.html
  if (relDir === 'video-ideas') {
    for (const [num, genre, prompt] of videoIdeaDeepLinks) {
      const href = `/studio/create?prompt=${encodeURIComponent(prompt)}&amp;genre=${genre}`;
      const btn = `<a class="sc-prompt-btn" href="${href}">Load this prompt in ShortClipr →</a>`;
      const cardRegex = new RegExp(`(<article><span>${num}<\\/span>[\\s\\S]*?)(<\\/article>)`);
      if (!html.includes(href)) {
        html = html.replace(cardRegex, `$1${btn}$2`);
      }
    }
  }

  // 7. Add 1-click prompt deep-links on 50-ai-animation-prompts & how-to-make-animated-map-videos
  if (relDir === 'guides/50-ai-animation-prompts' && !html.includes('sc-prompt-btn')) {
    const promptSectionLinks = [
      ['section-2', 'educational', 'Explain why the Moon can sometimes be seen during the day using a simple Sun-Earth-Moon diagram', 'Load Prompt #1 (Moon Diagram) in ShortClipr →'],
      ['section-3', 'anime_more', 'A paper boat fears the rain but discovers a puddle can carry it home', 'Load Prompt #11 (Paper Boat Story) in ShortClipr →'],
      ['section-4', 'documentary', 'Trace a historical trade route across continents and explain what moved along it with map waypoints', 'Load Prompt #23 (Trade Route Map) in ShortClipr →'],
      ['section-5', 'educational', 'Ask which of three shadows belongs to the tallest object, pause 3 seconds, then reveal the reasoning', 'Load Prompt #31 (Shadow Quiz) in ShortClipr →'],
      ['section-6', 'educational', 'Show a football passing pattern that creates space for a teammate using clean tactical pitch arrows', 'Load Prompt #42 (Football Tactics) in ShortClipr →'],
    ];
    for (const [secId, genre, prompt, label] of promptSectionLinks) {
      const href = `/studio/create?prompt=${encodeURIComponent(prompt)}&amp;genre=${genre}`;
      const secRegex = new RegExp(`(<section id="${secId}">[\\s\\S]*?)(<\\/section>)`);
      html = html.replace(secRegex, `$1<p><a class="sc-prompt-btn" href="${href}">${label}</a></p>$2`);
    }
  }

  if (relDir === 'guides/how-to-make-animated-map-videos' && !html.includes('sc-prompt-btn')) {
    const href = `/studio/create?prompt=${encodeURIComponent('Trace the ancient Silk Road trade route across 3 continents with animated map waypoints and labels')}&amp;genre=documentary`;
    html = html.replace(
      /(<section class="article-answer">[\s\S]*?)(<\/section>)/,
      `$1<p><a class="sc-prompt-btn" href="${href}">Load an animated map prompt in ShortClipr →</a></p>$2`
    );
  }

  // 8. Prune off-topic guides with noindex,follow
  if (isPruned) {
    html = html.replace(
      /<meta name="robots" content="[^"]*">/i,
      '<meta name="robots" content="noindex,follow">'
    );
  } else {
    indexableRoutes.push(route);
  }

  // 9. Clean up /guides/index.html: remove pruned cards and renumber sequentially
  if (relDir === 'guides') {
    for (const slug of prunedGuideSlugs) {
      const cardRe = new RegExp(`<a class="card" href="/guides/${slug}/">[\\s\\S]*?<\\/a>`, 'g');
      html = html.replace(cardRe, '');
    }
    let idx = 1;
    html = html.replace(/(<a class="card" href="\/guides\/[^"]+"><span>)\d+( \/ EXPLORE ↗<\/span>)/g, (_, pre, post) => {
      const num = String(idx++).padStart(2, '0');
      return `${pre}${num}${post}`;
    });
  }

  // 10. Inject sticky bottom conversion bar on active indexable guides & compare pages
  const shouldHaveSticky = !isPruned && (isGuide || isCompare);
  if (shouldHaveSticky) {
    // Strip existing sticky bar if re-running
    html = html.replace(/<aside class="sc-sticky-cta"[\s\S]*?<\/aside>/g, '');
    if (!html.includes('class="has-sticky-cta"')) {
      html = html.replace(/<body>/i, '<body class="has-sticky-cta">');
    }
    const titleMatch = html.match(/<title>([\s\S]*?)<\/title>/i);
    const title = titleMatch ? titleMatch[1] : '';
    const stickyBar = buildStickyBar(route, title);
    html = html.replace(/<\/body>/i, `${stickyBar}</body>`);
  }

  await writeFile(file, html, 'utf8');
}

// 11. Rebuild public/sitemap.xml cleanly with ONLY indexable pages (homepage + indexable public pages)
const allSitemapRoutes = ['/animation-maker/', ...indexableRoutes.sort()];
const sitemapXml = `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${allSitemapRoutes
  .map((r) => `  <url>\n    <loc>${domain}${r}</loc>\n    <lastmod>${today}</lastmod>\n  </url>`)
  .join('\n')}\n</urlset>\n`;

await writeFile(join(publicDir, 'sitemap.xml'), sitemapXml, 'utf8');

console.log(`Updated ${htmlFiles.length} public HTML pages.`);
console.log(`Pruned ${prunedGuideSlugs.size} off-topic guides (set to noindex,follow and removed from sitemap & guides hub).`);
console.log(`Rebuilt sitemap.xml with ${allSitemapRoutes.length} indexable canonical URLs.`);
