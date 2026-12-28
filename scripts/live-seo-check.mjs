const origin = process.env.SHORTCLIPR_PUBLIC_ORIGIN ?? 'https://shortclipr.com';
const canonicalOrigin = 'https://shortclipr.com';
const failures = [];

try {
const check = (condition, message) => { if (!condition) failures.push(message); };
const request = path => fetch(`${origin}${path}`, {redirect: 'manual'});

const root = await request('/');
check(root.status === 301, `/: expected 301, received ${root.status}`);
check(root.headers.get('location') === '/animation-maker/', `/: expected Location /animation-maker/, received ${root.headers.get('location')}`);

const legacyLanding = await request('/story-machine/');
check(legacyLanding.status === 301 && legacyLanding.headers.get('location') === '/animation-maker/', `/story-machine/: expected redirect to /animation-maker/, received ${legacyLanding.status} ${legacyLanding.headers.get('location')}`);

const landing = await request('/animation-maker/');
const landingHtml = await landing.text();
check(landing.status === 200, `/animation-maker/: expected 200, received ${landing.status}`);
check(landingHtml.includes('<title>ShortClipr: AI Animator for Animated Short Videos</title>'), '/animation-maker/: current AI animator title is not deployed');
check(landingHtml.includes('AI Animator for'), '/animation-maker/: current hero message is not deployed');
check(landingHtml.includes('https://shortclipr.com/animation-maker/'), '/animation-maker/: canonical URL is missing');

const merged = await request('/prompt-to-video/');
check(merged.status === 301 && merged.headers.get('location') === '/text-to-animation/', `/prompt-to-video/: expected redirect to /text-to-animation/, received ${merged.status} ${merged.headers.get('location')}`);

const legacy = await request('/youtube-shorts/');
check(legacy.status === 410, `/youtube-shorts/: expected 410, received ${legacy.status}`);

const robots = await request('/robots.txt');
const robotsText = await robots.text();
check(robots.status === 200, `/robots.txt: expected 200, received ${robots.status}`);
check(robotsText.includes(`Sitemap: ${canonicalOrigin}/sitemap.xml`), '/robots.txt: sitemap declaration is missing');
check(/User-agent: OAI-SearchBot\r?\nAllow: \//.test(robotsText), '/robots.txt: OAI-SearchBot is not allowed');

const sitemap = await request('/sitemap.xml');
const sitemapText = await sitemap.text();
check(sitemap.status === 200, `/sitemap.xml: expected 200, received ${sitemap.status}`);
check(sitemapText.includes(`${canonicalOrigin}/animation-maker/`), '/sitemap.xml: canonical landing page is missing');
check(!sitemapText.includes('/youtube-shorts'), '/sitemap.xml: retired clipping URLs must not be listed');

if (failures.length) {
  console.error(`Live SEO check failed for ${origin}:`);
  for (const failure of failures) console.error(`- ${failure}`);
  process.exitCode = 1;
} else {
  console.log(`Live SEO check passed for ${origin}: canonical landing, legacy removals, robots, and sitemap are current.`);
}
} catch (error) {
  console.error(`Live SEO check could not reach ${origin}: ${error instanceof Error ? error.message : String(error)}`);
  process.exitCode = 1;
}
