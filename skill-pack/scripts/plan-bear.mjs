#!/usr/bin/env node
/**
 * plan-bear.mjs — o plano do vídeo medido ANTES de renderizar.
 *
 * Lê `site/house/plan.js` (puro, sem THREE) e, a 30 fps, imprime para cada cue
 * do urso: distância à câmera, ângulo fora do eixo da lente e onde ele entra/sai
 * do quadro. É o mesmo teste do portão `analyze-path.mjs`, mas roda em 1 s e sem
 * navegador — serve para ajustar o trajeto ANTES dos 60 minutos de render.
 *
 * Uso:  node scripts/plan-bear.mjs
 * Saída: exit 0 se tudo passar, exit 1 com a lista de violações.
 */
import {PATH, BEAR_CUES, TOTAL, HALF_FOV_H, cameraAt, bearAngle, CUTS} from '../site/house/plan.js';

const DEG = (r) => (r * 180) / Math.PI;
const MIN_DIST = 3.4; // a regra do usuário é 3,0 m; 0,4 m de margem para o corpo do urso
const FPS = 30;
const BEAR_R = 0.55; // raio do corpo: o urso é "visível" antes do centro entrar

let fails = 0;
const fail = (msg) => {
  fails += 1;
  console.log(`  ✗ ${msg}`);
};

console.log('── câmera ───────────────────────────────────────────────');
// 1. zoom sem motivo: variação de campo = só a de posição (fov é fixo) →
//    aqui checamos trancos de direção (giro brusco) e velocidade
let prev = null;
let maxTurn = 0;
let turnAt = 0;
const rates = [];
for (let t = 0; t <= TOTAL + 1e-9; t += 1 / FPS) {
  const cam = cameraAt(t);
  const fx = cam.look[0] - cam.pos[0];
  const fz = cam.look[2] - cam.pos[2];
  const yaw = Math.atan2(fx, fz);
  if (prev && !CUTS.some((c) => Math.abs(t - c) < 0.12)) {
    // cortes secos: a tesoura muda o olhar 180° num quadro de propósito
    let dy = Math.abs(yaw - prev);
    if (dy > Math.PI) dy = 2 * Math.PI - dy;
    const rate = dy * FPS;
    rates.push(rate);
    if (rate > maxTurn) {
      maxTurn = rate;
      turnAt = t;
    }
  }
  prev = yaw;
}
rates.sort((a, b) => a - b);
const p99 = rates[Math.floor(rates.length * 0.99)] ?? 0;
console.log(`  giro: máx ${DEG(maxTurn).toFixed(1)}°/s em ${turnAt.toFixed(2)} s · p99 ${DEG(p99).toFixed(1)}°/s`);
console.log(`  cortes secos: ${CUTS.join(', ')} s (intencionais, fora da conta)`);
// Um giro de cabeça rápido passa de 100°/s e é legítimo. Acima de 150°/s não é
// giro: é CHICOTE (o alvo do olhar passando pelo eixo da lente). Foi isso que a
// v3 tinha em 45,2 s (587°/s) e 83,3 s (317°/s).
if (maxTurn > (150 * Math.PI) / 180) fail(`chicote de câmera: ${DEG(maxTurn).toFixed(0)}°/s em ${turnAt.toFixed(2)} s`);

console.log('── urso ─────────────────────────────────────────────────');
for (const cue of BEAR_CUES) {
  const t0 = cue.nodes[0].t;
  const t1 = cue.nodes[cue.nodes.length - 1].t;
  let minD = Infinity;
  let minT = 0;
  let maxAng = 0;
  const inside = [];
  for (let t = t0; t <= t1 + 1e-9; t += 1 / FPS) {
    const r = bearAngle(t);
    if (!r) continue;
    if (r.dist < minD) {
      minD = r.dist;
      minT = t;
    }
    const ang = r.angle + Math.atan(BEAR_R / r.dist); // borda do corpo
    maxAng = Math.max(maxAng, ang);
    if (ang < HALF_FOV_H) inside.push(t);
  }
  const firstIn = inside.length ? inside[0] : null;
  const lastIn = inside.length ? inside[inside.length - 1] : null;
  console.log(
    `  ${cue.id.padEnd(9)} ${t0.toFixed(1)}–${t1.toFixed(1)} s · dist mín ${minD.toFixed(2)} m (${minT.toFixed(2)} s)` +
      ` · no quadro ${firstIn === null ? '—' : `${firstIn.toFixed(2)} s → ${lastIn.toFixed(2)} s`}`,
  );
  if (minD < MIN_DIST) fail(`${cue.id}: urso a ${minD.toFixed(2)} m em ${minT.toFixed(2)} s (< ${MIN_DIST} m)`);
  // entrada/saída têm de estar escondidas: fora do quadro ou atrás de parede
  const enterVis = firstIn !== null && firstIn - t0 < 0.5 && !cue.occluded;
  const exitVis = lastIn !== null && t1 - lastIn < 0.5 && !cue.final;
  if (enterVis) fail(`${cue.id}: ENTRA dentro do quadro em ${firstIn.toFixed(2)} s (pop)`);
  if (cue.occluded) console.log(`     (entrada/saída por OCLUSÃO: confirmar com analyze-path.mjs)`);
  if (exitVis) fail(`${cue.id}: SAI dentro do quadro em ${lastIn.toFixed(2)} s (pop)`);
}

console.log(`\n${fails === 0 ? 'PLANO OK' : `${fails} problema(s) no plano`}`);
process.exit(fails === 0 ? 0 : 1);
