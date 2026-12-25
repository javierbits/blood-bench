// Render deterministic frames from video/render/index.html with headless Chromium.
// usage: node src/capture.mjs [--preview]
import { chromium } from 'playwright';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const VIDEO_DIR = path.resolve(HERE, '..');
const RENDER_DIR = path.join(VIDEO_DIR, 'render');
const OUT_DIR = path.join(VIDEO_DIR, 'out');
const TL = JSON.parse(fs.readFileSync(path.join(RENDER_DIR, 'timeline.json'), 'utf8'));

const MIME = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
  '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png', '.css': 'text/css',
};

const server = http.createServer((req, res) => {
  const urlPath = decodeURIComponent((req.url || '/').split('?')[0]);
  const rel = urlPath === '/' ? 'index.html' : urlPath.replace(/^\/+/, '');
  const file = path.join(RENDER_DIR, rel);
  if (!file.startsWith(RENDER_DIR)) { res.writeHead(403); res.end(); return; }
  fs.readFile(file, (err, data) => {
    if (err) { res.writeHead(404); res.end('not found'); return; }
    res.writeHead(200, { 'Content-Type': MIME[path.extname(file)] || 'application/octet-stream' });
    res.end(data);
  });
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const port = server.address().port;
const url = `http://127.0.0.1:${port}/index.html`;

const preview = process.argv.includes('--preview');
const fps = TL.fps;
const total = Math.round(TL.duration * fps);
fs.mkdirSync(OUT_DIR, { recursive: true });

const browser = await chromium.launch({ args: ['--force-color-profile=srgb', '--disable-lcd-text'] });
const t0 = Date.now();

async function newPage() {
  const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  page.on('pageerror', e => console.log('PAGEERR', e.message));
  page.on('console', m => { if (m.type() === 'error') console.log('CONSOLE', m.text()); });
  await page.goto(url);
  await page.waitForFunction(() => window.assetsReady === true, { timeout: 120000 });
  return { ctx, page };
}

if (preview) {
  const times = [0.6, 2.4, 4.6, 6.8, 9.2, 12.0, 13.4, 15.6, 18.4, 19.8, 21.6, 24.8,
                 26.2, 28.6, 31.4, 32.6, 35.2, 38.0, 39.2, 41.8, 44.4, 45.4, 47.8, 50.6];
  const { ctx, page } = await newPage();
  for (const t of times) {
    await page.evaluate(async (t) => {
      window.drawFrame(t);
      await new Promise(r => requestAnimationFrame(() => r()));
    }, t);
    await page.screenshot({ path: path.join(OUT_DIR, `preview-${String(t).replace('.', '_')}.png`) });
  }
  await ctx.close();
  await browser.close();
  server.close();
  console.log('preview done', ((Date.now() - t0) / 1000).toFixed(1) + 's');
  process.exit(0);
}

const framesDir = path.join(OUT_DIR, 'frames');
fs.rmSync(framesDir, { recursive: true, force: true });
fs.mkdirSync(framesDir, { recursive: true });
const workers = 6;
let done = 0;
await Promise.all(Array.from({ length: workers }, async (_, w) => {
  const { ctx, page } = await newPage();
  for (let i = w; i < total; i += workers) {
    const t = i / fps;
    await page.evaluate(async (t) => {
      window.drawFrame(t);
      await new Promise(r => requestAnimationFrame(() => r()));
    }, t);
    await page.screenshot({ path: path.join(framesDir, `f_${String(i).padStart(5, '0')}.jpg`), type: 'jpeg', quality: 93 });
    if (++done % 200 === 0) console.log(done, '/', total, ((Date.now() - t0) / 1000).toFixed(1) + 's');
  }
  await ctx.close();
}));
await browser.close();
server.close();
console.log('frames', total, 'in', ((Date.now() - t0) / 1000).toFixed(1) + 's');
