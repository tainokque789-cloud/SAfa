/** Sonda: quais colliders estão mais perto da lente em um instante t? (uso: node scripts/probe-clearance.mjs 66.9) */
import {openBrowser} from "@remotion/renderer";
import {readFileSync} from 'node:fs';
const env = JSON.parse(readFileSync('out/browser/env.json', 'utf8'));
process.env.LD_LIBRARY_PATH = [env.ldLibraryPath, process.env.LD_LIBRARY_PATH].filter(Boolean).join(':');
const browser = await openBrowser('chrome', {browserExecutable: env.executable, chromiumOptions: {gl: 'swangle'}});
const page = await browser.newPage({context: null, initialUrl: 'about:blank', logLevel: 'error'});
await page.evaluate(() => { location.href = 'http://127.0.0.1:4173/house/?aa=0'; });
for (let i = 0; i < 90; i++) {
  if (await page.evaluate(() => !!window.__camAt).catch(() => false)) break;
  await new Promise((r) => setTimeout(r, 400));
}
const t = Number(process.argv[2] ?? 66.9);
const out = await page.evaluate((t) => {
  const {colliders} = window.__house.world;
  const p = window.__camAt(t).pos;
  const rows = colliders.map((b) => {
    const dx = Math.max(b.min.x - p[0], p[0] - b.max.x);
    const dy = Math.max(b.min.y - p[1], p[1] - b.max.y);
    const dz = Math.max(b.min.z - p[2], p[2] - b.max.z);
    const d = Math.hypot(Math.max(dx, 0), Math.max(dy, 0), Math.max(dz, 0));
    return {d: +d.toFixed(2), min: [b.min.x, b.min.y, b.min.z].map((v) => +v.toFixed(2)), max: [b.max.x, b.max.y, b.max.z].map((v) => +v.toFixed(2))};
  }).sort((a, b) => a.d - b.d).slice(0, 4);
  return {p: p.map((v) => +v.toFixed(2)), rows};
}, t);
console.log(JSON.stringify(out, null, 1));
await browser.close({silent: true});
