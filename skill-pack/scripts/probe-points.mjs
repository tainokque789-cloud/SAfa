import {openBrowser} from '@remotion/renderer';
import {readFileSync} from 'node:fs';
const env = JSON.parse(readFileSync('out/browser/env.json', 'utf8'));
process.env.LD_LIBRARY_PATH = [env.ldLibraryPath, process.env.LD_LIBRARY_PATH].filter(Boolean).join(':');
const browser = await openBrowser('chrome', {browserExecutable: env.executable, chromiumOptions: {gl: 'swangle'}});
const page = await browser.newPage({context: null, initialUrl: 'about:blank', logLevel: 'error'});
await page.evaluate(() => { location.href = 'http://127.0.0.1:4173/house/?aa=0'; });
for (let i = 0; i < 120; i++) {
  if (await page.evaluate(() => !!window.__camAt).catch(() => false)) break;
  await new Promise((r) => setTimeout(r, 400));
}
const pts = JSON.parse(process.argv[2]);
const out = await page.evaluate((pts) => {
  const {colliders} = window.__house.world;
  return pts.map(([x, y, z]) => {
    let best = Infinity, which = null;
    for (const b of colliders) {
      const dx = Math.max(b.min.x - x, x - b.max.x);
      const dy = Math.max(b.min.y - y, y - b.max.y);
      const dz = Math.max(b.min.z - z, z - b.max.z);
      const d = Math.hypot(Math.max(dx, 0), Math.max(dy, 0), Math.max(dz, 0));
      const inside = dx < 0 && dy < 0 && dz < 0;
      const v = inside ? -0.01 : d;
      if (v < best) { best = v; which = [b.min.toArray().map(n=>+n.toFixed(2)), b.max.toArray().map(n=>+n.toFixed(2))]; }
    }
    return {p: [x, y, z], d: +best.toFixed(2), box: which};
  });
}, pts);
for (const r of out) console.log(r.d.toFixed(2).padStart(6), JSON.stringify(r.p), r.d < 0.35 ? '⚠' : '', JSON.stringify(r.box));
await browser.close({silent: true});
