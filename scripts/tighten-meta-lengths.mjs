import {readFile, readdir, writeFile} from 'node:fs/promises';
import {join, relative, sep} from 'node:path';
import {fileURLToPath} from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));

const CURATED_META = {
  'story-machine/index.html': {
    title: 'ShortClipr – Fastest & Cheapest AI Animated Video Maker',
    description: 'The cheapest AI animation & video generator in the industry. Generate fully ready 60-second animated clips with voiceover, captions, maps & stories.',
  },
  'public/about/index.html': {
    title: 'About ShortClipr & Founder Nitish',
    description: 'Meet Nitish, founder of ShortClipr—building the fastest and cheapest AI animation and 60-second video generation studio for creators.',
  },
  'public/ai-cartoon-video-maker/index.html': {
    title: 'AI Cartoon Video Maker – Fast 60s Cartoons | ShortClipr',
    description: 'Turn any prompt into fully ready 15s–60s animated cartoon shorts and character fables with the fastest, cheapest AI cartoon video model.',
  },
  'public/ai-short-video-generator/index.html': {
    title: 'AI Short Video Generator – Fastest 60s Clips | ShortClipr',
    description: 'Generate fully ready 15s–60s animated shorts for YouTube Shorts, TikTok & Reels with the fastest and cheapest AI video model in the industry.',
  },
  'public/animated-explainer-video-maker/index.html': {
    title: 'Animated Explainer Video Maker – 60s Clips | ShortClipr',
    description: 'Create fully ready 60-second animated explainers from any topic with the fastest, most affordable AI animation model—voiceover & captions included.',
  },
  'public/animated-map-video-maker/index.html': {
    title: 'Animated Map Video Maker – History & Routes | ShortClipr',
    description: 'Generate fully ready 15s–60s animated map videos for historical routes, borders, and geography explainers fast—at the lowest cost in the industry.',
  },
  'public/animated-reels-maker/index.html': {
    title: 'Animated Instagram Reels Maker – Fast 9:16 | ShortClipr',
    description: 'Generate fully ready 9:16 animated Instagram Reels in 15s–60s with the fastest, cheapest AI animation model—voiceover and captions included.',
  },
  'public/animated-story-video-maker/index.html': {
    title: 'Animated Story Video Maker – Fast 60s Stories | ShortClipr',
    description: 'Turn any prompt into a fully ready 60-second animated story with characters, narration, and captions using the fastest, cheapest AI animation model.',
  },
  'public/compare/index.html': {
    title: 'ShortClipr vs Other AI Video Tools | Comparisons',
    description: 'Compare ShortClipr’s cheapest, fastest 60-second AI animation models with InVideo AI, CapCut, Canva, Revid, AutoShorts, StoryShort & Faceless.so.',
  },
  'public/compare/autoshorts-alternative/index.html': {
    title: 'AutoShorts.ai Alternative – Cheaper & Faster | ShortClipr',
    description: 'Compare AutoShorts.ai with ShortClipr’s fastest, cheapest 60-second AI animation model for fully ready explainers, maps, diagrams, and quizzes.',
  },
  'public/compare/canva-alternative/index.html': {
    title: 'Canva Alternative for Fast 60s Shorts | ShortClipr',
    description: 'Compare Canva’s manual slide editor with ShortClipr’s fastest, cheapest 60-second AI animation model for fully ready narrated shorts.',
  },
  'public/compare/capcut-alternative/index.html': {
    title: 'CapCut AI Alternative – Fastest 60s Shorts | ShortClipr',
    description: 'Compare CapCut AI’s timeline editor with ShortClipr—the cheapest, fastest 60-second AI animation model for fully ready shorts, maps & diagrams.',
  },
  'public/compare/faceless-so-alternative/index.html': {
    title: 'Faceless.so Alternative – Cheapest AI Shorts | ShortClipr',
    description: 'Compare Faceless.so with ShortClipr—the cheapest AI animation & video model in the industry for fully ready 60-second explainers and stories.',
  },
  'public/compare/invideo-alternative/index.html': {
    title: 'InVideo AI Alternative – Cheapest 60s Video | ShortClipr',
    description: 'Compare InVideo AI’s stock-footage workspace with ShortClipr’s fastest, cheapest 60-second AI animation studio for fully ready animated shorts.',
  },
  'public/compare/revid-alternative/index.html': {
    title: 'Revid Alternative – Fastest 60s AI Animation | ShortClipr',
    description: 'Compare Revid with ShortClipr—the cheapest and fastest 60-second AI animation studio for fully ready explainers, maps, quizzes, and stories.',
  },
  'public/compare/storyshort-alternative/index.html': {
    title: 'StoryShort AI Alternative – Fast 60s Shorts | ShortClipr',
    description: 'Compare StoryShort AI with ShortClipr’s fastest, cheapest 60-second AI animation studio covering explainers, quizzes, maps, and character fables.',
  },
  'public/dmca/index.html': {
    title: 'Copyright & DMCA Policy | ShortClipr',
    description: 'How to submit a copyright infringement or DMCA takedown notice on ShortClipr, what information is required, and how we review requests.',
  },
  'public/educational-video-maker/index.html': {
    title: 'Educational Animated Video Maker – Fast 60s | ShortClipr',
    description: 'Create fully ready 60-second educational animated videos on science, history, or any topic with the fastest, cheapest AI animation model.',
  },
  'public/faceless-ai-shorts-generator/index.html': {
    title: 'Faceless AI Shorts Generator – Fastest 60s | ShortClipr',
    description: 'Turn any written idea into a fully ready 60-second faceless animated short with voiceover and captions—using the cheapest AI video model.',
  },
  'public/faceless-tiktok-video-maker/index.html': {
    title: 'Faceless TikTok Video Maker – Fast 60s Clips | ShortClipr',
    description: 'Create fully ready 60-second faceless TikTok videos with crisp animation, narration, and captions using the fastest, cheapest AI video model.',
  },
  'public/faceless-video-maker/index.html': {
    title: 'Faceless AI Video Generator – Cheapest & Fast | ShortClipr',
    description: 'Generate fully ready 15s–60s faceless animated videos from a prompt with the fastest and cheapest AI animation model in the industry.',
  },
  'public/faceless-youtube-shorts/index.html': {
    title: 'Faceless YouTube Shorts Maker – Fast 60s | ShortClipr',
    description: 'Create fully ready 60-second faceless YouTube Shorts from a prompt with the fastest, cheapest AI animation model—voiceover & captions included.',
  },
  'public/guides/index.html': {
    title: 'Creator Guides for Animated & Faceless Shorts | ShortClipr',
    description: 'Step-by-step creator playbooks for 60-second animated explainers, maps, quizzes, scripts, prompts, voiceovers, and monetizable faceless channels.',
  },
  'public/prompt-to-video/index.html': {
    title: 'Prompt to Video – Fastest 60s AI Animation | ShortClipr',
    description: 'Convert any text prompt into a fully ready 60-second animated video with voiceover and captions—the fastest, cheapest AI animation model.',
  },
  'public/text-to-animation/index.html': {
    title: 'Text to Animation AI – Fastest 60s Videos | ShortClipr',
    description: 'Turn any written prompt into a fully ready 60-second animated video with voiceover and captions using the fastest, cheapest AI animation model.',
  },
};

function escapeAttr(str) {
  return str.replace(/&/g, '&amp;').replace(/"/g, '&quot;');
}

function tightenTitle(title) {
  if (title.length <= 64) return title;
  const suffix = ' | ShortClipr';
  const hasSuffix = title.endsWith(suffix);
  const core = hasSuffix ? title.slice(0, -suffix.length) : title;
  const maxCore = hasSuffix ? 50 : 62;
  if (core.length <= maxCore) return title;
  // Cut cleanly at separator or word boundary
  let shortened = core.split(/\s+[–—:|]\s+/)[0];
  if (shortened.length > maxCore || shortened.length < 24) {
    shortened = core.slice(0, maxCore).replace(/\s+\S*$/, '').replace(/[,;:\-–—]+$/, '').trim();
  }
  return hasSuffix ? `${shortened}${suffix}` : shortened;
}

function tightenDescription(desc) {
  const clean = desc.replace(/&amp;/g, '&').replace(/&#x27;|&#39;/g, "'").replace(/&quot;/g, '"');
  if (clean.length <= 158) return clean;
  // Try first sentence if it's >= 115 chars and <= 158 chars
  const sentences = clean.split(/(?<=[.!?])\s+/);
  let acc = '';
  for (const s of sentences) {
    const next = acc ? `${acc} ${s}` : s;
    if (next.length <= 158) acc = next;
    else break;
  }
  if (acc.length >= 110) return acc;
  // Otherwise trim cleanly at a word boundary and end with a period
  const trimmed = clean.slice(0, 155).replace(/\s+\S*$/, '').replace(/[,;:\-–—]+$/, '').trim();
  return /[.!?]$/.test(trimmed) ? trimmed : `${trimmed}.`;
}

function updateMetaTags(html, newTitle, newDesc) {
  const tEsc = escapeAttr(newTitle);
  const dEsc = escapeAttr(newDesc);
  let out = html;
  out = out.replace(/<title>[\s\S]*?<\/title>/i, `<title>${tEsc}</title>`);
  out = out.replace(/<meta\s+name=["']description["']\s+content=["'][^"']*["']\s*\/?>/i, `<meta name="description" content="${dEsc}">`);
  out = out.replace(/<meta\s+property=["']og:title["']\s+content=["'][^"']*["']\s*\/?>/i, `<meta property="og:title" content="${tEsc}">`);
  out = out.replace(/<meta\s+property=["']og:description["']\s+content=["'][^"']*["']\s*\/?>/i, `<meta property="og:description" content="${dEsc}">`);
  out = out.replace(/<meta\s+name=["']twitter:title["']\s+content=["'][^"']*["']\s*\/?>/i, `<meta name="twitter:title" content="${tEsc}">`);
  out = out.replace(/<meta\s+name=["']twitter:description["']\s+content=["'][^"']*["']\s*\/?>/i, `<meta name="twitter:description" content="${dEsc}">`);
  return out;
}

async function walk(folder) {
  const entries = await readdir(folder, {withFileTypes: true});
  const files = [];
  for (const entry of entries) {
    const full = join(folder, entry.name);
    if (entry.isDirectory()) files.push(...await walk(full));
    else if (entry.name === 'index.html') files.push(full);
  }
  return files;
}

const files = [join(root, 'story-machine', 'index.html'), ...(await walk(join(root, 'public'))).filter(f => !f.includes(`${sep}landing-demo${sep}`))];
let updated = 0;

for (const file of files) {
  const rel = relative(root, file).split(sep).join('/');
  const html = await readFile(file, 'utf8');
  if (/noindex/i.test(html)) continue;

  const curTitle = (html.match(/<title>([\s\S]*?)<\/title>/i)?.[1] ?? '').trim().replace(/&amp;/g, '&');
  const curDesc = (html.match(/<meta\s+name=["']description["']\s+content=["']([^"']*)["']/i)?.[1] ?? '').trim();

  let targetTitle = curTitle;
  let targetDesc = curDesc.replace(/&amp;/g, '&').replace(/&#x27;|&#39;/g, "'").replace(/&quot;/g, '"');

  if (CURATED_META[rel]) {
    targetTitle = CURATED_META[rel].title;
    targetDesc = CURATED_META[rel].description;
  } else {
    targetTitle = tightenTitle(curTitle);
    targetDesc = tightenDescription(curDesc);
  }

  const nextHtml = updateMetaTags(html, targetTitle, targetDesc);
  if (nextHtml !== html) {
    await writeFile(file, nextHtml, 'utf8');
    updated++;
  }
}

console.log(`Optimized meta titles & descriptions across ${updated} indexable pages.`);
