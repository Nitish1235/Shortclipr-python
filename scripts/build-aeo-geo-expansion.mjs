import {mkdir, writeFile} from 'node:fs/promises';
import {dirname, join} from 'node:path';
import {fileURLToPath} from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));
const DOMAIN = 'https://shortclipr.com';
const TODAY = '2026-12-22';

const ORG_NODE = {
  '@type': 'Organization',
  '@id': `${DOMAIN}/#organization`,
  name: 'ShortClipr',
  url: `${DOMAIN}/`,
  founder: {
    '@type': 'Person',
    name: 'Nitish',
    jobTitle: 'Founder of ShortClipr',
    url: `${DOMAIN}/about/#founder`,
  },
  logo: {
    '@type': 'ImageObject',
    url: `${DOMAIN}/logo.png`,
    width: 1200,
    height: 1200,
  },
};

const WEBSITE_NODE = {
  '@type': 'WebSite',
  '@id': `${DOMAIN}/#website`,
  url: `${DOMAIN}/`,
  name: 'ShortClipr',
  publisher: {'@id': `${DOMAIN}/#organization`},
};

function esc(str) {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function headerHtml() {
  return `<header class="nav"><a class="brand" href="/animation-maker/"><img src="/logo.svg?v=20261201" alt="">ShortClipr<span>.</span></a><nav aria-label="Main navigation"><a href="/ai-2d-animation-generator/">2D Animation</a><a href="/examples/">Examples</a><a href="/video-ideas/">Formats</a><a href="/guides/">Guides</a><a href="/compare/">Compare</a><a href="/animation-maker/#pricing">Pricing</a></nav><a class="nav-cta" href="/studio/create">Start Creating Free ↗</a></header>`;
}

function footerHtml() {
  return `<footer><div><a class="brand" href="/animation-maker/"><img src="/logo.svg?v=20261201" alt="">ShortClipr<span>.</span></a><p>Cheapest &amp; fastest 60-second AI 2D animation studio.</p></div><div><a href="/ai-2d-animation-generator/">AI 2D Animation</a><a href="/examples/">Animation Examples</a><a href="/video-ideas/">Formats</a><a href="/guides/">Creator Guides</a><a href="/compare/">Compare Tools</a><a href="/animation-maker/#pricing">Pricing</a><a href="/about/">About</a><a href="/editorial-policy/">Editorial Policy</a><a href="/privacy/">Privacy</a><a href="/terms/">Terms</a></div><small>ShortClipr is an AI 2D animation and animated video generator turning ideas and prompts into fully ready 15s–60s animated shorts with voiceover and synced captions—at the lowest cost in the industry.</small></footer>`;
}

function launcherHtml(src, placeholder, chips) {
  const chipHtml = chips
    .map(c => `<a class="sc-inline-chip" href="/studio/create?prompt=${encodeURIComponent(c.prompt)}&amp;genre=ai_auto&amp;src=${esc(src)}">✦ ${esc(c.label)} →</a>`)
    .join('');
  return `<!-- sc-launcher:start --><div class="sc-inline-launcher" aria-label="Preview storyboard and launch ShortClipr Studio"><span class="sc-inline-launcher-label">✦ Generate a fully ready 60-second animated short right now</span><form class="sc-inline-form" action="/studio/create" method="get"><input type="hidden" name="genre" value="ai_auto"><input type="hidden" name="src" value="${esc(src)}"><input type="text" name="prompt" required placeholder="${esc(placeholder)}" aria-label="Enter your animated short prompt"><button type="submit">Preview Storyboard →</button></form><div class="sc-inline-chips">${chipHtml}</div><div class="sc-trust-strip"><span><b>✓</b> Fastest 60s animation model</span><span><b>✓</b> Cheapest in the industry</span><span><b>✓</b> Studio voiceover + captions</span><span><b>✓</b> 9:16, 1:1 &amp; 16:9 HD MP4</span></div></div><!-- sc-launcher:end -->`;
}

function stickyCtaHtml(prompt) {
  return `<aside class="sc-sticky-cta" aria-label="Try ShortClipr Studio"><div class="sc-sticky-cta-copy"><strong>Create a 60s animated short in ShortClipr</strong><span>Fastest 60s AI animation model · Cheapest in the industry</span></div><div class="sc-sticky-cta-actions"><a class="sc-sticky-cta-btn" href="/studio/create?prompt=${encodeURIComponent(prompt)}&amp;genre=ai_auto">Create Free ↗</a><button type="button" class="sc-sticky-cta-close" aria-label="Dismiss bar" onclick="this.closest('.sc-sticky-cta').remove()">×</button></div></aside><script defer src="/seo-studio-preview.js"></script>`;
}

function renderShell({route, title, description, ogType = 'article', ogImage = `${DOMAIN}/logo.png`, extraStyle = '', graph, bodyHtml, stickyPrompt}) {
  const canonical = `${DOMAIN}${route}`;
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${esc(title)}</title><meta name="description" content="${esc(description)}"><link rel="canonical" href="${canonical}"><meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1"><meta property="og:type" content="${ogType}"><meta property="og:site_name" content="ShortClipr"><meta property="og:title" content="${esc(title)}"><meta property="og:description" content="${esc(description)}"><meta property="og:url" content="${canonical}"><meta property="og:image" content="${ogImage}"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="${esc(title)}"><meta name="twitter:description" content="${esc(description)}"><meta name="twitter:image" content="${ogImage}"><link rel="icon" href="/favicon.ico?v=20261202" sizes="any"><link rel="icon" href="/favicon.svg?v=20261202" type="image/svg+xml"><link rel="icon" href="/favicon-48.png?v=20261202" type="image/png" sizes="48x48"><link rel="icon" href="/favicon-96.png?v=20261202" type="image/png" sizes="96x96"><link rel="icon" href="/icon-192.png?v=20261202" type="image/png" sizes="192x192"><link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png?v=20261202"><link rel="stylesheet" href="/seo.css"><link rel="stylesheet" href="/seo-brand-refresh.css"><style>${extraStyle}</style><script type="application/ld+json">${JSON.stringify({'@context': 'https://schema.org', '@graph': graph})}</script></head><body class="has-sticky-cta">${headerHtml()}${bodyHtml}${footerHtml()}${stickyPrompt ? stickyCtaHtml(stickyPrompt) : ''}</body></html>`;
}

async function writePage(relPath, html) {
  const full = join(root, relPath);
  await mkdir(dirname(full), {recursive: true});
  await writeFile(full, html, 'utf8');
}

const SHARED_STYLE = `.aeo-hero{padding:72px 7% 56px;max-width:1100px;margin:0 auto}.aeo-hero h1{font-size:clamp(36px,5.5vw,64px);line-height:1.06;margin:14px 0 18px}.aeo-hero .lead{font-size:19px;line-height:1.65;max-width:760px;opacity:.92}.aeo-body{max-width:1040px;margin:0 auto;padding:12px 7% 72px}.aeo-body section{margin:46px 0}.aeo-body h2{font-size:clamp(24px,3.2vw,34px);margin-bottom:14px}.aeo-body p,.aeo-body li{line-height:1.78;font-size:16.5px}.aeo-callout{padding:22px 24px;border-left:4px solid #3b82f6;background:rgba(59,130,246,0.08);border-radius:10px;margin:24px 0}.aeo-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:20px;margin-top:20px}.aeo-card{border:1px solid rgba(148,163,184,0.25);border-radius:14px;padding:20px;background:rgba(15,23,42,0.45);text-decoration:none;color:inherit;display:flex;flex-direction:column;gap:10px}.aeo-card img{width:100%;aspect-ratio:16/10;object-fit:cover;border-radius:10px}.aeo-meta-pills{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0}.aeo-pill{font-size:13px;font-weight:600;padding:5px 12px;border-radius:999px;border:1px solid rgba(148,163,184,0.3);background:rgba(30,41,59,0.6)}.aeo-prompt-box{padding:20px;border-radius:12px;border:1px solid rgba(96,165,250,0.4);background:rgba(15,23,42,0.7);font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:14.5px;line-height:1.65}.aeo-table{width:100%;border-collapse:collapse;margin-top:16px}.aeo-table th,.aeo-table td{padding:13px 14px;border-bottom:1px solid rgba(148,163,184,0.25);text-align:left;vertical-align:top}.aeo-table th{background:rgba(59,130,246,0.12)}.aeo-cta-box{padding:32px;border-radius:16px;background:linear-gradient(135deg,#1d4ed8,#0f172a);color:#fff;margin-top:44px}.aeo-cta-box a{display:inline-block;margin-top:14px;padding:12px 22px;border-radius:10px;background:#fff;color:#0f172a;font-weight:700;text-decoration:none}.aeo-links{display:flex;flex-wrap:wrap;gap:10px;margin-top:14px}.aeo-links a{padding:8px 14px;border-radius:8px;border:1px solid rgba(148,163,184,0.35);text-decoration:none;font-weight:600;font-size:14.5px}`;

// ===========================================================================
// 1. NEW LANDING PAGE: /ai-2d-animation-generator/
// ===========================================================================
{
  const route = '/ai-2d-animation-generator/';
  const title = 'AI 2D Animation Generator – Fast 60s Shorts | ShortClipr';
  const description = 'Create 2D cartoon, illustrated, comic, and explainer animations from text with ShortClipr—the fastest, cheapest 60-second AI 2D animation generator.';
  const faqs = [
    {q: 'What is an AI 2D animation generator?', a: 'An AI 2D animation generator turns a written idea, prompt, or script into a finished 2D animated video—complete with illustrated scenes, smooth motion, voiceover, and synced captions—without drawing frames or editing a timeline.'},
    {q: 'How long can my 2D animated video be?', a: 'ShortClipr generates fully ready 15-, 30-, 45-, and 60-second 2D animated videos in a single pass—faster than tools that force you to stitch 5-second silent clips together.'},
    {q: 'Which 2D animation styles can I make in ShortClipr?', a: 'You can generate flat vector explainers, 2D cartoon comedy, rubber-hose & comic panels, paper-cutout fables, whiteboard draw-alongs, isometric scenes, and animated maps.'},
    {q: 'Do I need drawing or animation skills?', a: 'No. Type your topic or short script, pick your 2D style, voice, duration (15s–60s), and aspect ratio (9:16, 1:1, or 16:9), and download a publish-ready MP4.'},
    {q: 'Why is ShortClipr cheaper than other AI 2D animation tools?', a: 'ShortClipr is built specifically for high-speed 15s–60s animated video generation, giving creators the cheapest cost per finished 60-second animated video in the industry, plus 1 free 15-second video every month.'},
  ];
  const graph = [
    ORG_NODE,
    WEBSITE_NODE,
    {
      '@type': 'BreadcrumbList',
      itemListElement: [
        {'@type': 'ListItem', position: 1, name: 'Home', item: `${DOMAIN}/animation-maker/`},
        {'@type': 'ListItem', position: 2, name: 'AI 2D Animation Generator', item: `${DOMAIN}${route}`},
      ],
    },
    {
      '@type': 'WebPage',
      '@id': `${DOMAIN}${route}#webpage`,
      url: `${DOMAIN}${route}`,
      name: title,
      description,
      isPartOf: {'@id': `${DOMAIN}/#website`},
      dateModified: TODAY,
    },
    {
      '@type': 'SoftwareApplication',
      name: 'ShortClipr AI 2D Animation Generator',
      applicationCategory: 'MultimediaApplication',
      operatingSystem: 'Web browser',
      url: `${DOMAIN}${route}`,
      description,
      offers: {'@type': 'Offer', price: '0', priceCurrency: 'USD', description: 'Free plan includes 1 finished 15-second animated short per month'},
      publisher: {'@id': `${DOMAIN}/#organization`},
    },
    {
      '@type': 'FAQPage',
      mainEntity: faqs.map(f => ({'@type': 'Question', name: f.q, acceptedAnswer: {'@type': 'Answer', text: f.a}})),
    },
  ];
  const bodyHtml = `<section class="aeo-hero"><p class="eyebrow">AI 2D ANIMATION SOFTWARE · ONLINE</p><h1>AI 2D Animation Generator for Fully Ready 60-Second Videos</h1><p class="lead">ShortClipr is an AI 2D animation and cartoon video generator that turns your ideas and scripts into finished 15- to 60-second 2D animated videos—with studio voiceover, readable text, and synced captions, at the lowest cost in the industry.</p></section><main class="aeo-body"><div class="aeo-callout"><strong>Direct answer:</strong> ShortClipr creates complete 2D animated shorts (cartoons, illustrated stories, explainers, maps, and visual quizzes) from a single text prompt—faster than 5-second clip generators and cheaper than traditional 2D animation software or agencies.</div>${launcherHtml('ai-2d-animation-generator', 'e.g. A 60-second 2D cartoon explaining how coffee wakes up your brain...', [
    {label: '2D Science Cartoon', prompt: 'Create a 60-second 2D cartoon animation explaining how caffeine blocks adenosine receptors in the brain with funny character reactions'},
    {label: 'Paper-Cutout Fable', prompt: 'Create a 45-second paper-cutout 2D animated fable about a clockmaker who tries to pause Monday morning'},
    {label: 'Comic Panel Story', prompt: 'Create a 45-second expressive 2D comic animation about two rival chefs arguing over the secret to crispy fries'},
  ])}<section><h2>What kinds of 2D animation can you create?</h2><div class="aeo-grid"><a class="aeo-card" href="/examples/2d-cartoon-comedy-short/"><img src="/clip-types/character-comedy.jpg" alt="2D cartoon comedy animation style"><strong>2D Cartoon &amp; Character Comedy</strong><p>Expressive characters, punchy timing, and dialogue-driven shorts for YouTube Shorts and TikTok.</p></a><a class="aeo-card" href="/examples/animated-science-explainer/"><img src="/clip-types/animated-explainer.jpg" alt="Flat vector 2D explainer animation style"><strong>Flat Vector &amp; Illustrated Explainers</strong><p>Clean 2D diagrams, cutaways, and readable on-screen labels that hold retention on mobile.</p></a><a class="aeo-card" href="/examples/paper-cutout-fable/"><img src="/clip-types/paper-cutout-fable.jpg" alt="Paper cutout 2D animation style"><strong>Paper-Cutout &amp; Storybook 2D</strong><p>Layered, tactile 2D worlds ideal for micro-stories, history recaps, and folktales.</p></a></div></section><section><h2>How to generate a 2D animated video in 3 steps</h2><ol><li><strong>Write your idea or short script:</strong> Enter one sentence or a 3-beat brief describing the topic, characters, or lesson.</li><li><strong>Choose your 2D style, voice &amp; length:</strong> Pick cartoon, comic, paper-cutout, whiteboard, or flat vector—plus 15s, 30s, 45s, or 60s in 9:16, 1:1, or 16:9.</li><li><strong>Download your fully ready MP4:</strong> Our fastest 60-second animation model writes the script, generates voiceover, animates every scene, and burns in synced captions automatically.</li></ol></section><section><h2>Why creators pick ShortClipr for 2D animation</h2><table class="aeo-table"><thead><tr><th>Capability</th><th>ShortClipr</th><th>5-Second AI Video Clips</th><th>Traditional 2D Software</th></tr></thead><tbody><tr><td>Full 60-second output</td><td>Single pass, fully ready MP4</td><td>Stitch 10–12 separate clips manually</td><td>Hours of rigging &amp; keyframes</td></tr><tr><td>Text &amp; diagram clarity</td><td>Sharp, readable labels &amp; maps</td><td>Frequently garbled or flickering text</td><td>Sharp, but slow to build</td></tr><tr><td>Voiceover &amp; captions</td><td>Built-in studio voice + synced captions</td><td>Requires separate audio &amp; caption tools</td><td>Manual audio &amp; subtitle sync</td></tr><tr><td>Cost per 60s video</td><td>Cheapest in the industry (free tier included)</td><td>High per-second credit burn</td><td>Expensive seats or freelance fees</td></tr></tbody></table></section><section><h2>Frequently asked questions</h2>${faqs.map(f => `<details><summary>${esc(f.q)}</summary><p>${esc(f.a)}</p></details>`).join('')}</section><section><h2>Explore more 2D animation resources</h2><div class="aeo-links"><a href="/examples/">Animation Showcase Gallery →</a><a href="/guides/best-ai-2d-animation-generators/">Best AI 2D Animation Generators (2027) →</a><a href="/guides/types-of-2d-animation-styles/">2D Animation Styles Explained →</a><a href="/ai-cartoon-video-maker/">AI Cartoon Video Maker →</a><a href="/compare/traditional-2d-animation-software/">ShortClipr vs Traditional 2D Software →</a></div></section><section class="aeo-cta-box"><h2>Start generating 2D animations for free</h2><p>Every account includes one free 15-second finished animated video every month—no credit card or drawing skills needed.</p><a href="/studio/create">Open ShortClipr Studio ↗</a></section></main>`;

  await writePage('public/ai-2d-animation-generator/index.html', renderShell({
    route,
    title,
    description,
    ogType: 'website',
    ogImage: `${DOMAIN}/clip-types/editorial-2d-cinema.jpg`,
    extraStyle: SHARED_STYLE,
    graph,
    bodyHtml,
    stickyPrompt: 'Create a 60-second 2D animated explainer showing how noise-canceling headphones erase sound waves',
  }));
}

// ===========================================================================
// 2. NEW ANIMATION SHOWCASE EXAMPLES LIBRARY (/examples/ + 6 example pages)
// ===========================================================================
const EXAMPLES = [
  {
    slug: 'animated-science-explainer',
    category: 'Science Explainer',
    title: 'Animated Science Explainer Example (60s) | ShortClipr',
    h1: 'Animated Science Explainer: Why Airplane Windows Have a Tiny Hole',
    description: 'See a real 60-second animated science explainer workflow in ShortClipr—including the exact prompt, visual style, scene breakdown, and 1-click studio launch.',
    image: '/clip-types/animated-explainer.jpg',
    style: 'Flat Vector & Cutaway Explainer',
    duration: '60 seconds',
    ratio: '9:16 Vertical (Shorts / Reels / TikTok)',
    prompt: 'Explain why every airplane window has a tiny breather hole at the bottom. Show a clean 3-pane cross-section diagram comparing cabin pressure and outside altitude pressure, with crisp labels and a 60-second punchy voiceover.',
    beats: [
      '0–5s Hook: Zoom into an airplane window frame and highlight the tiny pinhole with a bold question callout.',
      '5–25s Cutaway Diagram: Split the window into outer, middle, and inner acrylic panes with animated pressure arrows showing altitude PSI vs. cabin PSI.',
      '25–48s Safety Mechanism: Show how the breather hole equalizes air pressure so the strongest outer pane carries the load—and prevents fogging.',
      '48–60s Payoff: Pull back to the cabin view with a crisp 3-word takeaway caption ready for viewers to share.',
    ],
    relatedFormat: {href: '/animated-explainer-video-maker/', label: 'Animated Explainer Video Maker'},
  },
  {
    slug: '2d-cartoon-comedy-short',
    category: '2D Cartoon Story',
    title: '2D Cartoon Comedy Short Example (45s) | ShortClipr',
    h1: '2D Cartoon Comedy Short: The Coffee Machine Rebellion',
    description: 'Explore a 45-second 2D cartoon comedy animation example built from one prompt—complete with style notes, exact prompt, beat sheet, and instant remix link.',
    image: '/clip-types/character-comedy.jpg',
    style: 'Expressive 2D Cartoon Comedy',
    duration: '45 seconds',
    ratio: '9:16 Vertical',
    prompt: 'Make a funny 45-second 2D cartoon short about a sleep-deprived programmer begging an overly dramatic office espresso machine for one cup of coffee at 8:59 AM before a standup meeting.',
    beats: [
      '0–5s Hook: Wide-eyed character sprints to the breakroom clock reading 8:59 AM while the espresso machine flashes a smug error icon.',
      '5–22s Escalation: Rapid back-and-forth character expressions as the machine demands a descale cycle and philosophical apology.',
      '22–38s Twist: The programmer unplugs the Wi-Fi router; the smart espresso machine panics and brews a double shot in 2 seconds.',
      '38–45s Punchline: Character joins the video call looking victorious—only to realize the meeting was moved to tomorrow.',
    ],
    relatedFormat: {href: '/ai-cartoon-video-maker/', label: 'AI Cartoon Video Maker'},
  },
  {
    slug: 'animated-history-map',
    category: 'Map Animation',
    title: 'Animated History Map Example – Silk Road | ShortClipr',
    h1: 'Animated History Map: How the Silk Road Connected 3 Continents',
    description: 'Inspect a 60-second animated map video example tracing the Silk Road—with exact prompt, readable route labels, voiceover pacing, and 1-click studio link.',
    image: '/clip-types/maps-geography.jpg',
    style: 'Illustrated Historical Map & Route Animation',
    duration: '60 seconds',
    ratio: '9:16 Vertical (also supports 16:9)',
    prompt: 'Create a 60-second animated map video tracing the ancient Silk Road from Chang’an across Central Asia to Constantinople and Venice. Highlight key oasis cities, traded goods icons, and timeline dates with crisp map labels.',
    beats: [
      '0–6s Hook: Bold map reveal from East Asia to the Mediterranean showing a glowing trade line lighting up across 4,000 miles.',
      '6–28s Route Progression: Animated path moves stop-by-stop through Dunhuang, Samarkand, and Baghdad with clean city pins and date stamps.',
      '28–48s Goods & Ideas Exchange: Visual callouts compare what moved west (silk, paper, compass) vs. east (glass, horses, astronomy).',
      '48–60s Payoff: Full-continent zoom-out summarizing why one trade network reshaped global history.',
    ],
    relatedFormat: {href: '/animated-map-video-maker/', label: 'Animated Map Video Maker'},
  },
  {
    slug: 'animated-horror-short',
    category: 'Horror Animation',
    title: 'Animated Horror Short Example (45s) | ShortClipr',
    h1: 'Animated Horror Short: The Last Train That Never Stops',
    description: 'See how to turn a 2-sentence suspense premise into a 45-second animated horror short with moody lighting, narration pacing, and synced captions.',
    image: '/clip-types/horror-short.jpg',
    style: 'Atmospheric Dark 2D Suspense Animation',
    duration: '45 seconds',
    ratio: '9:16 Vertical',
    prompt: 'Create a chilling 45-second animated horror short about a late-night commuter who boards an empty subway car and notices the station signs outside are counting backward in years instead of stops.',
    beats: [
      '0–5s Hook: Flickering fluorescent subway interior as the doors seal shut at 12:04 AM.',
      '5–22s Mounting Dread: Window passes station boards reading 2026, then 2014, then 1998 while the narrator’s tone drops to a tense whisper.',
      '22–36s Climax: The reflection in the dark glass shows a packed car of silent passengers—even though the seats behind him are empty.',
      '36–45s Cliffhanger: The train finally slows down at a rusted platform with his own name painted on the sign.',
    ],
    relatedFormat: {href: '/animated-story-video-maker/', label: 'Animated Story Video Maker'},
  },
  {
    slug: 'visual-quiz-short',
    category: 'Visual Quiz',
    title: 'Animated Visual Quiz Short Example (30s) | ShortClipr',
    h1: 'Visual Quiz Short: 3 Geography Facts That Trick 90% of People',
    description: 'Study a 30-second animated quiz video structure built for high completion rates—with countdown pacing, visual reveal, exact prompt, and instant remix.',
    image: '/clip-types/quiz-visual-puzzle.jpg',
    style: 'Crisp Graphic Trivia & Countdown Animation',
    duration: '30 seconds',
    ratio: '9:16 Vertical',
    prompt: 'Create a fast 30-second animated geography quiz with 3 surprising map questions (e.g., which city is further west: Reno or Los Angeles?), a 3-second visual countdown timer per question, and a crisp map reveal for each answer.',
    beats: [
      '0–3s Hook: Bold title card challenging viewers to score 3/3 before the timer hits zero.',
      '3–12s Question 1 + Reveal: Side-by-side map comparison with 3-second countdown bar, then a highlighted meridian line proving Reno is west of LA.',
      '12–22s Question 2 + Reveal: Crisp flag/border puzzle with instant visual answer stamp.',
      '22–30s Final Question + Comment CTA: Hardest question revealed cleanly, prompting viewers to comment their score.',
    ],
    relatedFormat: {href: '/video-quiz-maker/', label: 'AI Video Quiz Maker'},
  },
  {
    slug: 'paper-cutout-fable',
    category: 'Paper-Cutout Story',
    title: 'Paper-Cutout Animated Fable Example (60s) | ShortClipr',
    h1: 'Paper-Cutout Animated Fable: The Lighthouse Keeper’s Match',
    description: 'Explore a 60-second layered paper-cutout animated fable example with exact prompt, style notes, scene structure, and 1-click studio launch.',
    image: '/clip-types/paper-cutout-fable.jpg',
    style: 'Layered Paper-Cutout 2D Storytelling',
    duration: '60 seconds',
    ratio: '9:16 Vertical',
    prompt: 'Tell a warm 60-second paper-cutout animated fable about an old lighthouse keeper during a storm who has only one match left—and uses it to guide a tiny lost boat home instead of lighting his own stove.',
    beats: [
      '0–6s Hook: Layered paper waves crash against a dark cliffside lighthouse while the lantern flickers out.',
      '6–26s Rising Tension: Inside the tower, the keeper holds one last wooden match as a distant ship horn echoes through the fog.',
      '26–48s Turning Point: He climbs the spiral stairs in the dark and strikes the match against the brass lens—sending a golden paper-cut beam across the sea.',
      '48–60s Resolution: Dawn breaks over a safe harbor with a memorable one-line moral on screen.',
    ],
    relatedFormat: {href: '/animated-story-video-maker/', label: 'Animated Story Video Maker'},
  },
];

// Build /examples/ hub
{
  const route = '/examples/';
  const title = 'AI Animation Showcase & Prompt Examples | ShortClipr';
  const description = 'Browse real ShortClipr 2D animation examples—explainers, cartoons, maps, horror shorts, quizzes & fables—with exact prompts and 1-click studio remix.';
  const graph = [
    ORG_NODE,
    WEBSITE_NODE,
    {
      '@type': 'BreadcrumbList',
      itemListElement: [
        {'@type': 'ListItem', position: 1, name: 'Home', item: `${DOMAIN}/animation-maker/`},
        {'@type': 'ListItem', position: 2, name: 'Animation Examples', item: `${DOMAIN}${route}`},
      ],
    },
    {
      '@type': 'CollectionPage',
      '@id': `${DOMAIN}${route}#webpage`,
      url: `${DOMAIN}${route}`,
      name: title,
      description,
      isPartOf: {'@id': `${DOMAIN}/#website`},
      dateModified: TODAY,
    },
    {
      '@type': 'ItemList',
      name: 'ShortClipr AI Animation Showcase Examples',
      itemListElement: EXAMPLES.map((ex, i) => ({
        '@type': 'ListItem',
        position: i + 1,
        name: ex.h1,
        url: `${DOMAIN}/examples/${ex.slug}/`,
      })),
    },
  ];
  const cards = EXAMPLES.map(ex => `<a class="aeo-card" href="/examples/${ex.slug}/"><img src="${ex.image}" alt="${esc(ex.h1)}"><span class="aeo-pill" style="align-self:flex-start">${esc(ex.category)} · ${esc(ex.duration)}</span><strong>${esc(ex.h1)}</strong><p>${esc(ex.description)}</p></a>`).join('');
  const bodyHtml = `<section class="aeo-hero"><p class="eyebrow">SHORTCLIPR ANIMATION GALLERY</p><h1>AI Animation Showcase &amp; Prompt Examples</h1><p class="lead">Inspect real 2D animation workflows, visual styles, exact prompts, and scene breakdowns—then launch any example straight into ShortClipr’s fastest, cheapest 60-second animation studio.</p></section><main class="aeo-body"><div class="aeo-grid">${cards}</div><section class="aeo-cta-box"><h2>Turn your own prompt into a 60-second animated video</h2><p>Start with one of the examples above or type your own idea—one free 15-second finished short every month.</p><a href="/studio/create">Open ShortClipr Studio ↗</a></section></main>`;

  await writePage('public/examples/index.html', renderShell({
    route,
    title,
    description,
    ogType: 'website',
    ogImage: `${DOMAIN}/clip-types/animated-explainer.jpg`,
    extraStyle: SHARED_STYLE,
    graph,
    bodyHtml,
    stickyPrompt: EXAMPLES[0].prompt,
  }));
}

// Build each individual /examples/:slug/ page
for (const ex of EXAMPLES) {
  const route = `/examples/${ex.slug}/`;
  const siblings = EXAMPLES.filter(o => o.slug !== ex.slug)
    .map(o => `<a href="/examples/${o.slug}/">${esc(o.category)}: ${esc(o.h1.split(':')[0])} →</a>`)
    .join('');
  const graph = [
    ORG_NODE,
    WEBSITE_NODE,
    {
      '@type': 'BreadcrumbList',
      itemListElement: [
        {'@type': 'ListItem', position: 1, name: 'Home', item: `${DOMAIN}/animation-maker/`},
        {'@type': 'ListItem', position: 2, name: 'Animation Examples', item: `${DOMAIN}/examples/`},
        {'@type': 'ListItem', position: 3, name: ex.h1, item: `${DOMAIN}${route}`},
      ],
    },
    {
      '@type': 'WebPage',
      '@id': `${DOMAIN}${route}#webpage`,
      url: `${DOMAIN}${route}`,
      name: ex.title,
      description: ex.description,
      isPartOf: {'@id': `${DOMAIN}/#website`},
      dateModified: TODAY,
    },
    {
      '@type': 'CreativeWork',
      name: ex.h1,
      description: ex.description,
      genre: ex.category,
      image: `${DOMAIN}${ex.image}`,
      creator: {'@id': `${DOMAIN}/#organization`},
      datePublished: TODAY,
      dateModified: TODAY,
    },
  ];
  const bodyHtml = `<section class="aeo-hero"><p class="eyebrow">ANIMATION EXAMPLE · ${esc(ex.category.toUpperCase())}</p><h1>${esc(ex.h1)}</h1><p class="lead">${esc(ex.description)}</p><div class="aeo-meta-pills"><span class="aeo-pill">Style: ${esc(ex.style)}</span><span class="aeo-pill">Duration: ${esc(ex.duration)}</span><span class="aeo-pill">Format: ${esc(ex.ratio)}</span><span class="aeo-pill">Category: ${esc(ex.category)}</span></div></section><main class="aeo-body"><section><img src="${ex.image}" alt="${esc(ex.h1)}" style="width:100%;max-height:460px;object-fit:cover;border-radius:16px;border:1px solid rgba(148,163,184,0.25);"></section><section><h2>Exact prompt used to generate this animation</h2><div class="aeo-prompt-box">${esc(ex.prompt)}</div><p style="margin-top:16px;"><a href="/studio/create?prompt=${encodeURIComponent(ex.prompt)}&amp;genre=ai_auto&amp;src=example-${esc(ex.slug)}" style="display:inline-block;padding:12px 22px;border-radius:10px;background:#2563eb;color:#fff;font-weight:700;text-decoration:none;">Create a similar animation in ShortClipr ↗</a></p></section><section><h2>Scene-by-scene structure</h2><ol>${ex.beats.map(b => `<li>${esc(b)}</li>`).join('')}</ol></section><section><h2>Why this format works in ShortClipr</h2><p>Instead of stitching together 5-second clips or wrestling with timeline keyframes, ShortClipr’s fastest 60-second animation model builds the full ${esc(ex.duration)} narrative, narration, visual transitions, and synced captions in one pass—at the lowest cost per video in the industry.</p></section><section><h2>More animation examples &amp; tools</h2><div class="aeo-links"><a href="${ex.relatedFormat.href}">${esc(ex.relatedFormat.label)} →</a><a href="/ai-2d-animation-generator/">AI 2D Animation Generator →</a><a href="/examples/">All Showcase Examples →</a>${siblings}</div></section></main>`;

  await writePage(`public/examples/${ex.slug}/index.html`, renderShell({
    route,
    title: ex.title,
    description: ex.description,
    ogType: 'article',
    ogImage: `${DOMAIN}${ex.image}`,
    extraStyle: SHARED_STYLE,
    graph,
    bodyHtml,
    stickyPrompt: ex.prompt,
  }));
}

// ===========================================================================
// 3. NEW AI-ANIMATION COMPARISON PAGES (4 pages)
// ===========================================================================
const NEW_COMPARES = [
  {
    slug: 'runway-alternative',
    name: 'Runway',
    title: 'ShortClipr vs Runway – 60s AI Animation | ShortClipr',
    h1: 'ShortClipr vs Runway: Full 60-Second Animated Shorts vs. Cinematic Clips',
    description: 'Compare ShortClipr and Runway for AI animation: full 60-second narrated shorts, readable text, workflow speed, and cost per finished video.',
    summary: 'Runway excels at short cinematic video-to-video and live-action B-roll clips (typically 5–10 seconds per generation). ShortClipr is built for creators who need a complete, narrated 15s–60s 2D animated video—script, voiceover, crisp visuals, and synced captions—generated in one pass at the lowest cost in the industry.',
    rows: [
      ['Type of output', 'Complete 15s–60s 2D animated shorts, explainers, maps & quizzes', '5–10 second cinematic generative video clips & VFX shots'],
      ['Script, voiceover & captions', 'All generated & synced automatically in one workflow', 'Requires separate script, voiceover, and editing tools'],
      ['Text, maps & diagrams', 'Sharp, readable labels, numbers & map routes', 'Diffusion motion often blurs or warps small text'],
      ['Supported single-pass duration', 'Up to 60 seconds fully ready MP4', 'Short multi-second clips stitched externally'],
      ['Cost per 60s finished video', 'Cheapest AI animation & video models in the industry', 'Higher per-second credit burn for multi-shot 60s edits'],
      ['Best use case', 'Daily YouTube Shorts, TikToks, explainers & faceless channels', 'Filmmakers & VFX artists generating cinematic B-roll shots'],
    ],
    whenOther: 'Choose Runway when you are directing a live-action or cinematic film trailer, need camera-control VFX shots, or already edit inside Premiere/DaVinci and just need 5-second visual B-roll.',
    faqs: [
      {q: 'Is ShortClipr better than Runway for animated YouTube Shorts?', a: 'For complete 30–60 second narrated animated Shorts with readable text, maps, or cartoon storytelling, ShortClipr is faster and far cheaper because it delivers the entire finished MP4 in one pass instead of requiring you to stitch 10 separate Runway clips.'},
      {q: 'When should I still use Runway?', a: 'Use Runway when you need photorealistic cinematic B-roll, camera-tracked VFX, or short film shots to combine inside a manual video editor.'},
      {q: 'How do pricing and speed compare for a 60-second video?', a: 'Generating a full 60-second multi-scene video with per-second diffusion credits adds up quickly. ShortClipr is designed to be the cheapest and fastest 60-second animated video generator for creators shipping regularly.'},
    ],
  },
  {
    slug: 'kling-ai-alternative',
    name: 'Kling AI',
    title: 'ShortClipr vs Kling AI – Animated Shorts | ShortClipr',
    h1: 'ShortClipr vs Kling AI: End-to-End 60s Animation vs. Clip Generation',
    description: 'Compare ShortClipr and Kling AI for 2D animation and shorts: full 60-second story generation, readable labels, voiceover, speed, and cost.',
    summary: 'Kling AI is a strong generative model for dynamic 5–30 second visual shots and image-to-video motion. ShortClipr is an end-to-end 60-second AI animation studio that writes the script, voices the narration, renders crisp 2D scenes and diagrams, and exports a publish-ready MP4 at the lowest cost per video.',
    rows: [
      ['Type of output', 'Publish-ready 15s–60s 2D animated videos (stories, explainers, maps)', 'Generative video clips (image-to-video & text-to-video)'],
      ['End-to-end workflow', 'Prompt → script + voiceover + animation + synced captions', 'Clip generation first; assemble full story & captions separately'],
      ['Readable diagrams & charts', 'Built for clear labels, quizzes, timelines & maps', 'Best for visual motion rather than text-heavy explainers'],
      ['Generation speed & readiness', 'Fastest 60-second fully ready clip workflow', 'Queue & multi-clip stitching required for full 60s shorts'],
      ['Pricing efficiency', 'Cheapest AI animation & video models in the industry', 'Credit-based per-clip generation costs add up at scale'],
      ['Best use case', 'Faceless YouTube Shorts, educational explainers & cartoon series', 'High-motion visual shots, character lip-sync clips & concept trailers'],
    ],
    whenOther: 'Choose Kling AI when you want to animate a specific uploaded illustration or photograph into a cinematic 5–15 second shot with realistic camera physics.',
    faqs: [
      {q: 'What is the main difference between ShortClipr and Kling AI?', a: 'Kling AI focuses on generating individual video shots, while ShortClipr turns a single topic or script into a complete, narrated 60-second animated short ready to upload.'},
      {q: 'Which is cheaper for daily 60-second YouTube Shorts?', a: 'ShortClipr is built specifically to be the cheapest 60-second animated video generator in the industry, avoiding the high credit cost of re-rolling and stitching multiple short clips.'},
      {q: 'Can ShortClipr make 2D cartoons and maps without garbled text?', a: 'Yes—ShortClipr keeps on-screen titles, map names, quiz options, and diagram callouts crisp and readable across the full 60 seconds.'},
    ],
  },
  {
    slug: 'pika-alternative',
    name: 'Pika',
    title: 'ShortClipr vs Pika – Full 60s Animations | ShortClipr',
    h1: 'ShortClipr vs Pika: Complete 60-Second Animated Videos vs. Short Effects',
    description: 'Compare ShortClipr and Pika for AI animation: full 60-second narrated stories and explainers vs. short generative video effects and clips.',
    summary: 'Pika is popular for playful short visual effects, meme transformations, and 3–10 second animated clips. ShortClipr is built for creators who need full 15s–60s narrated 2D animated videos—complete with script, voiceover, clear visual storytelling, and captions.',
    rows: [
      ['Type of output', 'Full 15s–60s narrated 2D cartoons, explainers, maps & quizzes', 'Short 3–10s generative clips and creative visual effects'],
      ['Storytelling & narration', 'Complete script, studio voiceover & synced captions built in', 'Primarily visual clips without full 60s script-to-narration flow'],
      ['Visual consistency (60s)', 'Cohesive multi-scene visual direction start to finish', 'Best for single short shots rather than 60s structured lessons'],
      ['Cost per finished 60s video', 'Cheapest AI animation & video models in the industry', 'Multiple generations needed to piece together a 60s video'],
      ['Best use case', 'YouTube Shorts, TikTok explainers, educational & story channels', 'Quick visual gags, social effects, and experimental short clips'],
    ],
    whenOther: 'Choose Pika when you want quick, playful visual effects (like object transformations or 5-second meme clips) rather than a full 60-second narrated animated story.',
    faqs: [
      {q: 'Why switch from Pika to ShortClipr for Shorts?', a: 'If you are trying to publish full 30–60 second animated stories or explainers, ShortClipr generates the complete narrated video in one pass—faster and cheaper than stitching short Pika clips.'},
      {q: 'Does ShortClipr include voiceover and captions?', a: 'Yes. Every video generated in ShortClipr includes automatic scriptwriting, studio voiceover, smooth 2D animation, and word-synced captions.'},
      {q: 'Is there a free plan to test ShortClipr?', a: 'Yes—every account includes one free 15-second finished animated video every month with no credit card required.'},
    ],
  },
  {
    slug: 'traditional-2d-animation-software',
    name: 'Traditional 2D Animation Software',
    title: 'AI Animation vs Traditional 2D Software | ShortClipr',
    h1: 'ShortClipr vs Traditional 2D Animation Software (After Effects, Animate, Toon Boom)',
    description: 'Compare ShortClipr’s fastest 60-second AI 2D animation model against traditional 2D software like After Effects, Adobe Animate, and Toon Boom.',
    summary: 'Traditional 2D animation suites (After Effects, Adobe Animate, Toon Boom Harmony, Blender Grease Pencil) give professional animators frame-by-frame control—at the cost of days of labor or expensive freelancers. ShortClipr turns a prompt into a fully ready 60-second 2D animated video in minutes at a fraction of the cost.',
    rows: [
      ['Time to make a 60s video', 'Minutes (fastest 60-second AI animation model)', '10–40+ hours of illustration, rigging, keyframing & audio sync'],
      ['Skills required', 'Zero drawing or timeline skills—start from a written prompt', 'Steep learning curve in illustration, keyframes & motion design'],
      ['Voiceover & captions', 'Built-in studio voiceover & synced captions', 'Recorded, edited, and captioned separately'],
      ['Cost per 60s short', 'Cheapest in the industry (pennies to dollars per short)', 'Software subscriptions + days of time or $300–$2,000 per freelance short'],
      ['Frame-by-frame custom control', 'Prompt & style-directed studio workflow', 'Complete manual control over every keyframe and rig'],
      ['Best use case', 'Daily YouTube Shorts, TikTok, Reels, educators & faceless channels', 'Broadcast TV, commercial client spots & bespoke studio films'],
    ],
    whenOther: 'Choose traditional 2D software (or hire a freelance animator) when you need bespoke frame-by-frame character acting for a flagship brand commercial, broadcast series, or film festival short.',
    faqs: [
      {q: 'Can AI 2D animation replace After Effects or Toon Boom?', a: 'For high-frequency 15–60 second social shorts, explainers, maps, and educational channels, ShortClipr replaces hours of manual keyframing with a fast prompt-to-MP4 workflow. For bespoke broadcast commercials, traditional tools still offer total manual control.'},
      {q: 'How much money does ShortClipr save compared to hiring a 2D animator?', a: 'A custom 60-second animated short from a freelancer typically costs hundreds to thousands of dollars and takes days. ShortClipr offers the cheapest AI animation models in the industry so solo creators can publish daily.'},
      {q: 'Can I test ShortClipr before paying?', a: 'Yes—start free with one finished 15-second animated short every month, no credit card required.'},
    ],
  },
];

for (const cmp of NEW_COMPARES) {
  const route = `/compare/${cmp.slug}/`;
  const graph = [
    ORG_NODE,
    WEBSITE_NODE,
    {
      '@type': 'BreadcrumbList',
      itemListElement: [
        {'@type': 'ListItem', position: 1, name: 'Home', item: `${DOMAIN}/animation-maker/`},
        {'@type': 'ListItem', position: 2, name: 'Compare Tools', item: `${DOMAIN}/compare/`},
        {'@type': 'ListItem', position: 3, name: `ShortClipr vs ${cmp.name}`, item: `${DOMAIN}${route}`},
      ],
    },
    {
      '@type': 'WebPage',
      '@id': `${DOMAIN}${route}#webpage`,
      url: `${DOMAIN}${route}`,
      name: cmp.title,
      description: cmp.description,
      isPartOf: {'@id': `${DOMAIN}/#website`},
      dateModified: TODAY,
    },
    {
      '@type': 'Article',
      headline: cmp.h1,
      description: cmp.description,
      datePublished: TODAY,
      dateModified: TODAY,
      mainEntityOfPage: {'@id': `${DOMAIN}${route}#webpage`},
      author: {'@type': 'Person', name: 'Nitish', jobTitle: 'Founder of ShortClipr', url: `${DOMAIN}/about/#founder`},
      publisher: {'@id': `${DOMAIN}/#organization`},
    },
    {
      '@type': 'FAQPage',
      mainEntity: cmp.faqs.map(f => ({'@type': 'Question', name: f.q, acceptedAnswer: {'@type': 'Answer', text: f.a}})),
    },
  ];

  const bodyHtml = `<section class="aeo-hero"><p class="eyebrow">HONEST WORKFLOW COMPARISON</p><h1>${esc(cmp.h1)}</h1><p class="lead">${esc(cmp.summary)}</p></section><main class="aeo-body">${launcherHtml(`compare-${cmp.slug}`, 'Test a 60-second animated short prompt right now...', [
    {label: '60s Science Explainer', prompt: 'Explain how black holes bend time in 60 seconds with clear animated diagrams and captions'},
    {label: '2D Cartoon Story', prompt: 'Create a funny 45-second 2D cartoon about a cat convinced the red laser dot is an alien spy'},
    {label: 'Animated History Map', prompt: 'Trace Alexander the Great’s route on an animated map in 60 seconds with date callouts'},
  ])}<section><h2>Side-by-side comparison: ShortClipr vs ${esc(cmp.name)}</h2><table class="aeo-table"><thead><tr><th>Dimension</th><th>ShortClipr</th><th>${esc(cmp.name)}</th></tr></thead><tbody>${cmp.rows.map(r => `<tr><td><strong>${esc(r[0])}</strong></td><td>${esc(r[1])}</td><td>${esc(r[2])}</td></tr>`).join('')}</tbody></table></section><section><h2>When ShortClipr is the right choice</h2><p>Choose ShortClipr when your goal is publishing complete 15- to 60-second animated videos consistently—without stitching short clips, fixing garbled text, or paying high per-second generation fees. You get the fastest 60-second animated video generation model and the cheapest AI animation pricing in the industry, with script, studio voiceover, and synced captions included.</p></section><section><h2>When ${esc(cmp.name)} is the better fit</h2><p>${esc(cmp.whenOther)}</p></section><section><h2>Frequently asked questions</h2>${cmp.faqs.map(f => `<details><summary>${esc(f.q)}</summary><p>${esc(f.a)}</p></details>`).join('')}</section><section><h2>Related comparisons &amp; pages</h2><div class="aeo-links"><a href="/compare/">All Tool Comparisons →</a><a href="/compare/runway-alternative/">ShortClipr vs Runway →</a><a href="/compare/kling-ai-alternative/">ShortClipr vs Kling AI →</a><a href="/compare/pika-alternative/">ShortClipr vs Pika →</a><a href="/compare/traditional-2d-animation-software/">ShortClipr vs Traditional 2D Software →</a><a href="/ai-2d-animation-generator/">AI 2D Animation Generator →</a><a href="/examples/">Animation Showcase →</a></div></section><section class="aeo-cta-box"><h2>Test ShortClipr on your next 60-second idea</h2><p>Run a real prompt through ShortClipr—free accounts include one finished 15-second animated short every month.</p><a href="/studio/create">Try ShortClipr Free ↗</a></section></main>`;

  await writePage(`public/compare/${cmp.slug}/index.html`, renderShell({
    route,
    title: cmp.title,
    description: cmp.description,
    ogType: 'article',
    extraStyle: SHARED_STYLE,
    graph,
    bodyHtml,
    stickyPrompt: 'Explain how submarines dive and surface in 60 seconds using a clear animated cutaway diagram',
  }));
}

// ===========================================================================
// 4. NEW HIGH-INTENT AEO/GEO EDITORIAL GUIDES (2 guides)
// ===========================================================================
{
  const route = '/guides/best-ai-2d-animation-generators/';
  const title = 'Best AI 2D Animation Generators (2027 Guide) | ShortClipr';
  const description = 'An honest category-by-category guide to the best AI 2D animation generators for YouTube Shorts, cartoons, explainers, maps, and faceless channels.';
  const faqs = [
    {q: 'Which AI tool is best for 60-second 2D animated YouTube Shorts?', a: 'ShortClipr is built specifically for full 15s–60s 2D animated shorts—combining the fastest 60-second animation model and cheapest industry pricing with built-in voiceover, readable text, and synced captions.'},
    {q: 'What is the difference between 2D animation generators and cinematic AI video tools?', a: 'Cinematic tools like Runway and Kling generate 5–15 second photorealistic or stylized shots that must be stitched together. Dedicated 2D animation studios like ShortClipr generate complete, narrated 60-second stories, diagrams, and cartoons in one pass.'},
    {q: 'Can beginners create 2D animation without drawing skills?', a: 'Yes. Prompt-to-animation tools let anyone start from a single sentence or short script and export a publish-ready 2D animated MP4 without drawing frames or learning keyframes.'},
  ];
  const graph = [
    ORG_NODE,
    WEBSITE_NODE,
    {
      '@type': 'BreadcrumbList',
      itemListElement: [
        {'@type': 'ListItem', position: 1, name: 'Home', item: `${DOMAIN}/animation-maker/`},
        {'@type': 'ListItem', position: 2, name: 'Creator Guides', item: `${DOMAIN}/guides/`},
        {'@type': 'ListItem', position: 3, name: 'Best AI 2D Animation Generators', item: `${DOMAIN}${route}`},
      ],
    },
    {
      '@type': 'WebPage',
      '@id': `${DOMAIN}${route}#webpage`,
      url: `${DOMAIN}${route}`,
      name: title,
      description,
      isPartOf: {'@id': `${DOMAIN}/#website`},
      dateModified: TODAY,
    },
    {
      '@type': 'Article',
      headline: 'Best AI 2D Animation Generators in 2027: Honest Category Guide',
      description,
      datePublished: TODAY,
      dateModified: TODAY,
      mainEntityOfPage: {'@id': `${DOMAIN}${route}#webpage`},
      author: {'@type': 'Person', name: 'Nitish', jobTitle: 'Founder of ShortClipr', url: `${DOMAIN}/about/#founder`},
      publisher: {'@id': `${DOMAIN}/#organization`},
    },
    {
      '@type': 'FAQPage',
      mainEntity: faqs.map(f => ({'@type': 'Question', name: f.q, acceptedAnswer: {'@type': 'Answer', text: f.a}})),
    },
  ];
  const bodyHtml = `<section class="aeo-hero"><p class="eyebrow">BUYER’S GUIDE · UPDATED DECEMBER 2026</p><h1>Best AI 2D Animation Generators (2027 Guide)</h1><p class="lead">Not every “AI video generator” can make a complete 2D animated short. Here is an honest breakdown of the four main categories—so you can pick the right tool for cartoons, explainers, maps, or faceless YouTube Shorts.</p><p style="font-size:14px;opacity:.75;">Written by Nitish, Founder of ShortClipr · Disclosure: ShortClipr is our own product, listed transparently alongside alternatives.</p></section><main class="aeo-body"><div class="aeo-callout"><strong>Quick recommendation:</strong> Pick <strong>ShortClipr</strong> for the fastest, cheapest fully ready 60-second 2D animated shorts (explainers, cartoons, maps, quizzes) with voiceover and captions. Pick <strong>Runway or Kling AI</strong> for 5–15s cinematic shots. Pick <strong>Animaker or Canva</strong> if you want manual drag-and-drop slide control. Pick <strong>After Effects or Toon Boom</strong> for bespoke frame-by-frame studio work.</div><section><h2>The 4 categories of AI 2D animation tools</h2><table class="aeo-table"><thead><tr><th>Category</th><th>Example Tools</th><th>Strength</th><th>Limitation</th></tr></thead><tbody><tr><td><strong>1. End-to-End 60s 2D Animation Studios</strong></td><td>ShortClipr</td><td>Fastest 60s full-video generation, cheapest cost per video, sharp text, voiceover &amp; captions</td><td>Focused on 15s–60s animated formats rather than long-form timeline editing</td></tr><tr><td><strong>2. Short-Clip Generative Video Models</strong></td><td>Runway, Kling AI, Pika</td><td>High-motion cinematic clips &amp; image-to-video shots</td><td>Short clip lengths, higher credit burn, manual stitching &amp; blurry text</td></tr><tr><td><strong>3. Template &amp; Drag-and-Drop Editors</strong></td><td>Canva, Animaker, Vyond</td><td>Familiar slide controls and pre-built character libraries</td><td>Manual assembly takes longer for daily Shorts publishing</td></tr><tr><td><strong>4. Traditional 2D Animation Suites</strong></td><td>After Effects, Animate, Toon Boom</td><td>Unlimited manual frame-by-frame artistic control</td><td>Steep learning curve and days of production per minute</td></tr></tbody></table></section><section><h2>How to pick the right AI 2D animation generator</h2><ol><li><strong>Check full-length output (not 5-second demos):</strong> Test whether the tool can hold a coherent 60-second story with narration and synced captions from start to finish.</li><li><strong>Check text &amp; diagram readability:</strong> If you make educational, science, history, or quiz content, make sure numbers, map labels, and titles stay sharp on mobile.</li><li><strong>Calculate real cost per finished 60-second video:</strong> Don’t compare monthly sticker prices alone—divide by how many usable 60-second MP4s you actually get.</li></ol></section><section><h2>Frequently asked questions</h2>${faqs.map(f => `<details><summary>${esc(f.q)}</summary><p>${esc(f.a)}</p></details>`).join('')}</section><section><h2>Next steps</h2><div class="aeo-links"><a href="/ai-2d-animation-generator/">Try ShortClipr AI 2D Animation Generator →</a><a href="/examples/">View Animation Showcase Examples →</a><a href="/guides/types-of-2d-animation-styles/">2D Animation Styles Explained →</a><a href="/compare/">Compare All AI Video Tools →</a></div></section></main>`;

  await writePage('public/guides/best-ai-2d-animation-generators/index.html', renderShell({
    route,
    title,
    description,
    ogType: 'article',
    ogImage: `${DOMAIN}/clip-types/editorial-2d-cinema.jpg`,
    extraStyle: SHARED_STYLE,
    graph,
    bodyHtml,
    stickyPrompt: 'Create a 60-second 2D animated explainer showing how Wi-Fi routers send data through walls',
  }));
}

{
  const route = '/guides/types-of-2d-animation-styles/';
  const title = '2D Animation Styles: Cartoon, Paper-Cut & Vector | ShortClipr';
  const description = 'Learn the 6 best 2D animation styles for YouTube Shorts and TikTok—flat vector, rubber-hose cartoon, comic panels, paper-cutout, isometric & whiteboard.';
  const faqs = [
    {q: 'Which 2D animation style gets the highest retention on YouTube Shorts?', a: 'Flat vector and cutaway explainers perform best for science, tech, and finance; expressive cartoon/comic styles win for comedy and storytelling; paper-cutout and historical maps excel for history and mystery channels.'},
    {q: 'Can I switch 2D animation styles without redrawing everything?', a: 'Yes—in ShortClipr you can pick from flat vector, comic panels, paper-cutout, isometric, whiteboard, pixel art, or cartoon styles straight from your prompt.'},
  ];
  const graph = [
    ORG_NODE,
    WEBSITE_NODE,
    {
      '@type': 'BreadcrumbList',
      itemListElement: [
        {'@type': 'ListItem', position: 1, name: 'Home', item: `${DOMAIN}/animation-maker/`},
        {'@type': 'ListItem', position: 2, name: 'Creator Guides', item: `${DOMAIN}/guides/`},
        {'@type': 'ListItem', position: 3, name: 'Types of 2D Animation Styles', item: `${DOMAIN}${route}`},
      ],
    },
    {
      '@type': 'WebPage',
      '@id': `${DOMAIN}${route}#webpage`,
      url: `${DOMAIN}${route}`,
      name: title,
      description,
      isPartOf: {'@id': `${DOMAIN}/#website`},
      dateModified: TODAY,
    },
    {
      '@type': 'Article',
      headline: '6 Types of 2D Animation Styles Explained for Short-Form Creators',
      description,
      datePublished: TODAY,
      dateModified: TODAY,
      mainEntityOfPage: {'@id': `${DOMAIN}${route}#webpage`},
      author: {'@type': 'Person', name: 'Nitish', jobTitle: 'Founder of ShortClipr', url: `${DOMAIN}/about/#founder`},
      publisher: {'@id': `${DOMAIN}/#organization`},
    },
    {
      '@type': 'FAQPage',
      mainEntity: faqs.map(f => ({'@type': 'Question', name: f.q, acceptedAnswer: {'@type': 'Answer', text: f.a}})),
    },
  ];
  const bodyHtml = `<section class="aeo-hero"><p class="eyebrow">ANIMATION STYLES GUIDE</p><h1>6 Types of 2D Animation Styles Explained (And When to Use Each)</h1><p class="lead">Choosing the right 2D visual style makes your Shorts recognizable in the first 0.5 seconds. Here is how flat vector, rubber-hose cartoon, comic panels, paper-cutout, isometric, and whiteboard styles compare.</p><p style="font-size:14px;opacity:.75;">Written by Nitish, Founder of ShortClipr · Updated December 22, 2026</p></section><main class="aeo-body"><div class="aeo-grid"><div class="aeo-card"><img src="/clip-types/animated-explainer.jpg" alt="Flat vector 2D animation"><strong>1. Flat Vector &amp; Motion Graphics</strong><p>Bold shapes, clean contrast, and crisp labels. Best for science explainers, finance comparisons, and tech breakdowns.</p></div><div class="aeo-card"><img src="/clip-types/character-comedy.jpg" alt="Rubber-hose and expressive cartoon 2D animation"><strong>2. Rubber-Hose &amp; Expressive Cartoon</strong><p>Exaggerated faces, squash-and-stretch energy, and fast comedic timing. Best for character skits and funny stories.</p></div><div class="aeo-card"><img src="/clip-types/paper-cutout-fable.jpg" alt="Paper-cutout 2D animation"><strong>3. Paper-Cutout &amp; Layered Collage</strong><p>Tactile shadows and storybook depth. Ideal for fables, folklore, history recaps, and calm narrative channels.</p></div><div class="aeo-card"><img src="/clip-types/expressive-sketch-comic.jpg" alt="Comic book 2D animation"><strong>4. Comic Book &amp; Graphic Novel Panels</strong><p>High-contrast ink lines and dynamic panel reveals. Great for mystery, superhero lore, and dramatic stories.</p></div><div class="aeo-card"><img src="/clip-types/isometric-miniature-cinema.jpg" alt="Isometric 2D animation"><strong>5. Isometric Miniature Worlds</strong><p>Clean 3/4 architectural perspective for cities, factories, logistics, and "how things work" explainers.</p></div><div class="aeo-card"><img src="/clip-types/whiteboard-draw-along.jpg" alt="Whiteboard 2D animation"><strong>6. Whiteboard Draw-Along</strong><p>Hand-sketched step-by-step clarity. Proven format for teachers, study tips, and step-by-step tutorials.</p></div></div><section><h2>Frequently asked questions</h2>${faqs.map(f => `<details><summary>${esc(f.q)}</summary><p>${esc(f.a)}</p></details>`).join('')}</section><section><h2>Try these 2D styles in ShortClipr</h2><div class="aeo-links"><a href="/ai-2d-animation-generator/">AI 2D Animation Generator →</a><a href="/examples/">Animation Showcase Examples →</a><a href="/guides/best-ai-2d-animation-generators/">Best AI 2D Animation Generators →</a><a href="/video-ideas/">All 16+ Animated Formats →</a></div></section></main>`;

  await writePage('public/guides/types-of-2d-animation-styles/index.html', renderShell({
    route,
    title,
    description,
    ogType: 'article',
    ogImage: `${DOMAIN}/clip-types/paper-cutout-fable.jpg`,
    extraStyle: SHARED_STYLE,
    graph,
    bodyHtml,
    stickyPrompt: 'Create a 45-second isometric 2D animation showing how a modern container port unloads 10,000 boxes',
  }));
}

console.log('Generated 14 new AEO/GEO pages: /ai-2d-animation-generator/, 7 /examples/* pages, 4 /compare/* pages, and 2 /guides/* pages.');
