import {readFile, writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));
const DOMAIN = 'https://shortclipr.com';
const TODAY = '2026-12-21';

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

function stripTags(html) {
  return html
    .replace(/<[^>]+>/g, ' ')
    .replace(/&amp;/g, '&')
    .replace(/&quot;/g, '"')
    .replace(/&#39;|&#x27;/g, "'")
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&mdash;/g, '—')
    .replace(/&ndash;/g, '–')
    .replace(/&rarr;/g, '→')
    .replace(/\s+/g, ' ')
    .trim();
}

function extractFaqs(html) {
  const faqs = [];
  const regex = /<details\b[^>]*>\s*<summary\b[^>]*>([\s\S]*?)<\/summary>\s*<p\b[^>]*>([\s\S]*?)<\/p>\s*<\/details>/gi;
  for (const m of html.matchAll(regex)) {
    const q = stripTags(m[1]).replace(/\s*\+\s*$/, '').trim();
    const a = stripTags(m[2]).trim();
    if (q && a) {
      faqs.push({
        '@type': 'Question',
        name: q,
        acceptedAnswer: {'@type': 'Answer', text: a},
      });
    }
  }
  return faqs;
}

function getTitle(html) {
  return stripTags(html.match(/<title>([\s\S]*?)<\/title>/i)?.[1] ?? '');
}

function getDescription(html) {
  return (html.match(/<meta\s+name=["']description["']\s+content=["']([^"']*)["']/i)?.[1] ?? '').trim();
}

function getH1(html) {
  return stripTags(html.match(/<h1\b[^>]*>([\s\S]*?)<\/h1>/i)?.[1] ?? '');
}

function replaceJsonLd(html, graphObject) {
  const script = `<script type="application/ld+json">${JSON.stringify(graphObject)}</script>`;
  // Replace all existing application/ld+json scripts with the unified graph script
  let replaced = false;
  const out = html.replace(/<script\b[^>]*type=["']application\/ld\+json["'][^>]*>[\s\S]*?<\/script>/gi, () => {
    if (!replaced) {
      replaced = true;
      return script;
    }
    return '';
  });
  return replaced ? out : out.replace('</head>', `${script}</head>`);
}

// ---------------------------------------------------------------------------
// 1. Upgrade all 7 /compare/* BOFU pages with deeper evaluation utility,
//    cross-links to sibling comparisons & formats, and full JSON-LD @graph
// ---------------------------------------------------------------------------
const COMPARE_PAGES = [
  {slug: 'autoshorts-alternative', name: 'AutoShorts.ai', angle: 'automated posting queues vs. the fastest & cheapest 60-second AI animation studio'},
  {slug: 'canva-alternative', name: 'Canva', angle: 'manual drag-and-drop design decks vs. the fastest 60-second prompt-to-animation video model'},
  {slug: 'capcut-alternative', name: 'CapCut AI', angle: 'timeline & template editing vs. fully ready 60-second animated clips generated automatically'},
  {slug: 'faceless-so-alternative', name: 'Faceless.so', angle: 'higher-cost faceless pipelines vs. the cheapest AI animation & video models in the industry'},
  {slug: 'invideo-alternative', name: 'InVideo AI', angle: 'stock-footage & multi-track editing vs. the fastest 60-second AI animation model at the lowest cost'},
  {slug: 'revid-alternative', name: 'Revid', angle: 'general short-form AI editing vs. the cheapest, fastest 60-second animated explainer & story studio'},
  {slug: 'storyshort-alternative', name: 'StoryShort AI', angle: 'single-lane AI story reels vs. multi-format 60-second explainers, maps, quizzes & fables'},
];

for (const page of COMPARE_PAGES) {
  const filePath = join(root, 'public', 'compare', page.slug, 'index.html');
  let html = await readFile(filePath, 'utf8');
  const url = `${DOMAIN}/compare/${page.slug}/`;
  const title = getTitle(html);
  const desc = getDescription(html);
  const h1 = getH1(html);

  // Add practical same-brief evaluation checklist + cross-links (idempotent via marker comments)
  const siblingLinks = COMPARE_PAGES.filter(p => p.slug !== page.slug)
    .map(p => `<a href="/compare/${p.slug}/" style="display:inline-block;margin:0 10px 10px 0;padding:8px 14px;border:1px solid rgba(148,163,184,0.35);border-radius:8px;text-decoration:none;font-weight:600;">ShortClipr vs ${p.name} →</a>`)
    .join('');

  const depthBlock = `<!-- sc-cmp-depth:start --><section><h2>How to run a fair 10-minute side-by-side test</h2><p>Marketing feature lists rarely show how an AI video tool behaves on a real 60-second script. Before choosing between ShortClipr and ${page.name} (${page.angle}), run the exact same 60-second brief through both tools and grade the exported MP4 on five verifiable criteria:</p><ul><li><strong>Speed to a fully ready 60-second clip:</strong> Measure total time from entering your prompt to downloading a complete 60-second MP4 with script, narration, animation, and captions—not just a 5-second silent clip.</li><li><strong>Cost per finished 60-second video:</strong> Compare real monthly cost per completed animated video. ShortClipr is built to offer the cheapest AI animation and video generation models in the industry for daily creators.</li><li><strong>On-screen text &amp; visual clarity:</strong> Pause at three frames with numbers, map names, or diagram callouts. Every label should stay razor-sharp and readable on mobile without flickering or gibberish text.</li><li><strong>Scene-to-scene visual continuity:</strong> Watch the transitions without sound. Consistent color palettes, framing, and character proportions keep retention high across full 30–60 second shorts.</li><li><strong>Zero-editing publish readiness:</strong> Confirm you get a fully ready HD MP4 in your target aspect ratio (9:16, 1:1, or 16:9) with synced captions and voiceover—ready to upload without timeline cleanup.</li></ul></section><section><h2>Explore related comparisons &amp; animated formats</h2><p>Compare ShortClipr across other popular creator workflows or jump straight into a format hub:</p><div style="margin-top:14px;">${siblingLinks}<a href="/animated-explainer-video-maker/" style="display:inline-block;margin:0 10px 10px 0;padding:8px 14px;border:1px solid rgba(148,163,184,0.35);border-radius:8px;text-decoration:none;font-weight:600;">Animated Explainer Maker →</a><a href="/animated-map-video-maker/" style="display:inline-block;margin:0 10px 10px 0;padding:8px 14px;border:1px solid rgba(148,163,184,0.35);border-radius:8px;text-decoration:none;font-weight:600;">Animated Map Video Maker →</a><a href="/faceless-video-maker/" style="display:inline-block;margin:0 10px 10px 0;padding:8px 14px;border:1px solid rgba(148,163,184,0.35);border-radius:8px;text-decoration:none;font-weight:600;">Faceless Video Maker →</a></div></section><!-- sc-cmp-depth:end -->`;

  if (html.includes('<!-- sc-cmp-depth:start -->')) {
    html = html.replace(/<!-- sc-cmp-depth:start -->[\s\S]*?<!-- sc-cmp-depth:end -->/, depthBlock);
  } else {
    html = html.replace('<section class="cmpCta">', `${depthBlock}<section class="cmpCta">`);
  }

  const faqs = extractFaqs(html);
  const graph = [
    ORG_NODE,
    WEBSITE_NODE,
    {
      '@type': 'BreadcrumbList',
      itemListElement: [
        {'@type': 'ListItem', position: 1, name: 'Home', item: `${DOMAIN}/animation-maker/`},
        {'@type': 'ListItem', position: 2, name: 'Compare Tools', item: `${DOMAIN}/compare/`},
        {'@type': 'ListItem', position: 3, name: `ShortClipr vs ${page.name}`, item: url},
      ],
    },
    {
      '@type': 'WebPage',
      '@id': `${url}#webpage`,
      url,
      name: title,
      description: desc,
      isPartOf: {'@id': `${DOMAIN}/#website`},
      dateModified: TODAY,
    },
    {
      '@type': 'Article',
      headline: h1 || title,
      description: desc,
      datePublished: '2026-11-21',
      dateModified: TODAY,
      mainEntityOfPage: {'@id': `${url}#webpage`},
      author: {'@type': 'Person', name: 'Nitish', jobTitle: 'Founder of ShortClipr', url: `${DOMAIN}/about/#founder`},
      publisher: {'@id': `${DOMAIN}/#organization`},
    },
  ];
  if (faqs.length > 0) {
    graph.push({'@type': 'FAQPage', mainEntity: faqs});
  }

  html = replaceJsonLd(html, {'@context': 'https://schema.org', '@graph': graph});
  await writeFile(filePath, html, 'utf8');
}

// ---------------------------------------------------------------------------
// 2. Upgrade /compare/index.html with CollectionPage + BreadcrumbList + ItemList
// ---------------------------------------------------------------------------
{
  const filePath = join(root, 'public', 'compare', 'index.html');
  let html = await readFile(filePath, 'utf8');
  const url = `${DOMAIN}/compare/`;
  const title = getTitle(html);
  const desc = getDescription(html);
  const graph = [
    ORG_NODE,
    WEBSITE_NODE,
    {
      '@type': 'BreadcrumbList',
      itemListElement: [
        {'@type': 'ListItem', position: 1, name: 'Home', item: `${DOMAIN}/animation-maker/`},
        {'@type': 'ListItem', position: 2, name: 'Compare Tools', item: url},
      ],
    },
    {
      '@type': 'CollectionPage',
      '@id': `${url}#webpage`,
      url,
      name: title,
      description: desc,
      isPartOf: {'@id': `${DOMAIN}/#website`},
      dateModified: TODAY,
    },
    {
      '@type': 'ItemList',
      name: 'ShortClipr Workflow Comparisons',
      itemListElement: COMPARE_PAGES.map((p, idx) => ({
        '@type': 'ListItem',
        position: idx + 1,
        name: `ShortClipr vs ${p.name}`,
        url: `${DOMAIN}/compare/${p.slug}/`,
      })),
    },
  ];
  html = replaceJsonLd(html, {'@context': 'https://schema.org', '@graph': graph});
  await writeFile(filePath, html, 'utf8');
}

// ---------------------------------------------------------------------------
// 3. Upgrade 6 /guides/* pages that lacked BreadcrumbList / Organization / WebPage
// ---------------------------------------------------------------------------
const GUIDES_NEEDING_GRAPH = [
  '30-animated-video-ideas',
  '50-faceless-youtube-channel-ideas',
  'how-to-make-a-60-second-animated-story',
  'how-to-make-animated-videos-without-animation-skills',
  'how-to-make-science-shorts-for-youtube',
  'how-to-turn-text-prompts-into-animated-videos',
];

for (const slug of GUIDES_NEEDING_GRAPH) {
  const filePath = join(root, 'public', 'guides', slug, 'index.html');
  let html = await readFile(filePath, 'utf8');
  const url = `${DOMAIN}/guides/${slug}/`;
  const title = getTitle(html);
  const desc = getDescription(html);
  const h1 = getH1(html);
  const faqs = extractFaqs(html);

  const graph = [
    ORG_NODE,
    WEBSITE_NODE,
    {
      '@type': 'BreadcrumbList',
      itemListElement: [
        {'@type': 'ListItem', position: 1, name: 'Home', item: `${DOMAIN}/animation-maker/`},
        {'@type': 'ListItem', position: 2, name: 'Creator Guides', item: `${DOMAIN}/guides/`},
        {'@type': 'ListItem', position: 3, name: h1 || title, item: url},
      ],
    },
    {
      '@type': 'WebPage',
      '@id': `${url}#webpage`,
      url,
      name: title,
      description: desc,
      isPartOf: {'@id': `${DOMAIN}/#website`},
      dateModified: TODAY,
    },
    {
      '@type': 'Article',
      headline: h1 || title,
      description: desc,
      datePublished: '2026-11-21',
      dateModified: TODAY,
      mainEntityOfPage: {'@id': `${url}#webpage`},
      author: {'@type': 'Person', name: 'Nitish', jobTitle: 'Founder of ShortClipr', url: `${DOMAIN}/about/#founder`},
      publisher: {'@id': `${DOMAIN}/#organization`},
    },
  ];
  if (faqs.length > 0) {
    graph.push({'@type': 'FAQPage', mainEntity: faqs});
  }

  html = replaceJsonLd(html, {'@context': 'https://schema.org', '@graph': graph});
  await writeFile(filePath, html, 'utf8');
}

// ---------------------------------------------------------------------------
// 4. Add BreadcrumbList to /contact/, /privacy/, /terms/, /dmca/
// ---------------------------------------------------------------------------
const STATIC_TRUST_PAGES = [
  {slug: 'contact', label: 'Contact', type: 'ContactPage'},
  {slug: 'privacy', label: 'Privacy Policy', type: 'WebPage'},
  {slug: 'terms', label: 'Terms of Service', type: 'WebPage'},
  {slug: 'dmca', label: 'DMCA Policy', type: 'WebPage'},
];

for (const page of STATIC_TRUST_PAGES) {
  const filePath = join(root, 'public', page.slug, 'index.html');
  let html = await readFile(filePath, 'utf8');
  const url = `${DOMAIN}/${page.slug}/`;
  const title = getTitle(html);
  const desc = getDescription(html);
  const graph = [
    ORG_NODE,
    WEBSITE_NODE,
    {
      '@type': 'BreadcrumbList',
      itemListElement: [
        {'@type': 'ListItem', position: 1, name: 'Home', item: `${DOMAIN}/animation-maker/`},
        {'@type': 'ListItem', position: 2, name: page.label, item: url},
      ],
    },
    {
      '@type': page.type,
      '@id': `${url}#webpage`,
      url,
      name: title,
      description: desc,
      isPartOf: {'@id': `${DOMAIN}/#website`},
      dateModified: TODAY,
    },
  ];
  html = replaceJsonLd(html, {'@context': 'https://schema.org', '@graph': graph});
  await writeFile(filePath, html, 'utf8');
}

// ---------------------------------------------------------------------------
// 5. Add FAQPage schema to story-machine/index.html matching its 8 visible FAQs
// ---------------------------------------------------------------------------
{
  const filePath = join(root, 'story-machine', 'index.html');
  let html = await readFile(filePath, 'utf8');
  const faqSection = html.match(/<section class="sr-section" id="faq"[\s\S]*?<\/section>/i)?.[0] ?? '';
  const faqs = extractFaqs(faqSection);
  const ldMatch = html.match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/i);
  if (ldMatch && faqs.length > 0) {
    const data = JSON.parse(ldMatch[1]);
    if (Array.isArray(data['@graph'])) {
      // Update WebPage dateModified
      for (const node of data['@graph']) {
        if (node['@type'] === 'WebPage') node.dateModified = TODAY;
      }
      // Replace or append FAQPage
      const existingIdx = data['@graph'].findIndex(n => n['@type'] === 'FAQPage');
      const faqNode = {'@type': 'FAQPage', '@id': `${DOMAIN}/animation-maker/#faq`, mainEntity: faqs};
      if (existingIdx >= 0) data['@graph'][existingIdx] = faqNode;
      else data['@graph'].push(faqNode);
      html = html.replace(ldMatch[0], `<script type="application/ld+json">${JSON.stringify(data)}</script>`);
      await writeFile(filePath, html, 'utf8');
      console.log(`Homepage FAQPage schema synced with ${faqs.length} visible FAQs.`);
    }
  }
}

console.log('Upgraded 7 /compare/* pages, /compare/ hub, 6 guides, 4 trust pages, and homepage FAQPage schema.');
