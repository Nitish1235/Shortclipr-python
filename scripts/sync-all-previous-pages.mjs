import {readFile, readdir, writeFile} from 'node:fs/promises';
import {join, sep} from 'node:path';
import {fileURLToPath} from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));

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

const UNIFIED_NAV = `<nav aria-label="Main navigation"><a href="/ai-2d-animation-generator/">2D Animation</a><a href="/examples/">Examples</a><a href="/video-ideas/">Formats</a><a href="/guides/">Guides</a><a href="/compare/">Compare</a><a href="/animation-maker/#pricing">Pricing</a></nav>`;

const UNIFIED_FOOTER = `<footer><div><a class="brand" href="/animation-maker/"><img src="/logo.svg?v=20261201" alt="">ShortClipr<span>.</span></a><p>Cheapest &amp; fastest 60-second AI 2D animation studio.</p></div><div><a href="/ai-2d-animation-generator/">AI 2D Animation</a><a href="/examples/">Animation Examples</a><a href="/video-ideas/">Formats</a><a href="/guides/">Creator Guides</a><a href="/compare/">Compare Tools</a><a href="/animation-maker/#pricing">Pricing</a><a href="/about/">About</a><a href="/editorial-policy/">Editorial Policy</a><a href="/privacy/">Privacy</a><a href="/terms/">Terms</a></div><small>ShortClipr is an AI 2D animation and animated video generator turning ideas and prompts into fully ready 15s–60s animated shorts with voiceover and synced captions—at the lowest cost in the industry.</small></footer>`;

const TEXT_CLEANUPS = [
  // DMCA / legal jargon
  [
    'The platform generates declarative animations from user-supplied briefs using AI planning, text-to-speech narration, and a programmatic renderer.',
    'The platform generates original 15s–60s 2D animated videos from user-supplied briefs using AI planning, studio voiceover narration, and our fast animation models.',
  ],
  [
    'high-clarity AI animation vector animation',
    'high-clarity 2D AI animation',
  ],
  [
    'programmatic renderer',
    'fast 60-second animation engine',
  ],
  [
    'programmatic',
    'automated',
  ],
  [
    'declarative animations',
    '2D animated videos',
  ],
  [
    'declarative animation',
    '2D AI animation',
  ],
  [/vector\s+graphics/gi, '2D animated visuals'],
  [/vector\s+motion/gi, '2D animation'],
  [/vector\s+shorts/gi, '2D animated shorts'],
  [/vector\s+diagrams/gi, '2D animated diagrams'],
  [/vector\s+animation/gi, '2D animation'],
  [/rendering\s+engine\s+compiles/gi, 'fast 60-second animation model turns'],
  [/\bcompiles\b/gi, 'generates'],
  [/Story Machine/g, 'ShortClipr'],
];

const publicFiles = (await walk(join(root, 'public'))).filter(f => !f.includes(`${sep}landing-demo${sep}`));
let updatedCount = 0;

for (const file of publicFiles) {
  let html = await readFile(file, 'utf8');
  const orig = html;

  // 1. Unify header nav and footer across all previous public pages
  html = html.replace(/<nav aria-label="Main navigation">[\s\S]*?<\/nav>/i, UNIFIED_NAV);
  html = html.replace(/<footer>[\s\S]*?<\/footer>/i, UNIFIED_FOOTER);

  // 2. Clean up leftover technical jargon / doubled phrasing
  for (const [pattern, replacement] of TEXT_CLEANUPS) {
    if (typeof pattern === 'string') {
      html = html.split(pattern).join(replacement);
    } else {
      html = html.replace(pattern, replacement);
    }
  }

  // 3. Clean up any accidental double spaces around replaced terms
  html = html.replace(/2D 2D animation/gi, '2D animation');

  if (html !== orig) {
    await writeFile(file, html, 'utf8');
    updatedCount++;
  }
}

// Also clean public/404.html and public/seo-studio-preview.js
for (const extraRel of ['public/404.html', 'public/seo-studio-preview.js']) {
  const full = join(root, extraRel);
  let text = await readFile(full, 'utf8');
  const orig = text;
  for (const [pattern, replacement] of TEXT_CLEANUPS) {
    if (typeof pattern === 'string') text = text.split(pattern).join(replacement);
    else text = text.replace(pattern, replacement);
  }
  if (text !== orig) {
    await writeFile(full, text, 'utf8');
    updatedCount++;
  }
}

// Update story-machine/index.html mobile nav + footer links + dateModified
{
  const hp = join(root, 'story-machine', 'index.html');
  let html = await readFile(hp, 'utf8');
  const orig = html;

  if (!html.includes('<a href="/ai-2d-animation-generator/">AI 2D Animation</a>')) {
    html = html.replace(
      '<a href="/text-to-animation/">Text to animation</a>',
      '<a href="/ai-2d-animation-generator/">AI 2D Animation</a>\n    <a href="/examples/">Animation examples</a>\n    <a href="/text-to-animation/">Text to animation</a>'
    );
  }
  if (!html.includes('<a href="/ai-2d-animation-generator/">AI 2D animation</a>')) {
    html = html.replace(
      '<a href="/animated-explainer-video-maker/">Animated explainers</a>',
      '<a href="/ai-2d-animation-generator/">AI 2D animation</a>\n        <a href="/examples/">Animation examples</a>\n        <a href="/animated-explainer-video-maker/">Animated explainers</a>'
    );
  }
  html = html.replace(/"dateModified":"2026-12-21"/g, '"dateModified":"2026-12-22"');
  for (const [pattern, replacement] of TEXT_CLEANUPS) {
    if (typeof pattern === 'string') html = html.split(pattern).join(replacement);
    else html = html.replace(pattern, replacement);
  }

  if (html !== orig) {
    await writeFile(hp, html, 'utf8');
    updatedCount++;
  }
}

console.log(`Unified navigation, footer, and clean positioning across ${updatedCount} files.`);
