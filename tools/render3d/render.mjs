// Driver: renderiza frames [start, end] (30 fps, 1080x1920) da cena Three.js via Chromium headless (SwiftShader).
// Uso: node render.mjs <startFrame> <endFrame> <outDir>
import http from 'http';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const root = path.dirname(fileURLToPath(import.meta.url));
// bibliotecas do Chromium empacotado (extraídas de al2/al2023) — ver extract_libs.mjs
process.env.LD_LIBRARY_PATH = [path.join(root, 'libs/lib'), path.join(root, 'libs/lib64'), process.env.LD_LIBRARY_PATH || ''].filter(Boolean).join(':');

const { default: chromium } = await import('@sparticuz/chromium');
const { chromium: pw } = await import('playwright-core');

const [startF, endF, outDir] = [parseInt(process.argv[2], 10), parseInt(process.argv[3], 10), process.argv[4]];
const FPS = 30;
fs.mkdirSync(outDir, { recursive: true });

const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.ttf': 'font/ttf', '.json': 'application/json' };
const server = http.createServer((req, res) => {
  const urlPath = decodeURIComponent(req.url.split('?')[0]);
  const file = path.join(root, urlPath === '/' ? 'index.html' : urlPath);
  if (!file.startsWith(root) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) { res.writeHead(404); res.end(); return; }
  res.writeHead(200, { 'Content-Type': MIME[path.extname(file)] || 'application/octet-stream' });
  fs.createReadStream(file).pipe(res);
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const port = server.address().port;

const exe = await chromium.executablePath();
const browser = await pw.launch({ executablePath: exe, args: chromium.args, headless: true });
const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
page.on('pageerror', e => console.error('[pageerror]', e.message));
page.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') console.error('[page]', m.text()); });
await page.goto(`http://127.0.0.1:${port}/index.html`, { waitUntil: 'load' });
await page.waitForFunction('window.__ready === true', null, { timeout: 180000 });
console.error('[render] scene ready; frames', startF, '->', endF);

const t0 = Date.now();
for (let f = startF; f <= endF; f++) {
  const out = path.join(outDir, `f${String(f).padStart(5, '0')}.png`);
  if (fs.existsSync(out) && fs.statSync(out).size > 1000) continue; // retomada idempotente
  const t = f / FPS;
  await page.evaluate(tt => window.renderAt(tt), t);
  await page.screenshot({ path: out, type: 'png', clip: { x: 0, y: 0, width: 1080, height: 1920 } });
  if ((f - startF) % 15 === 0) console.error(`[render] frame ${f} t=${t.toFixed(2)}s elapsed=${((Date.now() - t0) / 1000).toFixed(1)}s`);
}
console.error('[render] done', ((Date.now() - t0) / 1000).toFixed(1), 's');
await browser.close();
server.close();
