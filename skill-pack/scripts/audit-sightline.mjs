#!/usr/bin/env node
/**
 * audit-sightline.mjs — portão 3: alguma coisa entre a CÂMERA e o URSO?
 *
 * Por que existe: a folga da câmera (analyze-path) mede câmera↔parede. Isso não
 * diz nada sobre o que fica na LINHA DE VISÃO até o urso — o carro da garagem
 * tapava o urso inteiro e nenhum gate reclamava, porque o carro não era
 * collider nem obstáculo para nenhuma das duas medidas.
 *
 * O que faz: a cada 0,25 s, se o urso está no plano, lança um raio da câmera até
 * a cabeça dele (x, 1.55, z) e compara a primeira batida com a distância até a
 * cabeça. Se bate em algo 0,6 m antes da cabeça, há um prop no meio.
 *
 * Uso: node scripts/audit-sightline.mjs [--step 0.25] [--json]
 */
import {openBrowser} from '@remotion/renderer';
import {readFileSync} from 'node:fs';
import {bearAt, cameraAt, TOTAL} from '../site/house/plan.js';

const env = JSON.parse(readFileSync('out/browser/env.json', 'utf8'));
process.env.LD_LIBRARY_PATH = [env.ldLibraryPath, process.env.LD_LIBRARY_PATH].filter(Boolean).join(':');

const argv = process.argv.slice(2);
const arg = (n, d) => (argv.includes(n) ? argv[argv.indexOf(n) + 1] : d);
const STEP = Number(arg('--step', 0.25));

const samples = [];
for (let t = 0; t <= TOTAL; t += STEP) samples.push(+t.toFixed(2));

const browser = await openBrowser('chrome', {browserExecutable: env.executable, chromiumOptions: {gl: 'swangle'}});
const page = await browser.newPage({context: null, initialUrl: 'about:blank', logLevel: 'error'});
await page.evaluate(() => {
  location.href = 'http://127.0.0.1:4173/house/?aa=0';
});
for (let i = 0; i < 120; i++) {
  if (await page.evaluate(() => !!window.__camAt).catch(() => false)) break;
  await new Promise((r) => setTimeout(r, 500));
}

const out = await page.evaluate(
  async ({samples, plan}) => {
    const THREE = await import('/vendor/three.module.js');
    const {scene, state, bear: bearRoot, bearReflection} = window.__house;
    // o próprio urso (e o reflexo dele) não contam como prop na frente dele:
    // o raio entra na malha e "bate na barriga" 1,4 m antes da cabeça, o que
    // fazia o teste acusar 100% das amostras.
    const {colliders} = window.__house.world;
    const boxes = colliders.map((b) => ({min: [b.min.x, b.min.y, b.min.z], max: [b.max.x, b.max.y, b.max.z]}));
    const inside = (p, b) =>
      p[0] > b.min[0] && p[0] < b.max[0] && p[1] > b.min[1] && p[1] < b.max[1] && p[2] > b.min[2] && p[2] < b.max[2];
    // o urso está ESCONDIDO de propósito? (mesma regra do analyze-path)
    const occluded = (a, b) => {
      for (let i = 1; i < 24; i++) {
        const k = i / 24;
        const p = [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k];
        for (const bx of boxes) if (inside(p, bx)) return true;
      }
      return false;
    };
    const isBear = (o) => {
      for (let n = o; n; n = n.parent) if (n === bearRoot || n === bearReflection) return true;
      return false;
    };
    document.getElementById('m-tour').click();
    state.playing = false;
    const rc = new THREE.Raycaster();
    const rows = [];
    for (const t of samples) {
      const b = plan.bear[t];
      if (!b) {
        rows.push({t, bear: null});
        continue;
      }
      state.t = t;
      window.__tick(0);
      const {camera} = window.__house;
      camera.updateMatrixWorld(true);
      const bxp = b.pos ?? b;
      const hx = b.pos ? b.pos[0] : b.x;
      const hz = b.pos ? b.pos[2] : b.z;
      // um raio só é frágil: atravessar o BATENTE da porta encosta na cabeça do
      // urso por 2 cm e o teste grita "prop bloqueando". O que importa é se a
      // cabeça APARECE, então 5 raios num círculo de 0,22 m e 3 claros bastam.
      const head = new THREE.Vector3(hx, 1.55, hz);
      const eye = camera.position.clone();
      const dist = eye.distanceTo(head);
      let clear = 0;
      const misses = [];
      for (const [ox, oy] of [[0, 0], [0.16, 0], [-0.16, 0], [0, 0.14], [0, -0.14]]) {
        const target = head.clone().add(new THREE.Vector3(ox, oy, 0));
        const dir = target.clone().sub(eye).normalize();
        rc.setFromCamera(new THREE.Vector2(0, 0), camera);
        rc.ray.origin.copy(eye);
        rc.ray.direction.copy(dir);
        rc.far = dist + 0.4;
        const hits = rc.intersectObjects(scene.children, true);
        const first = hits.find((h) => h.object.visible && h.object.type !== 'Points' && !isBear(h.object));
        const ok = !first || first.distance > dist - 0.55;
        if (ok) clear++;
        else if (first) misses.push(+first.distance.toFixed(2));
      }
      // está em quadro? (mesma conta do analyze-path: ângulo horizontal + raio do urso)
      const cam = window.__camAt(t);
      const dx = hx - cam.pos[0];
      const dz = hz - cam.pos[2];
      const dd = Math.hypot(dx, dz);
      const fx = cam.look[0] - cam.pos[0];
      const fz = cam.look[2] - cam.pos[2];
      const fl = Math.hypot(fx, fz) || 1;
      const cos = Math.min(1, Math.max(-1, (dx * fx + dz * fz) / (fl * dd || 1)));
      const HALF_FOV_H = Math.atan(Math.tan((68 * Math.PI) / 360) * (9 / 16));
      const inFrame = Math.acos(cos) + Math.atan(0.55 / Math.max(0.5, dd)) < HALF_FOV_H;
      const chest = [hx, 1.0, hz];
      rows.push({
        t,
        bear: {x: +hx.toFixed(2), z: +hz.toFixed(2)},
        dist: +dist.toFixed(2),
        clear,
        hidden: occluded([eye.x, eye.y, eye.z], chest),
        inFrame,
        blocked: clear < 3,
        near: misses.length ? Math.min(...misses) : null,
      });
    }
    return rows;
  },
  {samples, plan: {bear: Object.fromEntries(samples.map((t) => [t, bearAt(t) ?? null]))}},
);

await browser.close({silent: true});

const blocked = out.filter((r) => r.blocked && !r.hidden && r.inFrame);
const escondido = out.filter((r) => r.blocked && r.hidden);
if (escondido.length) {
  console.log(
    `  (${escondido.length} amostras bloqueadas são ENTRADA ESCONDIDA — o urso não devia aparecer ali, contam como ok)`,
  );
}
// junta em intervalos
const segs = [];
for (const r of blocked) {
  const last = segs[segs.length - 1];
  if (last && Math.abs(r.t - last.b) < 0.001 + STEP + 1e-6) {
    last.b = r.t;
    last.n++;
    last.minClear = Math.min(last.minClear, r.clear);
  } else {
    segs.push({a: r.t, b: r.t, n: 1, minClear: r.clear, near: r.near});
  }
}

if (argv.includes('--json')) {
  console.log(JSON.stringify({blocked: segs, rows: out.filter((r) => r.bear)}, null, 1));
} else {
  const visible = out.filter((r) => r.bear).length;
  console.log(`sight-line: ${visible} amostras com o urso no plano (passo ${STEP}s)`);
  if (!segs.length) {
    console.log('  ✓ nos quadros em quadro e não escondidos, nada entre a câmera e a cabeça');
  } else {
    console.log('  intervalos com prop na linha de visão:');
    for (const s of segs) {
      console.log(
        `    ${s.a.toFixed(2)}–${s.b.toFixed(2)} s (${s.n} amostras, no pior quadro só ${s.minClear}/5 raios chegam à cabeça` +
          (s.near !== null ? `, obstáculo a ${s.near.toFixed(2)} m` : '') +
          ')',
      );
    }
  }
}
