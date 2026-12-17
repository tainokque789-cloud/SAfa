import {openBrowser} from '@remotion/renderer';
import {readFileSync} from 'node:fs';
const env = JSON.parse(readFileSync('out/browser/env.json', 'utf8'));
process.env.LD_LIBRARY_PATH = [env.ldLibraryPath, process.env.LD_LIBRARY_PATH].filter(Boolean).join(':');
const browser = await openBrowser('chrome', {browserExecutable: env.executable, chromiumOptions: {gl: 'swangle'}});
const page = await browser.newPage({context: null, initialUrl: 'about:blank', logLevel: 'error'});
await page.evaluate(() => { location.href = 'http://127.0.0.1:4173/house/?aa=0'; });
for (let i = 0; i < 120; i++) {
  if (await page.evaluate(() => !!window.__captureFrame).catch(() => false)) break;
  await new Promise((r) => setTimeout(r, 400));
}
const out = await page.evaluate(async (ts) => {
  const res = [];
  for (const t of ts) {
    window.__captureFrame(t, {w: 1080, h: 1920, q: 0.5});
    const w = window.__house.world;
    const g = (grp) => {
      if (!grp) return {missing: true};
      const sp = grp.children?.[2];
      const b = grp.children?.[1];
      return {
        spot: sp && typeof sp.intensity === 'number' ? +sp.intensity.toFixed(1) : null,
        bulb: b?.material?.color?.getHexString?.() ?? null,
        x: +grp.position.x.toFixed(2),
        n: grp.children.length,
      };
    };
    res.push({t, corridor: g(w.corridorLamp), kitchen: g(w.kitchenLamp), garage: g(w.garageLamp)});
  }
  return res;
}, [12.2, 44.0, 45.6, 49.0, 55.0]);
console.log(JSON.stringify(out, null, 1));
await browser.close({silent: true});
