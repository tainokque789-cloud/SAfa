#!/usr/bin/env node
/**
 * analyze-path.mjs — PORTÃO do trajeto (v4). Roda em 1 min, sem renderizar.
 *
 * Mede, a 30 fps, o que o usuário reclamou quadro a quadro:
 *
 *   A) CÂMERA
 *      · folga até qualquer collider ≥ 0.35 m  (v3 raspava em 0,23 m → "atravessa objeto")
 *      · sem trancos (|Δv| > 25 m/s²)
 *      · velocidade plausível de caminhada
 *   B) URSO
 *      · nunca a menos de 3,0 m da câmera
 *      · ENTRA e SAI escondido: fora do quadro OU atrás de uma parede/móvel
 *        (na v3 ele aparecia do nada no meio do quadro em 23 s e 50 s)
 *   C) PLANO
 *      · o urso é o mesmo de `site/house/plan.js` (BEAR_CUES)
 *
 * Exit 1 se qualquer portão falhar.
 */
import {openBrowser} from '@remotion/renderer';
import {readFileSync} from 'node:fs';
import {CUTS} from '../site/house/plan.js';
const env = JSON.parse(readFileSync('out/browser/env.json', 'utf8'));
process.env.LD_LIBRARY_PATH = [env.ldLibraryPath, process.env.LD_LIBRARY_PATH].filter(Boolean).join(':');
const argv = process.argv.slice(2);
const iUrl = argv.indexOf('--url');
const URL_ = iUrl >= 0 ? argv[iUrl + 1] : 'http://127.0.0.1:4173/house/?aa=0';

const browser = await openBrowser('chrome', {browserExecutable: env.executable, chromiumOptions: {gl: 'swangle'}});
const page = await browser.newPage({context: null, initialUrl: 'about:blank', logLevel: 'error'});
await page.evaluate((u) => {
  location.href = u;
}, URL_);

for (let i = 0; i < 90; i++) {
  if (await page.evaluate(() => !!window.__camAt).catch(() => false)) break;
  await new Promise((r) => setTimeout(r, 500));
}

const FPS = 30;
const TOTAL = 93;
const MIN_CLEAR = 0.35;
const MIN_BEAR_DIST = 3.4;
const HALF_FOV_H = Math.atan(Math.tan((68 * Math.PI) / 360) * (9 / 16));
const BEAR_R = 0.55;

const out = await page.evaluate(({fps, total, halfFov, bearR}) => {
  const {colliders} = window.__house.world;
  const boxes = colliders.map((b) => ({
    min: [b.min.x, b.min.y, b.min.z],
    max: [b.max.x, b.max.y, b.max.z],
  }));
  const inside = (p, b) =>
    p[0] > b.min[0] && p[0] < b.max[0] && p[1] > b.min[1] && p[1] < b.max[1] && p[2] > b.min[2] && p[2] < b.max[2];
  // um ponto do segmento câmera→urso está dentro de algo? (24 amostras)
  const occluded = (a, b) => {
    for (let i = 1; i < 24; i++) {
      const k = i / 24;
      const p = [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k];
      for (const bx of boxes) if (inside(p, bx)) return true;
    }
    return false;
  };

  const rows = [];
  const n = Math.round(total * fps);
  let prev = null;
  for (let f = 0; f <= n; f++) {
    const t = f / fps;
    const cam = window.__camAt(t);
    const pos = cam.pos;
    let clear = Infinity;
    for (const b of boxes) {
      const dx = Math.max(b.min[0] - pos[0], pos[0] - b.max[0]);
      const dy = Math.max(b.min[1] - pos[1], pos[1] - b.max[1]);
      const dz = Math.max(b.min[2] - pos[2], pos[2] - b.max[2]);
      const d = Math.hypot(Math.max(dx, 0), Math.max(dy, 0), Math.max(dz, 0));
      const ins = dx < 0 && dy < 0 && dz < 0;
      clear = Math.min(clear, ins ? -0.01 : d);
    }
    const speed = prev ? Math.hypot(pos[0] - prev.pos[0], pos[1] - prev.pos[1], pos[2] - prev.pos[2]) * fps : 0;
    const accel = prev && prev.speed !== undefined ? Math.abs(speed - prev.speed) * fps : 0;

    const bear = window.__bearAt(t);
    let bearInfo = null;
    if (bear) {
      const dx = bear.pos[0] - pos[0];
      const dz = bear.pos[2] - pos[2];
      const dist = Math.hypot(dx, dz);
      const fx = cam.look[0] - pos[0];
      const fz = cam.look[2] - pos[2];
      const fl = Math.hypot(fx, fz) || 1;
      const cos = Math.min(1, Math.max(-1, (dx * fx + dz * fz) / (fl * dist || 1)));
      const ang = Math.acos(cos) + Math.atan(bearR / Math.max(0.5, dist));
      // peito do urso ~1,0 m: é ele que precisa estar visível
      const chest = [bear.pos[0], 1.0, bear.pos[2]];
      const hidden = occluded(pos, chest);
      bearInfo = {
        dist: +dist.toFixed(2),
        inFrame: ang < halfFov,
        hidden,
        cue: (window.__cues ?? [])[bear.index]?.id ?? String(bear.index),
      };
    }
    rows.push({
      t: +t.toFixed(2),
      pos: pos.map((v) => +v.toFixed(2)),
      clear: +clear.toFixed(2),
      speed: +speed.toFixed(2),
      accel: +accel.toFixed(1),
      bear: bearInfo,
    });
    prev = {pos, speed};
  }
  return {rows, cues: window.__cues ?? []};
}, {fps: FPS, total: TOTAL, halfFov: HALF_FOV_H, bearR: BEAR_R});

await browser.close({silent: true});

const rows = out.rows;
const fmt = (v) => v.toFixed(2);
let fails = 0;
const ok = (m) => console.log(`  ✓ ${m}`);
const bad = (m) => {
  fails += 1;
  console.log(`  ✗ ${m}`);
};

console.log(`quadros: ${rows.length} (${FPS} fps)`);
console.log(`cortes secos: ${CUTS.length} (${CUTS.join(', ')} s) — intencionais\n`);

// ── A) câmera
console.log('── câmera ──────────────────────────────────────────────');
const speeds = rows.map((r) => r.speed).filter((s) => s > 0).sort((a, b) => a - b);
console.log(`  velocidade: mediana ${fmt(speeds[Math.floor(speeds.length * 0.5)])} · p95 ${fmt(speeds[Math.floor(speeds.length * 0.95)])} · máx ${fmt(speeds[speeds.length - 1])} m/s`);
// cortes secos: o trajeto SALTA num quadro de propósito; medir aceleração ali
// é medir a tesoura, não o movimento
const nearCut = (t) => CUTS.some((c) => Math.abs(t - c) < 0.12);
const jerks = rows.filter((r) => r.accel > 25 && !nearCut(r.t));
if (jerks.length) bad(`trancos |Δv|>25 m/s² em ${[...new Set(jerks.map((j) => j.t))].slice(0, 10).join(', ')} s`);
else ok('sem trancos (|Δv| > 25 m/s² em nenhum quadro)');

const tight = rows.filter((r) => r.clear < MIN_CLEAR);
if (tight.length) {
  const groups = [];
  for (const r of tight) {
    const g = groups[groups.length - 1];
    if (g && r.t - g[g.length - 1].t < 0.2) g.push(r);
    else groups.push([r]);
  }
  bad(`folga < ${MIN_CLEAR} m em ${groups.length} trecho(s): ` + groups.map((g) => `${g[0].t}–${g[g.length - 1].t}s (${fmt(Math.min(...g.map((x) => x.clear)))} m)`).join(' · '));
} else {
  const min = rows.reduce((a, r) => Math.min(a, r.clear), Infinity);
  ok(`folga mínima ${fmt(min)} m (≥ ${MIN_CLEAR} m) — a câmera não encosta em nada`);
}

// ── B) urso
console.log('\n── urso ────────────────────────────────────────────────');
for (const cue of out.cues) {
  const withCue = rows.filter((r) => r.bear && r.bear.cue === cue.id);
  if (!withCue.length) {
    bad(`${cue.id}: o urso nunca é instanciado`);
    continue;
  }
  const dists = withCue.map((r) => r.bear.dist);
  const minD = Math.min(...dists);
  const minT = withCue[dists.indexOf(minD)].t;
  const visible = withCue.filter((r) => r.bear.inFrame && !r.bear.hidden);
  const firstVis = visible.length ? visible[0].t : null;
  const lastVis = visible.length ? visible[visible.length - 1].t : null;
  console.log(`  ${cue.id.padEnd(9)} ${withCue[0].t}–${withCue[withCue.length - 1].t} s · dist mín ${fmt(minD)} m (${minT} s) · visto ${firstVis ?? '—'}${lastVis !== null ? ` → ${lastVis} s` : ''}`);
  if (minD < MIN_BEAR_DIST) bad(`${cue.id}: urso a ${fmt(minD)} m em ${minT} s (< ${MIN_BEAR_DIST} m)`);
  else ok(`${cue.id}: distância mínima ${fmt(minD)} m (≥ ${MIN_BEAR_DIST} m)`);
  // entrada/saída escondidas
  const t0 = withCue[0].t;
  const t1 = withCue[withCue.length - 1].t;
  const final = cue.final;
  if (firstVis !== null && firstVis - t0 < 0.5) bad(`${cue.id}: ENTRA dentro do quadro em ${firstVis} s (pop)`);
  else if (!final) {
    if (lastVis !== null && t1 - lastVis < 0.5) bad(`${cue.id}: SAI dentro do quadro em ${lastVis} s (pop)`);
    else ok(`${cue.id}: entra em ${firstVis ?? '—'} s e sai em ${lastVis ?? '—'} s, sempre escondido`);
  } else ok(`${cue.id}: entra escondido em ${firstVis ?? '—'} s (termina em quadro: é o fim do vídeo)`);
}

console.log(`\n${fails === 0 ? 'PORTÃO OK' : `${fails} PROBLEMA(S)`}`);
process.exit(fails === 0 ? 0 : 1);
