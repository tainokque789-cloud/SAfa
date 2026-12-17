/** Sonda: o que está no pixel (ndcX, ndcY) em um instante t? */
import {openBrowser} from '@remotion/renderer';
import {readFileSync} from 'node:fs';
const env = JSON.parse(readFileSync('out/browser/env.json', 'utf8'));
process.env.LD_LIBRARY_PATH = [env.ldLibraryPath, process.env.LD_LIBRARY_PATH].filter(Boolean).join(':');
const browser = await openBrowser('chrome', {browserExecutable: env.executable, chromiumOptions: {gl: 'swangle'}});
const page = await browser.newPage({context: null, initialUrl: 'about:blank', logLevel: 'error'});
await page.evaluate(() => {
  location.href = 'http://127.0.0.1:4173/house/?aa=0';
});
for (let i = 0; i < 90; i++) {
  if (await page.evaluate(() => !!window.__camAt).catch(() => false)) break;
  await new Promise((r) => setTimeout(r, 500));
}
const t = Number(process.argv[2] ?? 62);
const ndc = [Number(process.argv[3] ?? -0.6), Number(process.argv[4] ?? -0.7)];
const out = await page.evaluate(async ({t, ndc}) => {
  const {state} = window.__house;
  document.getElementById('m-tour').click();
  state.t = t;
  state.playing = false;
  window.__tick(0);
  const THREE = await import('/vendor/three.module.js');
  const {scene, camera} = window.__house;
  camera.updateMatrixWorld(true);
  const rc = new THREE.Raycaster();
  rc.setFromCamera(new THREE.Vector2(ndc[0], ndc[1]), camera);
  const hits = rc.intersectObjects(scene.children, true).slice(0, 4);
  return hits.map((h) => ({
    d: +h.distance.toFixed(2),
    geo: h.object.geometry.type,
    color: h.object.material?.color?.getHexString?.(),
    emissive: h.object.material?.emissive?.getHexString?.(),
    pos: h.point.toArray().map((v) => +v.toFixed(2)),
  }));
}, {t, ndc});
console.log(JSON.stringify(out, null, 1));
await browser.close({silent: true});
