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

// Ordered from most-specific phrases to general fallbacks so every sentence reads naturally.
const REPLACEMENTS = [
  // Homepage specific blocks
  [
    '<!-- Volumetric Light Beams (#4) & Code-Animation Motion Paths / Orbits (#5) -->',
    '<!-- Volumetric Light Beams (#4) & Motion Paths / Orbits (#5) -->',
  ],
  [
    'Type a topic, story, map, or visual quiz. ShortClipr is a code-driven AI motion &amp; explainer studio that renders crisp vector animation with readable text, diagrams, studio voiceover, and synced captions.',
    'Type a topic, story, map, or visual quiz. ShortClipr runs the cheapest AI animation &amp; video models in the industry—generating fully ready 60-second animated clips faster than anyone, complete with studio voiceover, crisp visuals, and synced captions.',
  ],
  [
    '<p class="sr-gallery-note" id="reel-caption">Code-driven 9:16 studio formats</p>',
    '<p class="sr-gallery-note" id="reel-caption">Fastest 60s 9:16 animated studio formats</p>',
  ],
  [
    '<p>Code-driven animation, natural voiceovers, synced captions, and 16+ formats in one zero-timeline studio.</p>',
    '<p>The industry’s cheapest AI animation models, fastest 60-second video generation, natural voiceovers, and synced captions—fully ready to post.</p>',
  ],
  [
    '<h3>Code-Generated Motion</h3>',
    '<h3>Fastest 60s Animation Model</h3>',
  ],
  [
    '<p>ShortClipr generates the script, records natural narration, routes the visual style, and renders crisp code-driven motion.</p>',
    '<p>ShortClipr generates the script, records natural narration, routes the visual style, and renders a fully ready 60-second animated clip at industry-leading speed.</p>',
  ],
  [
    '<td class="is-highlight"><span class="sr-yes">✓ Code-driven</span></td>',
    '<td class="is-highlight"><span class="sr-yes">✓ Fastest 60s model</span></td>',
  ],
  [
    'ShortClipr uses code-generated animation so maps, labels, diagrams, and scenes stay sharp and consistent—without flickering frames or unreadable text.',
    'ShortClipr combines the cheapest AI animation & video models in the industry with our fastest 60-second video generation engine—delivering fully ready animated clips with sharp maps, readable labels, voiceover, and synced captions.',
  ],
  [
    '<p>Turn one idea into finished, code-generated animated shorts for YouTube, TikTok &amp; Reels.</p>',
    '<p>The cheapest, fastest 60-second AI animation studio—turning one idea into fully ready shorts for YouTube, TikTok &amp; Reels.</p>',
  ],
  [
    'A preview of ShortClipr code-driven animated short videos.',
    'A preview of ShortClipr’s fastest, most affordable 60-second AI animated videos.',
  ],

  // Common repeated blocks across product, guide, compare, and trust pages
  [
    '<h2>Code-Driven Vector Motion vs. Generic AI Video</h2>',
    '<h2>Fastest, Cheapest 60-Second AI Animation vs. Generic Video Tools</h2>',
  ],
  [
    'Code-Driven Vector Motion vs. Generic AI Video',
    'Fastest, Cheapest 60-Second AI Animation vs. Generic Video Tools',
  ],
  [
    '<span>01 / CODE-DRIVEN ENGINE</span>',
    '<span>01 / FASTEST 60s ANIMATION MODEL</span>',
  ],
  [
    'Why code-driven animation wins for explainers',
    'Why ShortClipr’s fastest 60-second animation model wins for explainers',
  ],
  [
    'architect of its code-driven Canvas 2D animation, multi-character',
    'architect of its ultra-fast, industry-lowest-cost 60-second AI animation, multi-character',
  ],
  [
    'ShortClipr takes a code-driven approach: our rendering engine compiles',
    'ShortClipr is built for speed and affordability: our fastest 60-second animation model turns',
  ],
  [
    'into structured Canvas 2D scenes,',
    'into fully ready 60-second animated scenes,',
  ],
  [
    'programmatically in Canvas 2D so',
    'with our ultra-fast 60-second animation model so',
  ],
  [
    'as crisp Canvas 2D vectors so',
    'with our fast 60-second animation model so',
  ],
  [
    'Canvas 2D vectors',
    'crisp animated visuals',
  ],
  [
    'Canvas 2D &amp; vector motion graphics',
    'ultra-fast, ultra-affordable 60-second AI animation models',
  ],
  [
    'Canvas 2D & vector motion graphics',
    'ultra-fast, ultra-affordable 60-second AI animation models',
  ],
  [
    'Canvas 2D',
    'high-clarity AI animation',
  ],
  [
    'Code-driven AI motion &amp; explainer studio.',
    'Cheapest &amp; fastest 60-second AI animation studio.',
  ],
  [
    'Code-driven AI motion & explainer studio.',
    'Cheapest & fastest 60-second AI animation studio.',
  ],
  [
    'Code-driven vector motion, voiceover &amp; synced captions',
    'Fastest 60s AI animation, voiceover &amp; synced captions',
  ],
  [
    'ShortClipr turns written briefs into crisp code-driven animated shorts with readable text, maps, voiceover, and captions.',
    'ShortClipr runs the cheapest AI animation &amp; video models in the industry—generating fully ready 60-second animated shorts with voiceover and synced captions.',
  ],
  [
    'Code-driven vector diagrams keep every number,',
    'Our fastest 60-second animation model keeps every number,',
  ],
  [
    'Code-driven vector rendering keeps every letter sharp',
    'Our high-clarity AI animation model keeps every letter sharp',
  ],
  [
    'generates original code-driven vector motion, natural studio voiceover',
    'generates fully ready 15s–60s animated videos faster and cheaper than anyone—with natural studio voiceover',
  ],
  [
    'An AI animated video maker for text to animated video—turning any prompt into crisp code-driven vector shorts with readable text, maps, diagrams, voiceover, and synced captions.',
    'The cheapest and fastest 60-second AI animated video maker in the industry—turning any prompt into a fully ready animated short with voiceover, readable text, maps, diagrams, and synced captions.',
  ],
  [
    'ShortClipr is an AI animated video maker for text to animated video. Turn any written prompt into crisp code-driven vector shorts with readable text, maps, diagrams, voiceover, and captions.',
    'ShortClipr is the cheapest and fastest 60-second AI animated video maker in the industry. Turn any prompt into a fully ready animated clip with voiceover, maps, diagrams, and captions.',
  ],
  [
    'Turn a written prompt or topic into a finished code-driven animated short.',
    'Turn any written prompt or topic into a fully ready 60-second animated short fast.',
  ],
  [
    'Meet the founder and learn how ShortClipr turns prompts into code-driven animated shorts.',
    'Meet the founder and learn how ShortClipr delivers the fastest, cheapest 60-second AI animated videos.',
  ],
  [
    'ShortClipr is a code-driven AI animated video studio built for',
    'ShortClipr is the cheapest, fastest 60-second AI animated video studio built for',
  ],

  // General case-insensitive catch-alls for any remaining variants
  [/code-driven\s+vector\s+animation/gi, 'ultra-fast 60-second AI animation'],
  [/code-driven\s+vector\s+motion/gi, 'ultra-fast 60-second AI animation'],
  [/code-driven\s+vector\s+shorts/gi, 'fully ready 60-second animated shorts'],
  [/code-driven\s+animated\s+shorts/gi, 'fully ready 60-second animated shorts'],
  [/code-driven\s+animated\s+videos/gi, 'fully ready 60-second animated videos'],
  [/code-driven\s+animated\s+explainers/gi, 'fast 60-second animated explainers'],
  [/code-driven\s+animation/gi, 'fast, affordable 60-second AI animation'],
  [/code-driven\s+motion/gi, 'fast 60-second AI animation'],
  [/code-driven\s+AI\s+motion/gi, 'fast, affordable AI animation'],
  [/code-driven\s+studio/gi, 'fastest, cheapest 60-second AI animation studio'],
  [/code-driven/gi, 'ultra-fast AI'],
  [/code-generated/gi, 'AI-generated'],
  [/code-rendered/gi, 'AI-rendered'],
  [/code to animation/gi, 'prompt-to-animation'],
  [/drawn by code/gi, 'generated by our fastest 60s animation model'],
  [/programmatically/gi, 'automatically'],
];

const files = [
  join(root, 'story-machine', 'index.html'),
  ...(await walk(join(root, 'public'))).filter(f => !f.includes(`${sep}landing-demo${sep}`)),
];

let changed = 0;
for (const file of files) {
  let html = await readFile(file, 'utf8');
  const orig = html;
  for (const [pattern, replacement] of REPLACEMENTS) {
    if (typeof pattern === 'string') {
      html = html.split(pattern).join(replacement);
    } else {
      html = html.replace(pattern, replacement);
    }
  }
  if (html !== orig) {
    await writeFile(file, html, 'utf8');
    changed++;
  }
}

console.log(`Repositioned ${changed} HTML files to fastest 60s + cheapest in industry messaging.`);
