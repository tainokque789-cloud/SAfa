/**
 * audit-path.mjs — o trajeto da câmera atravessa parede/móvel?
 *
 * Compara a posição do olho (cameraAt(t), a MESMA função que gera o vídeo) com
 * as caixas de colisão da casa. Se o olho estiver dentro de uma caixa sólida
 * em algum instante, o quadro é uma parede de perto — e o vídeo "atravessa".
 *
 * Uso: node scripts/audit-path.mjs [--url http://127.0.0.1:4173/?aa=0]
 */
import {openBrowser} from '@remotion/renderer';
import {readFileSync} from 'node:fs';
const env = JSON.parse(readFileSync('out/browser/env.json', 'utf8'));
process.env.LD_LIBRARY_PATH = [env.ldLibraryPath, process.env.LD_LIBRARY_PATH].filter(Boolean).join(':');
const argv = process.argv.slice(2);
const i = argv.indexOf('--url');
const URL_ = i >= 0 ? argv[i + 1] : 'http://127.0.0.1:4173/?aa=0';

const browser = await openBrowser('chrome', {browserExecutable: env.executable, chromiumOptions: {gl: 'swangle'}});
const page = await browser.newPage({context: null, initialUrl: 'about:blank', logLevel: 'error'});
await page.evaluate((u) => { location.href = u; }, URL_);
for (let k = 0; k < 60; k++) {
  if (await page.evaluate(() => !!window.__camAt).catch(() => false)) break;
  await new Promise((r) => setTimeout(r, 500));
}
const hits = await page.evaluate(() => {
  const {colliders} = window.__house.world;
  const out = [];
  const MARGIN = 0.22; // folga do corpo em volta do olho
  for (let f = 0; f <= 93 * 10; f++) {
    const t = f / 10;
    const {pos} = window.__camAt(t);
    for (const b of colliders) {
      if (pos[0] > b.min.x - MARGIN && pos[0] < b.max.x + MARGIN &&
          pos[1] > b.min.y - MARGIN && pos[1] < b.max.y + MARGIN &&
          pos[2] > b.min.z - MARGIN && pos[2] < b.max.z + MARGIN) {
        out.push({t: +t.toFixed(1), pos: pos.map((v) => +v.toFixed(2)),
          box: [b.min.toArray().map((v) => +v.toFixed(2)), b.max.toArray().map((v) => +v.toFixed(2))]});
        break;
      }
    }
  }
  return out;
});
await browser.close({silent: true});
if (!hits.length) {
  console.log('trajeto limpo: nenhum instante com o olho dentro de parede/móvel');
  process.exit(0);
}
// agrupa em trechos contínuos
let run = [hits[0]];
const runs = [];
for (let k = 1; k < hits.length; k++) {
  if (hits[k].t - hits[k - 1].t <= 0.2) run.push(hits[k]);
  else { runs.push(run); run = [hits[k]]; }
}
runs.push(run);
console.log(`${hits.length} décimos de segundo com o olho DENTRO de geometria:`);
for (const r of runs) {
  console.log(`  ${r[0].t}s → ${r[r.length - 1].t}s  (pos ${r[0].pos.join(', ')}) box ${JSON.stringify(r[0].box)}`);
}
process.exit(1);
