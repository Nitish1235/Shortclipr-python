import {access, readFile, readdir} from 'node:fs/promises';
import {constants as fsConstants} from 'node:fs';
import {dirname, join, relative, sep} from 'node:path';
import {fileURLToPath} from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));
const domain = 'https://shortclipr.com';
const problems = [];
const check = (condition, message) => { if (!condition) problems.push(message); };

async function walk(folder) {
  const entries = await readdir(folder, {withFileTypes: true});
  const files = [];
  for (const entry of entries) {
    const path = join(folder, entry.name);
    if (entry.isDirectory()) files.push(...await walk(path));
    else files.push(path);
  }
  return files;
}

function tagWith(html, tagName, attribute, value) {
  const tags = html.match(new RegExp(`<${tagName}\\b[^>]*>`, 'gi')) ?? [];
  return tags.find(tag => new RegExp(`\\b${attribute}=["']${value}["']`, 'i').test(tag)) ?? '';
}

function attribute(tag, name) {
  return tag.match(new RegExp(`\\b${name}=["']([^"']*)["']`, 'i'))?.[1] ?? '';
}

function titleOf(html) {
  return html.match(/<title>([\s\S]*?)<\/title>/i)?.[1].trim() ?? '';
}

function routeFor(file) {
  const normalized = relative(root, dirname(file)).split(sep).join('/');
  if (normalized === 'story-machine') return '/animation-maker/';
  return `/${normalized.replace(/^public\//, '')}/`;
}

async function exists(path) {
  try {
    await access(path, fsConstants.F_OK);
    return true;
  } catch {
    return false;
  }
}

async function resolvesInternalPath(pathname) {
  if (pathname === '/' || pathname === '/login' || pathname === '/animation-maker' || pathname === '/animation-maker/' || /^\/(studio|admin)(\/|$)/.test(pathname)) return true;
  const clean = decodeURIComponent(pathname).replace(/^\//, '');
  const candidates = pathname.endsWith('/')
    ? [join(root, clean, 'index.html'), join(root, 'public', clean, 'index.html')]
    : [join(root, clean), join(root, 'public', clean)];
  for (const candidate of candidates) if (await exists(candidate)) return true;
  return false;
}

const allPublicFiles = await walk(join(root, 'public'));
const publicPages = allPublicFiles.filter(file => file.endsWith(`${sep}index.html`) && !file.includes(`${sep}landing-demo${sep}`));
const pages = [join(root, 'story-machine', 'index.html'), ...publicPages];
const pageRoutes = new Set(pages.map(routeFor));
const indexableRoutes = new Set();
const seenTitles = new Map();
const seenDescriptions = new Map();
const inboundLinks = new Map([...pageRoutes].map(route => [route, new Set()]));

function decodeEntities(value) {
  return value
    .replace(/&quot;/g, '"')
    .replace(/&#x27;|&#39;/g, "'")
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&amp;/g, '&');
}

function structuredNodes(value) {
  if (Array.isArray(value)) return value.flatMap(structuredNodes);
  if (!value || typeof value !== 'object') return [];
  return [value, ...Object.values(value).flatMap(structuredNodes)];
}

const retiredClaims = [
  /fastest (?:and|&|&amp;) cheapest/i,
  /cheapest in the industry/i,
  /lowest cost (?:per video )?in the industry/i,
  /free 15[- ]?s/i,
  /one free 15/i,
  /animation model/i,
];

for (const file of pages) {
  const html = await readFile(file, 'utf8');
  const label = relative(root, file).split(sep).join('/');
  const route = routeFor(file);
  const expectedCanonical = `${domain}${route}`;
  const title = titleOf(html);
  const description = attribute(tagWith(html, 'meta', 'name', 'description'), 'content');
  const robots = attribute(tagWith(html, 'meta', 'name', 'robots'), 'content');
  const isNoindex = robots.includes('noindex');
  const canonical = attribute(tagWith(html, 'link', 'rel', 'canonical'), 'href');
  const ogTitle = attribute(tagWith(html, 'meta', 'property', 'og:title'), 'content');
  const ogDescription = attribute(tagWith(html, 'meta', 'property', 'og:description'), 'content');
  const ogUrl = attribute(tagWith(html, 'meta', 'property', 'og:url'), 'content');
  const twitterCard = attribute(tagWith(html, 'meta', 'name', 'twitter:card'), 'content');
  const twitterTitle = attribute(tagWith(html, 'meta', 'name', 'twitter:title'), 'content');
  const twitterDescription = attribute(tagWith(html, 'meta', 'name', 'twitter:description'), 'content');

  check(/<!doctype html>/i.test(html), `${label}: missing HTML doctype`);
  check(/<html\b[^>]*\blang=["']en["']/i.test(html), `${label}: missing English language declaration`);
  check(Boolean(title), `${label}: missing title`);
  check(Boolean(description), `${label}: missing meta description`);
  if (!isNoindex) {
    check(robots.includes('index') && robots.includes('follow'), `${label}: is not explicitly indexable`);
    indexableRoutes.add(route);
  }
  check(canonical === expectedCanonical, `${label}: canonical must be ${expectedCanonical}`);
  check(ogTitle === title, `${label}: og:title does not match the page title`);
  check(ogDescription === description, `${label}: og:description does not match the page description`);
  check(ogUrl === canonical, `${label}: og:url does not match the canonical URL`);
  check(twitterCard === 'summary_large_image', `${label}: missing large Twitter card metadata`);
  check(twitterTitle === title, `${label}: twitter:title does not match the page title`);
  check(twitterDescription === description, `${label}: twitter:description does not match the page description`);
  check(Boolean(tagWith(html, 'link', 'rel', 'icon')), `${label}: missing favicon`);

  const plainTitle = decodeEntities(title);
  const plainDescription = decodeEntities(description);
  check(plainTitle.length <= 60, `${label}: title is ${plainTitle.length} characters; keep it within 60`);
  check(plainDescription.length >= 70 && plainDescription.length <= 160, `${label}: meta description is ${plainDescription.length} characters; keep it between 70 and 160`);

  const ogImage = attribute(tagWith(html, 'meta', 'property', 'og:image'), 'content');
  const twitterImage = attribute(tagWith(html, 'meta', 'name', 'twitter:image'), 'content');
  check(ogImage.startsWith(`${domain}/`), `${label}: missing absolute og:image`);
  check(twitterImage === ogImage, `${label}: twitter:image does not match og:image`);
  if (ogImage.startsWith(`${domain}/`)) {
    const imagePath = ogImage.slice(domain.length);
    const localImage = imagePath.startsWith('/animation-maker/')
      ? join(root, 'story-machine', imagePath.slice('/animation-maker/'.length))
      : join(root, 'public', imagePath);
    check(await exists(localImage), `${label}: og:image file is missing: ${imagePath}`);
  }

  for (const claim of retiredClaims) check(!claim.test(html), `${label}: contains retired marketing claim ${claim}`);
  check(!/<a\b[^>]*href=["']\/[^"']*["'][^>]*rel=["'][^"']*nofollow/i.test(html), `${label}: internal link is marked nofollow`);
  check((html.match(/<h1\b/gi) ?? []).length === 1, `${label}: must contain exactly one h1`);

  if (seenTitles.has(title)) problems.push(`${label}: duplicates title from ${seenTitles.get(title)}`);
  else seenTitles.set(title, label);
  if (seenDescriptions.has(description)) problems.push(`${label}: duplicates description from ${seenDescriptions.get(description)}`);
  else seenDescriptions.set(description, label);

  const jsonLdBlocks = [...html.matchAll(/<script\b[^>]*type=["']application\/ld\+json["'][^>]*>([\s\S]*?)<\/script>/gi)];
  check(jsonLdBlocks.length > 0, `${label}: missing JSON-LD structured data`);
  for (const [, json] of jsonLdBlocks) {
    let data;
    try { data = JSON.parse(json); }
    catch { problems.push(`${label}: contains invalid JSON-LD`); continue; }
    const nodes = structuredNodes(data);
    const page = nodes.find(node => ['WebPage', 'CollectionPage', 'ContactPage'].includes(node['@type']));
    check(Boolean(page), `${label}: JSON-LD is missing a WebPage entry`);
    if (page) {
      check(page.name === plainTitle, `${label}: JSON-LD page name does not match the page title`);
      check(page.description === plainDescription, `${label}: JSON-LD page description does not match the meta description`);
    }
    const questions = nodes.filter(node => node['@type'] === 'Question').length;
    const visibleQuestions = (html.match(/<details(?: open)?>/gi) ?? []).length;
    check(questions === visibleQuestions, `${label}: JSON-LD lists ${questions} FAQs but the page shows ${visibleQuestions}`);
    for (const offer of nodes.filter(node => node['@type'] === 'Offer')) {
      check(Number(offer.price) > 0, `${label}: JSON-LD offer must use a paid plan price`);
    }
  }

  const hrefs = [...html.matchAll(/\bhref=["']([^"']+)["']/gi)].map(match => match[1]);
  for (const href of hrefs) {
    if (!href.startsWith('/') || href.startsWith('//')) continue;
    const pathname = new URL(href, domain).pathname;
    if (!await resolvesInternalPath(pathname)) problems.push(`${label}: broken internal link ${href}`);
    if (pathname !== route) inboundLinks.get(pathname)?.add(route);
  }
}

for (const [route, sources] of inboundLinks) {
  check(sources.size > 0, `${route}: no other page links to this page`);
}

const nginx = await readFile(join(root, 'nginx.conf'), 'utf8');
for (const [, from, to] of nginx.matchAll(/location (?:\^~|=) (\S+) \{ return 301 (\/[^;\s]*); \}/g)) {
  check(!pageRoutes.has(from), `nginx.conf: ${from} is redirected but still has a page`);
  if (to.endsWith('/')) check(pageRoutes.has(to), `nginx.conf: ${from} redirects to missing page ${to}`);
}

const llms = await readFile(join(root, 'public', 'llms.txt'), 'utf8');
for (const [, path] of llms.matchAll(/https:\/\/shortclipr\.com(\/[^)\s]*)/g)) {
  check(pageRoutes.has(path), `llms.txt: links to missing page ${path}`);
}
for (const claim of retiredClaims) check(!claim.test(llms), `llms.txt: contains retired marketing claim ${claim}`);

const sitemap = await readFile(join(root, 'public', 'sitemap.xml'), 'utf8');
const sitemapEntries = [...sitemap.matchAll(/<url>\s*<loc>([^<]+)<\/loc>\s*<lastmod>([^<]+)<\/lastmod>\s*<\/url>/g)];
const sitemapRoutes = new Set();
for (const [, loc, lastmod] of sitemapEntries) {
  let url;
  try { url = new URL(loc); }
  catch { problems.push(`sitemap.xml: invalid URL ${loc}`); continue; }
  check(url.origin === domain, `sitemap.xml: URL must use ${domain}: ${loc}`);
  check(/^\d{4}-\d{2}-\d{2}$/.test(lastmod) && !Number.isNaN(Date.parse(lastmod)), `sitemap.xml: invalid lastmod for ${loc}`);
  check(indexableRoutes.has(url.pathname), `sitemap.xml: ${loc} has no indexable page`);
  check(!sitemapRoutes.has(url.pathname), `sitemap.xml: duplicate URL ${loc}`);
  sitemapRoutes.add(url.pathname);
}
check(sitemapEntries.length === indexableRoutes.size, `sitemap.xml: expected ${indexableRoutes.size} canonical URLs, found ${sitemapEntries.length}`);
for (const route of indexableRoutes) check(sitemapRoutes.has(route), `sitemap.xml: missing ${domain}${route}`);

const robots = await readFile(join(root, 'public', 'robots.txt'), 'utf8');
check(robots.includes('User-agent: *'), 'robots.txt: missing default crawler group');
check(/User-agent: \*\r?\nAllow: \//.test(robots), 'robots.txt: default crawlers are not allowed to read noindex directives');
check(/User-agent: GPTBot\r?\nAllow: \//.test(robots), 'robots.txt: GPTBot is not allowed to crawl public pages');
check(/User-agent: ClaudeBot\r?\nAllow: \//.test(robots), 'robots.txt: ClaudeBot is not allowed to crawl public pages');
check(/User-agent: Google-Extended\r?\nAllow: \//.test(robots), 'robots.txt: Google-Extended is not allowed to crawl public pages');
check(robots.includes(`Sitemap: ${domain}/sitemap.xml`), 'robots.txt: missing absolute sitemap declaration');
for (const group of robots.split(/\r?\n\s*\r?\n/).filter(block => block.includes('User-agent:'))) {
  const agent = group.match(/User-agent:\s*(\S+)/)?.[1];
  for (const path of ['/studio/', '/admin/', '/api/']) {
    check(group.includes(`Disallow: ${path}`), `robots.txt: ${agent} is not blocked from ${path}`);
  }
}

for (const [file, label] of [
  [join(root, 'index.html'), 'SPA shell'],
  [join(root, 'public', 'landing-demo', 'index.html'), 'landing demo'],
  [join(root, 'public', '404.html'), '404 page'],
]) {
  const html = await readFile(file, 'utf8');
  const directives = attribute(tagWith(html, 'meta', 'name', 'robots'), 'content');
  check(directives.includes('noindex'), `${label}: must remain noindex`);
}

if (problems.length) {
  console.error('SEO audit failed:');
  for (const problem of problems) console.error(`- ${problem}`);
  process.exitCode = 1;
} else {
  console.log(`SEO audit passed: ${pages.length} indexable pages, ${sitemapEntries.length} sitemap URLs, canonical metadata, structured data, robots directives, and internal links are aligned.`);
}
