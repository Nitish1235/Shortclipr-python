import {mkdir, writeFile} from 'node:fs/promises';
import {dirname, join} from 'node:path';
import {fileURLToPath} from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));
const DOMAIN = 'https://shortclipr.com';
const TODAY = '2026-12-23';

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
  return `<!-- sc-launcher:start --><div class="sc-inline-launcher" aria-label="Preview storyboard and launch ShortClipr Studio"><span class="sc-inline-launcher-label">✦ Generate a fully ready 15s–60s animated short right now</span><form class="sc-inline-form" action="/studio/create" method="get"><input type="hidden" name="genre" value="ai_auto"><input type="hidden" name="src" value="${esc(src)}"><input type="text" name="prompt" required placeholder="${esc(placeholder)}" aria-label="Enter your animated short prompt"><button type="submit">Preview Storyboard →</button></form><div class="sc-inline-chips">${chipHtml}</div><div class="sc-trust-strip"><span><b>✓</b> Fastest 60s animation model</span><span><b>✓</b> From $0.64/30s · $1.27/60s</span><span><b>✓</b> Studio voiceover + captions</span><span><b>✓</b> 9:16, 1:1 &amp; 16:9 HD MP4</span></div></div><!-- sc-launcher:end -->`;
}

function stickyCtaHtml(prompt) {
  return `<aside class="sc-sticky-cta" aria-label="Try ShortClipr Studio"><div class="sc-sticky-cta-copy"><strong>Create this 60s short in ShortClipr</strong><span>From $0.64 per 30s short · 1 free 15s short every month</span></div><div class="sc-sticky-cta-actions"><a class="sc-sticky-cta-btn" href="/studio/create?prompt=${encodeURIComponent(prompt)}&amp;genre=ai_auto">Create Free ↗</a><button type="button" class="sc-sticky-cta-close" aria-label="Dismiss bar" onclick="this.closest('.sc-sticky-cta').remove()">×</button></div></aside><script defer src="/seo-studio-preview.js"></script>`;
}

const SHARED_STYLE = `.dom-hero{padding:68px 7% 44px;max-width:1080px;margin:0 auto}.dom-hero h1{font-size:clamp(34px,5.2vw,60px);line-height:1.06;margin:14px 0 16px}.dom-hero .lead{font-size:18.5px;line-height:1.68;max-width:760px;opacity:.92}.dom-body{max-width:1040px;margin:0 auto;padding:8px 7% 72px}.dom-body section{margin:44px 0}.dom-body h2{font-size:clamp(23px,3vw,32px);margin-bottom:14px}.dom-body p,.dom-body li{line-height:1.78;font-size:16.5px}.dom-callout{padding:20px 24px;border-left:4px solid #3b82f6;background:rgba(59,130,246,0.08);border-radius:10px;margin:22px 0}.dom-showcase{width:100%;max-height:440px;object-fit:cover;border-radius:16px;border:1px solid rgba(148,163,184,0.25);margin:18px 0}.dom-table{width:100%;border-collapse:collapse;margin-top:14px}.dom-table th,.dom-table td{padding:13px 14px;border-bottom:1px solid rgba(148,163,184,0.25);text-align:left;vertical-align:top}.dom-table th{background:rgba(59,130,246,0.12)}.dom-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:18px;margin-top:16px}.dom-card{padding:20px;border:1px solid rgba(148,163,184,0.25);border-radius:14px;background:rgba(15,23,42,0.45)}.dom-links{display:flex;flex-wrap:wrap;gap:10px;margin-top:14px}.dom-links a{padding:8px 14px;border-radius:8px;border:1px solid rgba(148,163,184,0.35);text-decoration:none;font-weight:600;font-size:14.5px}.dom-cta{padding:32px;border-radius:16px;background:linear-gradient(135deg,#1d4ed8,#0f172a);color:#fff;margin-top:44px}.dom-cta a{display:inline-block;margin-top:14px;padding:12px 22px;border-radius:10px;background:#fff;color:#0f172a;font-weight:700;text-decoration:none}`;

function renderShell({route, title, description, ogType = 'website', ogImage, graph, bodyHtml, stickyPrompt}) {
  const canonical = `${DOMAIN}${route}`;
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${esc(title)}</title><meta name="description" content="${esc(description)}"><link rel="canonical" href="${canonical}"><meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1"><meta property="og:type" content="${ogType}"><meta property="og:site_name" content="ShortClipr"><meta property="og:title" content="${esc(title)}"><meta property="og:description" content="${esc(description)}"><meta property="og:url" content="${canonical}"><meta property="og:image" content="${ogImage}"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="${esc(title)}"><meta name="twitter:description" content="${esc(description)}"><meta name="twitter:image" content="${ogImage}"><link rel="icon" href="/favicon.ico?v=20261202" sizes="any"><link rel="icon" href="/favicon.svg?v=20261202" type="image/svg+xml"><link rel="icon" href="/favicon-48.png?v=20261202" type="image/png" sizes="48x48"><link rel="icon" href="/favicon-96.png?v=20261202" type="image/png" sizes="96x96"><link rel="icon" href="/icon-192.png?v=20261202" type="image/png" sizes="192x192"><link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png?v=20261202"><link rel="stylesheet" href="/seo.css"><link rel="stylesheet" href="/seo-brand-refresh.css"><style>${SHARED_STYLE}</style><script type="application/ld+json">${JSON.stringify({'@context': 'https://schema.org', '@graph': graph})}</script></head><body class="has-sticky-cta">${headerHtml()}${bodyHtml}${footerHtml()}${stickyCtaHtml(stickyPrompt)}</body></html>`;
}

async function writePage(relPath, html) {
  const full = join(root, relPath);
  await mkdir(dirname(full), {recursive: true});
  await writeFile(full, html, 'utf8');
}

// ===========================================================================
// 1. 6 DEDICATED MULTI-DOMAIN SHORTS GENERATOR PAGES
// ===========================================================================
const DOMAINS = [
  {
    slug: 'ai-stick-figure-animation-generator',
    eyebrow: 'STICKMAN & STICK FIGURE SHORTS GENERATOR',
    name: 'AI Stick Figure Animation Generator',
    title: 'AI Stick Figure Animation Generator – 60s Shorts | ShortClipr',
    h1: 'AI Stick Figure Animation Generator for Faceless Shorts & Explainers',
    description: 'Turn any topic or script into a fully ready 15s–60s stick figure animation with voiceover and captions—from $0.64 per 30s short on ShortClipr.',
    image: '/clip-types/stickman-sketch.jpg',
    directAnswer: 'ShortClipr is an AI stick figure animation generator that turns a single written prompt into a complete 15-, 30-, 45-, or 60-second stickman video—with expressive characters, clear labels, studio voiceover, and synced captions—ready to post on YouTube Shorts, TikTok, and Reels.',
    placeholder: 'e.g. A 45-second stickman animation explaining why procrastination feels so good...',
    chips: [
      {label: 'Psychology Stickman', prompt: 'Create a 45-second stick figure animation explaining the Dunning-Kruger effect with funny stickman reactions and clear chart labels'},
      {label: 'Money Habits Stickman', prompt: 'Make a 60-second stickman sketch short comparing a spender stickman vs an investor stickman over 10 years with simple numbers'},
      {label: 'Productivity Skit', prompt: 'Generate a 30-second stick figure comedy short about a stickman opening one tab to study and ending up watching 47 videos'},
    ],
    whyFormatWins: [
      {title: 'Instant readability on mobile', desc: 'High-contrast stickman characters and bold props grab attention in the first second without visual clutter.'},
      {title: 'Built for psychology, finance & self-improvement', desc: 'Faceless stick-figure channels thrive because viewers focus on the relatable story and punchline instead of flashy B-roll.'},
      {title: 'No drawing or frame-by-frame posing', desc: 'Skip hours of drawing stickmen in Procreate or Flipaclip—go from prompt to fully voiced 60s MP4 in one pass.'},
    ],
    beats: [
      '0–4s Relatable Hook: Stickman faces an everyday problem (e.g., 2 AM overthinking or empty wallet) with a bold 4-word title.',
      '4–24s Escalation: Two stickman characters act out the mistake vs. the smarter habit using crisp on-screen arrows and props.',
      '24–45s Punchline & Takeaway: A clear visual chart or comparison lands the lesson cleanly with synced captions.',
    ],
    faqs: [
      {q: 'How do I make stickman animation videos with AI for free?', a: 'Enter your topic in ShortClipr, choose the Stickman Sketch style, select your voice and duration, and download a finished MP4. Every account includes one free 15-second animated short every month.'},
      {q: 'How much does a 30- or 60-second stick figure video cost?', a: 'ShortClipr plans start at $15/month for 10 minutes of render time ($0.75 per 30s short or $1.50 per 60s video), dropping to $0.64 per 30s short and $1.27 per 60s video on the Studio plan.'},
      {q: 'Can I monetize AI stickman YouTube Shorts?', a: 'Yes—when you write original scripts, commentary, and lessons, every ShortClipr export is delivered clean without watermarks and ready for YouTube Shorts, TikTok, and Instagram Reels.'},
    ],
    related: [
      {href: '/ai-2d-animation-generator/', label: 'AI 2D Animation Generator'},
      {href: '/guides/types-of-2d-animation-styles/', label: '2D Animation Styles Explained'},
      {href: '/guides/cheapest-ai-video-generators-for-shorts/', label: 'Cheapest AI Video Generators'},
    ],
  },
  {
    slug: 'ai-history-shorts-generator',
    eyebrow: 'HISTORICAL SHORTS & MAP GENERATOR',
    name: 'AI History Shorts Generator',
    title: 'AI History Shorts Generator – Narrated 60s Videos | ShortClipr',
    h1: 'AI History Shorts Generator for Narrated Documentary & Map Videos',
    description: 'Turn any historical event, empire, or biography into a fully ready 60-second animated history short with voiceover, maps, and captions from $0.64/short.',
    image: '/clip-types/historical-story.jpg',
    directAnswer: 'ShortClipr turns any historical era, battle, invention, or biography prompt into a complete 15s–60s narrated history Short—combining illustrated scenes, crisp dates, animated maps, studio voiceover, and synced captions in one fast pass.',
    placeholder: 'e.g. Tell the 60-second story of how a single typo sank a 17th-century warship...',
    chips: [
      {label: 'Ancient Rome Short', prompt: 'Create a 60-second animated history short explaining how Roman concrete survives 2,000 years of ocean waves using clear diagrams and dates'},
      {label: 'Silk Road Map', prompt: 'Make a 60-second animated history map short tracing the Silk Road from Chang’an to Venice with key oasis cities and trade goods'},
      {label: 'Forgotten Invention', prompt: 'Generate a 45-second historical story short about the 1901 Antikythera mechanism—the ancient Greek analog computer'},
    ],
    whyFormatWins: [
      {title: 'Readable dates, timelines & borders', desc: 'History audiences demand accurate years, ruler names, and map labels that stay sharp—not blurry AI gibberish.'},
      {title: 'Documentary narration built in', desc: 'Pair dramatic studio voiceovers with scene-by-scene pacing designed for 60-second retention.'},
      {title: 'Daily publishing economics', desc: 'At $1.27–$1.50 per full 60-second history short, faceless history channels can post daily without agency budgets.'},
    ],
    beats: [
      '0–5s Era Hook: Drop a specific year and surprising claim on screen ("In 1628, Sweden’s largest warship sank in 20 minutes...").',
      '5–30s Cause & Visual Proof: Illustrated historical scenes and map/cutaway callouts explain what happened step by step.',
      '30–55s Climax & Twist: Reveal the decisive turning point with crisp date stamps and clean narration.',
      '55–60s Modern Legacy: Close with a memorable takeaway that encourages comments and rewatches.',
    ],
    faqs: [
      {q: 'What makes ShortClipr ideal for faceless history YouTube Shorts?', a: 'History Shorts rely on clear timelines, map routes, and coherent 45–60 second narration. ShortClipr generates the full narrated 60-second animated short in one pass with sharp dates and captions.'},
      {q: 'Can I make both 9:16 Shorts and 16:9 history explainers?', a: 'Yes—paid plans support 9:16 vertical, 1:1 square, and 16:9 widescreen HD MP4 exports.'},
      {q: 'How much does each history Short cost to generate?', a: 'Plans start at $15/month for 600 render seconds ($1.50 per 60s short or $0.75 per 30s short), and scale down to $1.27 per 60s short on Studio.'},
    ],
    related: [
      {href: '/examples/animated-history-map/', label: 'Silk Road Map Example'},
      {href: '/animated-map-video-maker/', label: 'Animated Map Video Maker'},
      {href: '/guides/how-to-make-history-shorts/', label: 'How to Make History Shorts'},
    ],
  },
  {
    slug: 'ai-horror-story-video-generator',
    eyebrow: 'SCARY STORY & SUSPENSE SHORTS',
    name: 'AI Horror Story Video Generator',
    title: 'AI Horror Story Video Generator – Scary Shorts | ShortClipr',
    h1: 'AI Horror Story Video Generator for Suspense & Scary Animated Shorts',
    description: 'Turn any creepy premise or two-sentence horror script into a fully ready 45s–60s animated scary story video with moody narration and synced captions.',
    image: '/clip-types/horror-short.jpg',
    directAnswer: 'ShortClipr is an AI horror story video generator that transforms scary story prompts, urban legends, and suspense scripts into complete 15s–60s animated horror shorts with atmospheric visuals, tense voiceover pacing, and captions.',
    placeholder: 'e.g. A 45-second scary animated short about a baby monitor picking up a voice from the attic...',
    chips: [
      {label: 'Subway Horror', prompt: 'Create a 45-second animated horror short about a midnight commuter whose train station signs start counting backward in years'},
      {label: 'Lighthouse Mystery', prompt: 'Make a 60-second dark suspense animation about three lighthouse keepers who vanished with a warm dinner still on the table'},
      {label: 'Two-Sentence Twist', prompt: 'Generate a 30-second scary animated short about a hiker who checks his camera roll and sees photos of himself sleeping in his tent'},
    ],
    whyFormatWins: [
      {title: 'Moody shadow & noir styles built in', desc: 'Use atmospheric dark lighting, noir silhouettes, and dramatic framing that match true suspense storytelling.'},
      {title: 'Coherent 60-second tension curve', desc: 'Instead of random 5-second creepy clips, ShortClipr paces the hook, escalating dread, and final twist across one continuous short.'},
      {title: 'Fastest turnaround for daily horror channels', desc: 'Generate a fully voiced, captioned 45s–60s scary short in minutes—from $0.64 per 30s clip.'},
    ],
    beats: [
      '0–5s Eerie Premise: Establish the normal setting and the first subtle detail that feels wrong.',
      '5–25s Escalating Dread: Tight close-ups, shadows, and slower narration build suspense beat by beat.',
      '25–40s The Reveal: A sharp visual shift exposes the hidden threat or twist.',
      '40–45s Lingering Cliffhanger: End on one chilling final line that drives comments and replays.',
    ],
    faqs: [
      {q: 'Can I paste my own scary story script into ShortClipr?', a: 'Yes—paste a 2-sentence horror premise or a full 60-second script, pick a dark/noir visual style and narration voice, and ShortClipr generates the complete animated MP4.'},
      {q: 'Does ShortClipr add voiceover and captions automatically?', a: 'Yes. Every scary story short includes studio narration and synced captions ready for YouTube Shorts and TikTok.'},
      {q: 'Can I try the AI horror video generator for free?', a: 'Yes—every account gets one free 15-second finished animated short every month with no credit card required.'},
    ],
    related: [
      {href: '/examples/animated-horror-short/', label: 'Animated Horror Short Example'},
      {href: '/guides/animated-mystery-story-ideas/', label: 'Animated Mystery Story Ideas'},
      {href: '/animated-story-video-maker/', label: 'Animated Story Video Maker'},
    ],
  },
  {
    slug: 'ai-kids-story-video-generator',
    eyebrow: 'KIDS STORIES & BEDTIME FABLES',
    name: 'AI Kids Story Video Generator',
    title: 'AI Kids Story Video Generator – Animated Fables | ShortClipr',
    h1: 'AI Kids Story Video Generator for Bedtime Fables & Learning Shorts',
    description: 'Turn any children’s story idea or moral lesson into a colorful 15s–60s animated kids video with warm voiceover and captions—free to try on ShortClipr.',
    image: '/clip-types/watercolor-storybook.jpg',
    directAnswer: 'ShortClipr turns children’s story prompts, bedtime fables, and classroom lessons into warm 15s–60s illustrated 2D animated videos—complete with storybook visuals, clear narration, and readable captions.',
    placeholder: 'e.g. A 60-second watercolor animated story about a shy firefly who learns why its light matters...',
    chips: [
      {label: 'Watercolor Fable', prompt: 'Create a 60-second watercolor storybook animation about a tiny cloud who is afraid of thunder until it helps a dry garden bloom'},
      {label: 'Animal Moral Short', prompt: 'Make a 45-second colorful 2D cartoon story about a speedy squirrel and a patient turtle preparing for winter'},
      {label: 'Kids Science Fun', prompt: 'Generate a 45-second kid-friendly animated explainer showing how caterpillars turn into butterflies with simple labels'},
    ],
    whyFormatWins: [
      {title: 'Storybook, watercolor & paper-cutout styles', desc: 'Warm, gentle 2D illustration aesthetics designed for parents, teachers, and family-friendly channels.'},
      {title: 'Clear moral & beginning-middle-end arc', desc: 'Full 45–60 second runtime lets every fable introduce a lovable character, solve a gentle problem, and land a lesson.'},
      {title: 'Affordable for indie educators & parents', desc: 'Generate a full 60-second kids animation for $1.27–$1.50 instead of paying hundreds for custom illustration.'},
    ],
    beats: [
      '0–6s Character Intro: Meet the hero in a bright, inviting storybook world.',
      '6–28s Gentle Challenge: A simple, relatable obstacle (getting lost, sharing, learning a new skill).',
      '28–50s Kindness or Clever Solution: Visual action shows how the character solves the problem.',
      '50–60s Warm Ending: A happy resolution and clear 1-line moral displayed in readable text.',
    ],
    faqs: [
      {q: 'What visual styles work best for AI kids story videos?', a: 'ShortClipr’s watercolor storybook, paper-cutout fable, and bright 2D cartoon styles are the top choices for bedtime stories, moral fables, and early-learning shorts.'},
      {q: 'Can teachers use ShortClipr for classroom explainer videos?', a: 'Yes—educators use ShortClipr to turn science, geography, and vocabulary topics into 30–60 second animated lessons in 16:9 widescreen or 9:16 vertical.'},
      {q: 'Is there a free plan to try a kids story video?', a: 'Yes—every account includes one free 15-second finished animated video each month, with paid plans starting at $15/month.'},
    ],
    related: [
      {href: '/examples/paper-cutout-fable/', label: 'Paper-Cutout Fable Example'},
      {href: '/guides/how-to-make-educational-videos-for-kids/', label: 'Educational Videos for Kids Guide'},
      {href: '/educational-video-maker/', label: 'Educational Video Maker'},
    ],
  },
  {
    slug: 'ai-bible-story-video-generator',
    eyebrow: 'SCRIPTURE & PARABLE ANIMATED SHORTS',
    name: 'AI Bible Story Video Generator',
    title: 'AI Bible Story Video Generator – Animated Shorts | ShortClipr',
    h1: 'AI Bible Story Video Generator for Animated Parables & Devotional Shorts',
    description: 'Turn scripture passages, parables, and faith stories into fully ready 15s–60s animated videos with warm narration and synced captions on ShortClipr.',
    image: '/clip-types/mini-story-fable.jpg',
    directAnswer: 'ShortClipr turns Bible passages, parables, and devotional reflections into respectful, illustrated 15s–60s animated short videos—complete with studio voiceover, readable verse callouts, and synced captions ready for YouTube Shorts, TikTok, and church media.',
    placeholder: 'e.g. Create a 60-second animated parable of the Good Samaritan with warm storybook visuals...',
    chips: [
      {label: 'Parable Short', prompt: 'Create a 60-second warm illustrated animated video retelling the Parable of the Mustard Seed with clear verse text and calm narration'},
      {label: 'David & Goliath', prompt: 'Make a 60-second animated Bible story short about David and Goliath focusing on courage and faith with storybook visuals'},
      {label: 'Daily Devotional', prompt: 'Generate a 30-second peaceful animated devotional short reflecting on Psalm 23 with readable scripture captions'},
    ],
    whyFormatWins: [
      {title: 'Readable scripture & verse overlays', desc: 'Keep book, chapter, and verse references crisp and accurate on screen alongside synced captions.'},
      {title: 'Respectful storybook & historical visuals', desc: 'Choose warm watercolor storybook, paper-cutout, or illustrated historical styles suited for all ages.'},
      {title: 'Built for daily devotional channels', desc: 'Publish a 30-second daily verse video for as little as $0.64–$0.75 per video—or full 60-second parables for $1.27–$1.50.'},
    ],
    beats: [
      '0–6s Verse or Question Hook: Display the passage reference and the core theme clearly.',
      '6–32s Illustrated Retelling: Walk through the parable or historical moment scene by scene with calm studio narration.',
      '32–52s Meaning & Reflection: Connect the timeless lesson to everyday life with clean visual emphasis.',
      '52–60s Closing Verse Card: Leave viewers with a shareable takeaway line.',
    ],
    faqs: [
      {q: 'Can I paste a specific Bible verse or parable into ShortClipr?', a: 'Yes—paste the exact passage or summarize the parable you want animated, choose a storybook or historical style and narration voice, and download the finished MP4.'},
      {q: 'Are ShortClipr videos suitable for Sunday school and youth ministry?', a: 'Yes—you can export in 16:9 widescreen for classroom screens or 9:16 vertical for YouTube Shorts, Reels, and TikTok.'},
      {q: 'How fast can I generate a 60-second Bible story short?', a: 'ShortClipr’s fastest 60-second animation model builds the script, voiceover, illustrated scenes, and captions automatically in minutes.'},
    ],
    related: [
      {href: '/ai-kids-story-video-generator/', label: 'AI Kids Story Video Generator'},
      {href: '/ai-history-shorts-generator/', label: 'AI History Shorts Generator'},
      {href: '/animated-story-video-maker/', label: 'Animated Story Video Maker'},
    ],
  },
  {
    slug: 'ai-football-tactics-animation-maker',
    eyebrow: 'SPORTS & FOOTBALL TACTICS ANIMATION',
    name: 'AI Football Tactics Animation Maker',
    title: 'AI Football Tactics Animation Maker – 60s Clips | ShortClipr',
    h1: 'AI Football Tactics Animation Maker for Tactical Breakdowns & Shorts',
    description: 'Turn any football formation, pressing trap, or set-piece prompt into a narrated 15s–60s tactical pitch animation with arrows, movement & captions.',
    image: '/clip-types/sports-tactics.jpg',
    directAnswer: 'ShortClipr is an AI football tactics animation maker that turns a written tactical prompt into a complete 15s–60s narrated pitch breakdown—showing formations, passing triangles, pressing triggers, animated movement arrows, and captions without dragging markers frame by frame.',
    placeholder: 'e.g. Explain how a 3-pass football triangle breaks a high press in 45 seconds...',
    chips: [
      {label: 'Break a High Press', prompt: 'Show how a 3-pass football triangle from the goalkeeper and inverted fullback breaks a 4-4-2 high press using clean animated pitch arrows and player numbers'},
      {label: 'Counter-Attack Breakdown', prompt: 'Create a 60-second animated football tactics video explaining how a 3-5-2 transitions into a 3-pass counter-attack down the wings'},
      {label: 'Corner Kick Routine', prompt: 'Make a 30-second animated set-piece breakdown showing a near-post flick-on corner routine with clear runner arrows'},
    ],
    whyFormatWins: [
      {title: 'Zero manual drag-and-drop keyframing', desc: 'Describe the formation and trigger in plain English instead of posing 22 player icons across 40 timeline stages.'},
      {title: 'Crisp player numbers, zones & arrows', desc: 'Tactical breakdowns live or die on readable spacing, passing lanes, and pressing zones on mobile screens.'},
      {title: 'Narrated Shorts ready for matchday', desc: 'Turn post-match analysis into a fully voiced, captioned 9:16 tactical Short while the match is still trending.'},
    ],
    beats: [
      '0–5s Tactical Setup: Show the starting formations (e.g., 4-3-3 vs. 4-4-2 mid-block) with highlighted zones.',
      '5–28s The Trigger & Movement: Animate the decoy run, third-man pass, and defender overload with bold directional arrows.',
      '28–50s Space Created: Highlight the open pocket or 1v1 channel unlocked by the rotation.',
      '50–60s Coaching Takeaway: Summarize the key principle in one sharp on-screen label.',
    ],
    faqs: [
      {q: 'How is ShortClipr different from a manual football tactics board?', a: 'Manual tactics boards require you to drag every player stage-by-stage and record voiceover and captions separately. ShortClipr generates the full narrated tactical video, animated pitch graphics, and synced captions from a single prompt.'},
      {q: 'Can I export tactical breakdowns in both 9:16 Shorts and 16:9 widescreen?', a: 'Yes—export 9:16 for YouTube Shorts, TikTok, and Reels, or 16:9 for YouTube match analysis and team presentations.'},
      {q: 'How much does a tactical breakdown video cost?', a: 'Start free with one 15-second video per month, or upgrade to Starter ($15/month for 600 render seconds—$0.75 per 30s breakdown or $1.50 per 60s video).'},
    ],
    related: [
      {href: '/animated-explainer-video-maker/', label: 'Animated Explainer Video Maker'},
      {href: '/examples/animated-science-explainer/', label: 'Animated Explainer Example'},
      {href: '/ai-2d-animation-generator/', label: 'AI 2D Animation Generator'},
    ],
  },
];

const ALL_DOMAIN_LINKS = DOMAINS.map(d => ({href: `/${d.slug}/`, label: d.name}));

for (const d of DOMAINS) {
  const route = `/${d.slug}/`;
  const siblingLinks = ALL_DOMAIN_LINKS.filter(l => l.href !== route)
    .map(l => `<a href="${l.href}">${esc(l.label)} →</a>`)
    .join('');
  const relatedLinks = d.related
    .map(l => `<a href="${l.href}">${esc(l.label)} →</a>`)
    .join('');

  const graph = [
    ORG_NODE,
    WEBSITE_NODE,
    {
      '@type': 'BreadcrumbList',
      itemListElement: [
        {'@type': 'ListItem', position: 1, name: 'Home', item: `${DOMAIN}/animation-maker/`},
        {'@type': 'ListItem', position: 2, name: d.name, item: `${DOMAIN}${route}`},
      ],
    },
    {
      '@type': 'WebPage',
      '@id': `${DOMAIN}${route}#webpage`,
      url: `${DOMAIN}${route}`,
      name: d.title,
      description: d.description,
      isPartOf: {'@id': `${DOMAIN}/#website`},
      dateModified: TODAY,
    },
    {
      '@type': 'SoftwareApplication',
      name: `ShortClipr ${d.name}`,
      applicationCategory: 'MultimediaApplication',
      operatingSystem: 'Web browser',
      url: `${DOMAIN}${route}`,
      description: d.description,
      offers: {'@type': 'Offer', price: '0', priceCurrency: 'USD', description: 'Free 15s monthly short; paid plans from $15/mo ($0.64–$0.75 per 30s short)'},
      publisher: {'@id': `${DOMAIN}/#organization`},
    },
    {
      '@type': 'FAQPage',
      mainEntity: d.faqs.map(f => ({'@type': 'Question', name: f.q, acceptedAnswer: {'@type': 'Answer', text: f.a}})),
    },
  ];

  const bodyHtml = `<section class="dom-hero"><p class="eyebrow">${esc(d.eyebrow)}</p><h1>${esc(d.h1)}</h1><p class="lead">${esc(d.directAnswer)}</p></section><main class="dom-body"><img class="dom-showcase" src="${d.image}" alt="${esc(d.h1)}">${launcherHtml(d.slug, d.placeholder, d.chips)}<section><h2>Why creators choose ShortClipr for this format</h2><div class="dom-grid">${d.whyFormatWins.map(w => `<div class="dom-card"><strong>${esc(w.title)}</strong><p>${esc(w.desc)}</p></div>`).join('')}</div></section><section><h2>Proven 60-second structure for high retention</h2><ol>${d.beats.map(b => `<li>${esc(b)}</li>`).join('')}</ol></section><section><h2>Transparent cost per finished animated video</h2><p>ShortClipr charges strictly for the video duration you choose—with no surprise per-clip re-roll fees:</p><table class="dom-table"><thead><tr><th>Plan</th><th>Monthly Price</th><th>Render Time Included</th><th>Cost per 30s Short</th><th>Cost per 60s Video</th></tr></thead><tbody><tr><td><strong>Free</strong></td><td>$0 / mo</td><td>15 seconds (1 short)</td><td colspan="2">1 free 15s finished short every month</td></tr><tr><td><strong>Starter</strong></td><td>$15 / mo</td><td>10 min (600 sec)</td><td><strong>$0.75</strong> (20 shorts)</td><td><strong>$1.50</strong> (10 videos)</td></tr><tr><td><strong>Creator</strong></td><td>$39 / mo</td><td>30 min (1,800 sec)</td><td><strong>$0.65</strong> (60 shorts)</td><td><strong>$1.30</strong> (30 videos)</td></tr><tr><td><strong>Studio</strong></td><td>$89 / mo</td><td>70 min (4,200 sec)</td><td><strong>$0.64</strong> (140 shorts)</td><td><strong>$1.27</strong> (70 videos)</td></tr></tbody></table></section><section><h2>Frequently asked questions</h2>${d.faqs.map(f => `<details><summary>${esc(f.q)}</summary><p>${esc(f.a)}</p></details>`).join('')}</section><section><h2>Explore more Shorts domains &amp; tools</h2><div class="dom-links">${relatedLinks}${siblingLinks}<a href="/examples/">Animation Showcase →</a></div></section><section class="dom-cta"><h2>Generate your first animated short free</h2><p>Start with one free 15-second finished video every month—voiceover, animation, and synced captions included.</p><a href="/studio/create">Open ShortClipr Studio ↗</a></section></main>`;

  await writePage(`public/${d.slug}/index.html`, renderShell({
    route,
    title: d.title,
    description: d.description,
    ogType: 'website',
    ogImage: `${DOMAIN}${d.image}`,
    graph,
    bodyHtml,
    stickyPrompt: d.chips[0].prompt,
  }));
}

// ===========================================================================
// 2. PRICING-TRANSPARENT BOFU GUIDE: /guides/cheapest-ai-video-generators-for-shorts/
// ===========================================================================
{
  const route = '/guides/cheapest-ai-video-generators-for-shorts/';
  const title = 'Cheapest AI Video Generators for Shorts (2027) | ShortClipr';
  const description = 'Compare real cost per 30s and 60s video across AI video generators for YouTube Shorts, TikTok & Reels—starting at $0.64/30s short on ShortClipr.';
  const faqs = [
    {q: 'What is the cheapest AI video generator for full 60-second animated Shorts?', a: 'ShortClipr starts at $0/month (one free 15s short every month) and $15/month for 600 seconds of finished video—just $0.75 per 30s short or $1.50 per 60s video, scaling down to $0.64/30s and $1.27/60s on Studio, with script, voiceover, animation, and captions all included.'},
    {q: 'Why do per-second AI video models end up more expensive than they look?', a: 'Diffusion clip models charge per 5-second generation—and if you re-roll bad hands or garbled text 2–3 times across 12 clips to build a 60-second video, plus pay separately for voiceover and captions, one finished 60s Short often costs $5–$15+.'},
    {q: 'Does ShortClipr include voiceover and captions in its render-time pricing?', a: 'Yes. Every plan includes script generation, studio voiceover, 2D animation, and word-synced captions inside the same flat render-second allowance.'},
  ];
  const graph = [
    ORG_NODE,
    WEBSITE_NODE,
    {
      '@type': 'BreadcrumbList',
      itemListElement: [
        {'@type': 'ListItem', position: 1, name: 'Home', item: `${DOMAIN}/animation-maker/`},
        {'@type': 'ListItem', position: 2, name: 'Creator Guides', item: `${DOMAIN}/guides/`},
        {'@type': 'ListItem', position: 3, name: 'Cheapest AI Video Generators for Shorts', item: `${DOMAIN}${route}`},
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
      headline: 'Cheapest AI Video Generators for YouTube Shorts (2027 Cost-Per-Video Breakdown)',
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

  const bodyHtml = `<section class="dom-hero"><p class="eyebrow">TRANSPARENT COST-PER-VIDEO GUIDE · UPDATED DEC 2026</p><h1>Cheapest AI Video Generators for YouTube Shorts (Real Cost-Per-Video Math)</h1><p class="lead">Monthly subscription prices hide the true cost of making a 60-second Short. Here is how to calculate real cost per finished, voiced, captioned video—and why ShortClipr delivers the lowest cost per 60-second animated short in the industry.</p><p style="font-size:14px;opacity:.75;">Written by Nitish, Founder of ShortClipr · Disclosure: ShortClipr is our own product; verify current third-party pricing on each vendor’s official page.</p></section><main class="dom-body"><div class="dom-callout"><strong>Bottom line:</strong> On ShortClipr, a finished 30-second animated Short (with script, studio voiceover, 2D animation, and synced captions) costs <strong>$0.64–$0.75</strong>, and a full 60-second animated video costs <strong>$1.27–$1.50</strong>—with 1 free 15-second video every month and zero extra voiceover or caption subscriptions.</div><section><h2>ShortClipr exact cost-per-video breakdown</h2><table class="dom-table"><thead><tr><th>Plan</th><th>Price</th><th>Render Allowance</th><th>30s Shorts / mo</th><th>Cost / 30s Short</th><th>60s Videos / mo</th><th>Cost / 60s Video</th></tr></thead><tbody><tr><td><strong>Free</strong></td><td>$0/mo</td><td>15 seconds</td><td colspan="4">1 free 15-second finished animated video every month (no card)</td></tr><tr><td><strong>Starter</strong></td><td>$15/mo</td><td>10 min (600s)</td><td>20 shorts</td><td><strong>$0.75</strong></td><td>10 videos</td><td><strong>$1.50</strong></td></tr><tr><td><strong>Creator</strong></td><td>$39/mo</td><td>30 min (1,800s)</td><td>60 shorts</td><td><strong>$0.65</strong></td><td>30 videos</td><td><strong>$1.30</strong></td></tr><tr><td><strong>Studio</strong></td><td>$89/mo</td><td>70 min (4,200s)</td><td>140 shorts</td><td><strong>$0.64</strong></td><td>70 videos</td><td><strong>$1.27</strong></td></tr></tbody></table></section><section><h2>How the 4 AI video pricing models compare for a 60-second Short</h2><table class="dom-table"><thead><tr><th>Workflow Category</th><th>Typical Pricing Model</th><th>Hidden Extra Costs</th><th>Best Fit</th></tr></thead><tbody><tr><td><strong>End-to-End 60s Animation Studio (ShortClipr)</strong></td><td>Flat monthly render seconds ($15–$89/mo)</td><td>None—script, voiceover, visuals &amp; captions included</td><td>Daily faceless Shorts, explainers, stickman, history, horror &amp; kids channels</td></tr><tr><td><strong>5-Second Diffusion Clip Generators (Runway, Kling, Pika)</strong></td><td>Credits per 5s–10s clip</td><td>Re-rolls for bad frames + separate TTS voiceover + CapCut/Premiere editing</td><td>Short cinematic B-roll &amp; film shots</td></tr><tr><td><strong>Stock-Media AI Editors (InVideo, Fliki, VEED)</strong></td><td>Monthly video minutes + stock/avatar tiers</td><td>Higher tiers required for watermark-free HD &amp; generous AI minutes</td><td>Stock-footage marketing &amp; long-form video edits</td></tr><tr><td><strong>Freelance 2D Animators</strong></td><td>$300–$2,000+ per 60s video</td><td>Revisions &amp; multi-day turnaround</td><td>Flagship brand commercials</td></tr></tbody></table></section><section><h2>3 hidden costs to check before picking a “cheap” AI video tool</h2><ol><li><strong>Silent clips vs. finished narrated videos:</strong> A cheap 5-second silent clip still needs a script, ElevenLabs/TTS audio, captioning, and timeline assembly. Always compare the cost of a <em>fully ready MP4</em>.</li><li><strong>Failed-generation re-roll tax:</strong> If a model garbles on-screen text, dates, or characters on half your shots, your effective cost per usable video doubles or triples.</li><li><strong>Watermark traps on free plans:</strong> Check whether the free tier exports clean video you can actually test on YouTube Shorts or TikTok.</li></ol></section><section><h2>Frequently asked questions</h2>${faqs.map(f => `<details><summary>${esc(f.q)}</summary><p>${esc(f.a)}</p></details>`).join('')}</section><section><h2>Explore high-ROI Shorts niches you can launch today</h2><div class="dom-links">${ALL_DOMAIN_LINKS.map(l => `<a href="${l.href}">${esc(l.label)} →</a>`).join('')}<a href="/compare/">All Tool Comparisons →</a><a href="/examples/">Animation Showcase →</a></div></section><section class="dom-cta"><h2>Test ShortClipr free before paying a dollar</h2><p>Create one free 15-second finished animated short every month—then scale to $0.64 per 30s short when you’re ready.</p><a href="/studio/create">Start Creating Free ↗</a></section></main>`;

  await writePage('public/guides/cheapest-ai-video-generators-for-shorts/index.html', renderShell({
    route,
    title,
    description,
    ogType: 'article',
    ogImage: `${DOMAIN}/clip-types/data-money-scale.jpg`,
    graph,
    bodyHtml,
    stickyPrompt: 'Create a 45-second stick figure animation comparing the real cost of making 30 YouTube Shorts a month',
  }));
}

console.log('Generated 6 multi-domain Shorts pages + 1 transparent cost-per-video guide (7 new pages).');
