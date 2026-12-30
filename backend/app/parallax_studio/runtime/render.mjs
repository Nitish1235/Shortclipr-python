// Renders a compiled Parallax Studio film to MP4, or to still frames with --stills.
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { spawn } from 'node:child_process';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const opt = (name, fallback) => { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : fallback; };
const filmPath = args[0];
const out = opt('--out');
const stills = opt('--stills');
const modules = opt('--modules', path.join(process.env.DRAWN_BY_CODE_ROOT || '/app/drawn_by_code', 'node_modules'));

const require = createRequire(path.join(modules, 'noop.js'));
const { chromium } = require('playwright-core');

const film = JSON.parse(fs.readFileSync(filmPath, 'utf8'));
const vocab = JSON.parse(fs.readFileSync(path.join(HERE, '..', 'vocabulary.json'), 'utf8'));
const scripts = ['core.js', 'sets.js', 'props.js', 'rig.js', 'characters.js', 'film.js', 'compose.js'].map((f) => fs.readFileSync(path.join(HERE, f), 'utf8'));
const chrome = process.env.CHROME_PATH || ['/usr/bin/chromium', '/usr/bin/chromium-browser', '/usr/bin/google-chrome'].find((p) => fs.existsSync(p));

const emit = (o) => process.stdout.write(JSON.stringify(o) + '\n');

async function openPage(browser) {
  const page = await browser.newPage({ viewport: { width: 400, height: 400 } });
  await page.setContent('<!doctype html><html><body style="margin:0"></body></html>');
  for (const s of scripts) await page.addScriptTag({ content: s });
  await page.evaluate(([f, v]) => {
    const c = document.createElement('canvas');
    c.width = f.width; c.height = f.height;
    const g = c.getContext('2d', { alpha: false });
    const prepared = window.Parallax.film.prepare(f, v);
    window.__frame = (t, type, q) => { window.Parallax.film.render(prepared, g, t); return c.toDataURL(type, q).split(',')[1]; };
  }, [film, vocab]);
  return page;
}

const frame = async (page, t, type = 'image/jpeg', q = 0.88) => Buffer.from(await page.evaluate(([t, type, q]) => window.__frame(t, type, q), [t, type, q]), 'base64');

const launchArgs = ['--no-sandbox', '--disable-setuid-sandbox', '--disable-dev-shm-usage', '--font-render-hinting=none'];
if (process.env.PARALLAX_SOFTWARE_GL === '1') launchArgs.push('--disable-gpu');
const browser = await chromium.launch({ executablePath: chrome, args: launchArgs });
try {
  if (stills) {
    const page = await openPage(browser);
    fs.mkdirSync(out, { recursive: true });
    const times = stills.split(',').map(Number);
    for (let i = 0; i < times.length; i++) fs.writeFileSync(path.join(out, `s_${String(i).padStart(3, '0')}.png`), await frame(page, times[i], 'image/png'));
  } else {
    const fps = film.fps || 30;
    const total = Math.round(film.duration * fps);
    const workers = Math.max(1, Math.min(Number(opt('--workers', Math.min(3, os.cpus().length))), 4));
    const pages = await Promise.all(Array.from({ length: workers }, () => openPage(browser)));
    const ff = spawn(process.env.FFMPEG_PATH || 'ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(fps), '-c:v', 'mjpeg', '-i', '-',
      '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', '-r', String(fps), '-movflags', '+faststart', out], { stdio: ['pipe', 'ignore', 'pipe'] });
    let err = '';
    ff.stderr.on('data', (d) => { err = (err + d).slice(-2000); });
    let failure = null;
    const done = new Promise((res, rej) => {
      ff.on('close', (c) => (c === 0 ? res() : rej(new Error('ffmpeg failed: ' + err))));
      ff.on('error', rej);
    });
    // Settles only by rejecting, so any wait raced against it fails as soon as FFmpeg dies.
    const died = done.then(() => { throw new Error('ffmpeg exited early'); });
    died.catch((e) => { failure = e; });
    ff.stdin.on('error', () => {});
    let last = -1;
    try {
      for (let i = 0; i < total; i += workers) {
        if (failure) throw failure;
        const batch = [];
        for (let k = 0; k < workers && i + k < total; k++) batch.push(frame(pages[k], (i + k) / fps));
        for (const buf of await Promise.race([Promise.all(batch), died])) {
          if (!ff.stdin.write(buf)) await Promise.race([new Promise((r) => ff.stdin.once('drain', r)), died]);
        }
        const pct = Math.floor(((i + workers) / total) * 100);
        if (pct >= last + 5) { last = pct; emit({ event: 'parallax.progress', progress: Math.min(100, pct) }); }
      }
      ff.stdin.end();
      await done;
    } catch (e) {
      if (ff.exitCode === null) ff.kill('SIGKILL');
      throw e;
    }
    emit({ event: 'parallax.done', frames: total });
  }
} finally {
  await browser.close();
}
