import {readFile, readdir, writeFile} from 'node:fs/promises';
import {join, relative, sep} from 'node:path';
import {fileURLToPath} from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));
const TODAY = '2026-12-23';

// 1. Add a rich "Popular Shorts Domains & Generators" hub section on /video-ideas/
//    and on /guides/index.html so all commercial & niche pages get high-authority hub links.
const SHORTS_DOMAIN_CARDS = [
  {href: '/ai-stick-figure-animation-generator/', title: 'AI Stick Figure Animation Generator', desc: 'Faceless stickman shorts for psychology, finance & comedy.'},
  {href: '/ai-history-shorts-generator/', title: 'AI History Shorts Generator', desc: 'Narrated historical documentaries, timelines & empire recaps.'},
  {href: '/ai-horror-story-video-generator/', title: 'AI Horror Story Video Generator', desc: 'Atmospheric scary stories & suspense shorts with narration.'},
  {href: '/ai-kids-story-video-generator/', title: 'AI Kids Story Video Generator', desc: 'Warm watercolor fables, bedtime stories & learning shorts.'},
  {href: '/ai-bible-story-video-generator/', title: 'AI Bible Story Video Generator', desc: 'Illustrated parables, scripture reflections & devotionals.'},
  {href: '/ai-football-tactics-animation-maker/', title: 'AI Football Tactics Animation Maker', desc: 'Narrated pitch breakdowns, formations & pressing traps.'},
  {href: '/prompt-to-video/', title: 'Prompt to Video Generator', desc: 'Go straight from structured text prompt to finished 60s MP4.'},
  {href: '/animated-youtube-shorts-maker/', title: 'Animated YouTube Shorts Maker', desc: '9:16 vertical animated Shorts built for retention.'},
  {href: '/animated-tiktok-video-maker/', title: 'Animated TikTok Video Maker', desc: 'Scroll-stopping 15s–60s animated TikTok clips.'},
  {href: '/animated-reels-maker/', title: 'Animated Instagram Reels Maker', desc: 'Crisp 9:16 animated Reels with voiceover & captions.'},
  {href: '/faceless-tiktok-video-maker/', title: 'Faceless TikTok Video Maker', desc: 'Daily faceless TikTok videos without filming yourself.'},
  {href: '/guides/cheapest-ai-video-generators-for-shorts/', title: 'Cheapest AI Video Generators (Cost Math)', desc: 'Real cost-per-30s and cost-per-60s video comparison.'},
];

const domainHubHtml = `<!-- sc-domain-hub:start --><section style="max-width:1080px;margin:48px auto;padding:0 7%;"><h2>Shorts Generators by Niche &amp; Platform</h2><p style="opacity:.85;max-width:720px;">Jump straight into a dedicated 15s–60s AI animation workflow tailored to your channel niche or social platform:</p><div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px;margin-top:18px;">${SHORTS_DOMAIN_CARDS.map(c => `<a href="${c.href}" style="padding:16px;border:1px solid rgba(148,163,184,0.3);border-radius:12px;text-decoration:none;color:inherit;display:block;"><strong>${c.title} →</strong><p style="margin:6px 0 0;font-size:14px;opacity:.82;line-height:1.5;">${c.desc}</p></a>`).join('')}</div></section><!-- sc-domain-hub:end -->`;

for (const hubRel of ['public/video-ideas/index.html', 'public/examples/index.html']) {
  const fp = join(root, hubRel);
  let html = await readFile(fp, 'utf8');
  if (html.includes('<!-- sc-domain-hub:start -->')) {
    html = html.replace(/<!-- sc-domain-hub:start -->[\s\S]*?<!-- sc-domain-hub:end -->/, domainHubHtml);
  } else {
    html = html.replace('</footer>', `${domainHubHtml}</footer>`);
  }
  await writeFile(fp, html, 'utf8');
}

// 2. Add a clean circular sibling-guide cross-link strip to every guide in public/guides/*
//    so ZERO guides sit at 1 inbound link — each guide links to its next 3 sibling guides + 2 relevant money pages!
const guideEntries = (await readdir(join(root, 'public', 'guides'), {withFileTypes: true}))
  .filter(d => d.isDirectory())
  .map(d => d.name)
  .sort();

const guideMeta = [];
for (const slug of guideEntries) {
  const fp = join(root, 'public', 'guides', slug, 'index.html');
  const html = await readFile(fp, 'utf8');
  const h1 = (html.match(/<h1[^>]*>([\s\S]*?)<\/h1>/i)?.[1] || slug)
    .replace(/<[^>]+>/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
  guideMeta.push({slug, fp, h1});
}

const MONEY_ROTATION = [
  {href: '/prompt-to-video/', label: 'Prompt to Video'},
  {href: '/animated-youtube-shorts-maker/', label: 'Animated YouTube Shorts Maker'},
  {href: '/animated-tiktok-video-maker/', label: 'Animated TikTok Video Maker'},
  {href: '/animated-reels-maker/', label: 'Animated Reels Maker'},
  {href: '/faceless-tiktok-video-maker/', label: 'Faceless TikTok Maker'},
  {href: '/ai-stick-figure-animation-generator/', label: 'AI Stick Figure Generator'},
  {href: '/ai-history-shorts-generator/', label: 'AI History Shorts Generator'},
  {href: '/ai-horror-story-video-generator/', label: 'AI Horror Story Generator'},
  {href: '/ai-kids-story-video-generator/', label: 'AI Kids Story Generator'},
  {href: '/ai-bible-story-video-generator/', label: 'AI Bible Story Generator'},
  {href: '/ai-football-tactics-animation-maker/', label: 'AI Football Tactics Maker'},
];

for (let i = 0; i < guideMeta.length; i++) {
  const g = guideMeta[i];
  const next1 = guideMeta[(i + 1) % guideMeta.length];
  const next2 = guideMeta[(i + 2) % guideMeta.length];
  const next3 = guideMeta[(i + 3) % guideMeta.length];
  const m1 = MONEY_ROTATION[i % MONEY_ROTATION.length];
  const m2 = MONEY_ROTATION[(i + 5) % MONEY_ROTATION.length];

  const meshBlock = `<!-- sc-cluster-mesh:start --><section style="max-width:1000px;margin:32px auto 44px;padding:22px 24px;border:1px solid rgba(148,163,184,0.28);border-radius:14px;background:rgba(15,23,42,0.35);"><p style="font-size:12px;letter-spacing:.08em;text-transform:uppercase;opacity:.7;margin:0 0 10px;">Continue Reading &amp; Try Related Generators</p><div style="display:flex;flex-wrap:wrap;gap:10px;"><a href="/guides/${next1.slug}/" style="padding:8px 13px;border:1px solid rgba(148,163,184,0.3);border-radius:8px;text-decoration:none;font-size:14px;font-weight:600;">${next1.h1} →</a><a href="/guides/${next2.slug}/" style="padding:8px 13px;border:1px solid rgba(148,163,184,0.3);border-radius:8px;text-decoration:none;font-size:14px;font-weight:600;">${next2.h1} →</a><a href="/guides/${next3.slug}/" style="padding:8px 13px;border:1px solid rgba(148,163,184,0.3);border-radius:8px;text-decoration:none;font-size:14px;font-weight:600;">${next3.h1} →</a><a href="${m1.href}" style="padding:8px 13px;border:1px solid rgba(59,130,246,0.45);border-radius:8px;text-decoration:none;font-size:14px;font-weight:600;">Try ${m1.label} ↗</a><a href="${m2.href}" style="padding:8px 13px;border:1px solid rgba(59,130,246,0.45);border-radius:8px;text-decoration:none;font-size:14px;font-weight:600;">Try ${m2.label} ↗</a></div></section><!-- sc-cluster-mesh:end -->`;

  let html = await readFile(g.fp, 'utf8');
  if (html.includes('<!-- sc-cluster-mesh:start -->')) {
    html = html.replace(/<!-- sc-cluster-mesh:start -->[\s\S]*?<!-- sc-cluster-mesh:end -->/, meshBlock);
  } else {
    html = html.replace('</footer>', `${meshBlock}</footer>`);
  }
  await writeFile(g.fp, html, 'utf8');
}

// 3. Add link to /dmca/ and /guides/cheapest-ai-video-generators-for-shorts/ on /guides/index.html & /about/
{
  const gHub = join(root, 'public', 'guides', 'index.html');
  let html = await readFile(gHub, 'utf8');
  if (!html.includes('/guides/cheapest-ai-video-generators-for-shorts/')) {
    html = html.replace(
      '<a href="/examples/" style="padding:18px;border:1px solid rgba(148,163,184,0.3);border-radius:12px;text-decoration:none;color:inherit;">',
      '<a href="/guides/cheapest-ai-video-generators-for-shorts/" style="padding:18px;border:1px solid rgba(148,163,184,0.3);border-radius:12px;text-decoration:none;color:inherit;"><strong>Cheapest AI Video Generators for Shorts (Cost Math) →</strong><p style="margin:8px 0 0;font-size:14px;opacity:.85;">Real cost per 30s and 60s finished animated short—starting at $0.64.</p></a><a href="/examples/" style="padding:18px;border:1px solid rgba(148,163,184,0.3);border-radius:12px;text-decoration:none;color:inherit;">'
    );
    await writeFile(gHub, html, 'utf8');
  }
}

// 4. Add links to the 6 new Shorts domain pages + /dmca/ in story-machine/index.html footer
{
  const hp = join(root, 'story-machine', 'index.html');
  let html = await readFile(hp, 'utf8');
  if (!html.includes('/ai-stick-figure-animation-generator/')) {
    html = html.replace(
      '<a href="/text-to-animation/">Text to animation</a>',
      '<a href="/text-to-animation/">Text to animation</a>\n        <a href="/prompt-to-video/">Prompt to video</a>\n        <a href="/ai-stick-figure-animation-generator/">Stick figure shorts</a>\n        <a href="/ai-history-shorts-generator/">History shorts</a>\n        <a href="/ai-horror-story-video-generator/">Horror story shorts</a>\n        <a href="/ai-kids-story-video-generator/">Kids story shorts</a>\n        <a href="/ai-bible-story-video-generator/">Bible story shorts</a>\n        <a href="/ai-football-tactics-animation-maker/">Football tactics</a>'
    );
  }
  if (!html.includes('/dmca/')) {
    html = html.replace(
      '<a href="/terms/">Terms</a>',
      '<a href="/terms/">Terms</a>\n        <a href="/dmca/">DMCA</a>'
    );
  }
  html = html.replace(/"dateModified":"2026-12-22"/g, `"dateModified":"${TODAY}"`);
  await writeFile(hp, html, 'utf8');
}

// 5. Sync public/sitemap.xml with all 7 new URLs
{
  const smPath = join(root, 'public', 'sitemap.xml');
  let sm = await readFile(smPath, 'utf8');
  const NEW_URLS = [
    '/ai-stick-figure-animation-generator/',
    '/ai-history-shorts-generator/',
    '/ai-horror-story-video-generator/',
    '/ai-kids-story-video-generator/',
    '/ai-bible-story-video-generator/',
    '/ai-football-tactics-animation-maker/',
    '/guides/cheapest-ai-video-generators-for-shorts/',
  ];
  for (const u of NEW_URLS) {
    const full = `https://shortclipr.com${u}`;
    if (!sm.includes(`<loc>${full}</loc>`)) {
      sm = sm.replace('</urlset>', `  <url>\n    <loc>${full}</loc>\n    <lastmod>${TODAY}</lastmod>\n  </url>\n</urlset>`);
    }
  }
  await writeFile(smPath, sm, 'utf8');
}

console.log(`Updated hub-and-spoke link mesh across ${guideMeta.length} guides, /video-ideas/, /examples/, /guides/, homepage footer, and sitemap.xml.`);
