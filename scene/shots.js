// shots.js — shot list 0–10 s: câmera, ação, portal, AC e legendas.
// Tudo é função determinística de t (segundos), sem estado acumulado.
import * as THREE from 'three';
import { LAYOUT } from './world.js';
import { EXPRESSIONS, mixExpr } from './character.js';
import { clamp, lerp, smoothstep, easeInOut, easeOut, easeIn, noise1, DEG, ramp } from './util.js';

export const FPS = 24;
export const DURATION = 10.0;
export const IMPACT_T = 6.2;      // AC bate no chão
export const RELEASE_T = 1.95;    // AC se solta da janela
export const CUT_T = 9.25;        // corte seco para o escuro

export const CAPTIONS = [
  { t0: 0.15, t1: 1.96, text: 'O portal abriu!' },
  { t0: 2.15, t1: 4.92, text: 'Sem aviso' },
  { t0: 5.12, t1: 7.9, text: 'Quase pegou' },
  { t0: 8.1, t1: 9.9, text: 'Olha o rastro' },
];

export const SHOTS = [
  { i: 1, t0: 0.0, t1: 2.0, name: 'close rosto', dist: 1.2, move: 'dolly-in' },
  { i: 2, t0: 2.0, t1: 5.0, name: 'plano médio queda', dist: 2.4, move: 'orbit 30°' },
  { i: 3, t0: 5.0, t1: 8.0, name: 'plano aberto desvio', dist: 4.0, move: 'pan lateral' },
  { i: 4, t0: 8.0, t1: 10.0, name: 'colapso + escuro', dist: 2.4, move: 'estático' },
];

export function shotAt(t) {
  for (const s of SHOTS) if (t >= s.t0 && t < s.t1) return s;
  return SHOTS[SHOTS.length - 1];
}

const V = (x, y, z) => new THREE.Vector3(x, y, z);

/* ---------------- estados de objeto ---------------- */

/** Queda do ar-condicionado (estilizada: 4,25 s de queda, corte de tempo real) */
export function acState(t) {
  const p = clamp((t - RELEASE_T) / (IMPACT_T - RELEASE_T));
  const ease = Math.pow(p, 2.05);
  let y = lerp(LAYOUT.acStart.y, LAYOUT.acLand.y + 0.23, ease);
  let x = lerp(LAYOUT.acStart.x, LAYOUT.acLand.x, clamp(p * 1.15)) + Math.sin(p * 18) * 0.02 * (1 - p);
  let z = lerp(LAYOUT.acStart.z, LAYOUT.acLand.z, clamp(p * 1.1));
  let rotZ = -0.25 - p * 1.15 + Math.sin(p * 30) * 0.05 * (1 - p);
  let rotX = p * 0.55 + Math.sin(p * 22) * 0.06 * (1 - p);
  let rotY = p * 2.4;

  if (t >= IMPACT_T) {
    const dt = t - IMPACT_T;
    // quique curto + assentamento
    const b = dt < 0.46 ? Math.sin((dt / 0.46) * Math.PI) * 0.34 : 0;
    const after = Math.max(0, dt - 0.46);
    const settle = Math.exp(-after * 5) * Math.sin(after * 26) * 0.03;
    y = LAYOUT.acLand.y + 0.23 - 0.0 + b + settle * 0.4;
    y = Math.max(LAYOUT.acLand.y + 0.2, y);
    x = LAYOUT.acLand.x + 0.05 * clamp(dt / 0.3) + (dt > 0.46 ? Math.sin(dt * 9) * 0.02 * Math.exp(-dt * 4) : 0);
    z = LAYOUT.acLand.z + 0.16 * clamp(dt / 0.25);
    rotZ = lerp(-1.4, -0.12, clamp(dt / 0.5));
    rotX = lerp(0.55, 0.92, clamp(dt / 0.5));
    rotY = 2.4 + dt * 0.35 * Math.exp(-dt * 3);
  }
  return { x, y, z, rotX, rotY, rotZ, p, falling: t >= RELEASE_T && t < IMPACT_T };
}

/** Portal: abertura, pulso e colapso final */
export function portalState(t) {
  // abertura rápida no começo (o portal "acabou de abrir")
  const openIn = smoothstep(0.0, 0.55, t + 0.25);
  const collapse = clamp((t - 8.0) / 1.28); // 8.00 → 9.28
  const contraction = easeIn(collapse);
  const alive = t < CUT_T ? 1 : 0;

  // no colapso: contrai, acelera e dá um estouro de luz imediatamente antes do corte
  const flash = t > 9.02 && t < CUT_T ? Math.pow((t - 9.02) / 0.23, 2) : 0;
  const scale = alive * openIn * lerp(1, 0.04, contraction);
  const intensity = (1 - contraction) * (0.9 + 0.1 * Math.sin(t * 9)) + flash * 0.8;
  const lightI = alive * (1 - contraction) * (20 + Math.sin(t * 3.1) * 5 + Math.sin(t * 7.7) * 2) + flash * 30;
  const spin = 1 + contraction * 6;

  return { openIn, collapse, contraction, flash, scale, intensity, lightI, alive, spin, closed: t >= CUT_T };
}

/* ---------------- câmera por plano ---------------- */

const camPos = new THREE.Vector3();
const camTgt = new THREE.Vector3();

export function cameraFor(t, shot, out = { pos: camPos, tgt: camTgt }) {
  const head1 = V(LAYOUT.stick1.x, 1.06, LAYOUT.stick1.z);
  if (t < 2.0) {
    // PLANO 1 — close 1,2 m no rosto, dolly-in lento
    const lt = t / 2.0;
    const d = lerp(1.28, 1.16, easeOut(lt));
    const dir = V(0.44, -0.075, 0.89).normalize();
    out.pos.copy(head1).addScaledVector(dir, d);
    out.pos.y = lerp(1.03, 1.07, easeInOut(lt));
    out.tgt.copy(head1).add(V(0.01, 0.01 + 0.02 * Math.sin(lt * 3), 0));
    // respiração de câmera
    out.pos.x += noise1(t * 1.7, 3) * 0.006;
    out.pos.y += noise1(t * 1.3, 9) * 0.005;
    out.fov = 54.4;
  } else if (t < 5.0) {
    // PLANO 2 — plano médio, orbit 30° em volta da queda
    // câmera acompanha a queda em tilt (como um operador), orbitando 30° em torno da linha
    const lt = clamp((t - 2.0) / 3.0);
    const ac = acState(t);
    // orbit 30° em torno da linha de queda, visto de fora (fachada em perspectiva)
    const ang = lerp(DEG(-2), DEG(28), easeInOut(lt));
    const radius = 4.6;
    const cx = 0.55, cz = -4.0;
    const px = cx + Math.sin(ang) * radius;
    const pz = cz + Math.cos(ang) * radius;
    out.pos.set(px, lerp(1.45, 1.05, easeInOut(lt)), pz);
    // alvo acompanha a queda e abre para o chão/personagens no fim do plano
    const ty = clamp(ac.y - 0.5, 1.85, 4.25);
    out.tgt.set(lerp(ac.x, cx, 0.22), ty, lerp(ac.z, cz, 0.18));
    out.pos.x += noise1(t * 2.1, 5) * 0.008;
    out.pos.y += noise1(t * 1.9, 11) * 0.006;
    out.fov = 54.4;
  } else if (t < 8.0) {
    // PLANO 3 — plano aberto 4 m, pan lateral rápido
    const lt = clamp((t - 5.0) / 3.0);
    const px = lerp(3.55, 0.35, lt);
    out.pos.set(px, 0.96 + lt * 0.05, 1.42);
    // alvo acompanha a ação: desvio do stickman 1 → ponto do impacto
    const dodgeX = lerp(LAYOUT.stick1.x, -0.52, smoothstep(0.15, 0.55, lt));
    out.tgt.set(lerp(dodgeX, LAYOUT.acLand.x, smoothstep(0.42, 0.72, lt)), lerp(0.98, 0.55, smoothstep(0.42, 0.7, lt)), -2.6);
    out.pos.x += noise1(t * 2.6, 7) * 0.01;
    out.pos.y += noise1(t * 2.2, 13) * 0.007;
    out.fov = 54.4;
  } else if (t < CUT_T) {
    // PLANO 4a — estático, médio: portal colapsa
    out.pos.set(1.42, 1.38, -0.30);
    out.tgt.set(-0.55, 1.16, -3.35);
    out.fov = 54.4;
  } else {
    // PLANO 4b — corte seco para o escuro, estático, ele olha para a câmera
    out.pos.set(-2.35, 1.12, -0.95);
    out.tgt.set(-0.62, 1.04, LAYOUT.stick1.z);
    out.fov = 54.4;
  }
  return out;
}

/* ---------------- poses ---------------- */

const IDLE_ARM = { x: 0.06, z: -0.13 }; // z<0 = braço esquerdo para fora

/** Stickman 1: choque (plano 1) → desvio (plano 3) → olhar (plano 4) */
export function poseStick1(t) {
  const breathe = Math.sin(t * 2.1) * 0.012;
  const s = {
    pos: { x: LAYOUT.stick1.x, y: 0, z: LAYOUT.stick1.z },
    yaw: DEG(-6),
    hipDrop: 0.012 + breathe * 0.3,
    lean: { x: -0.03 + breathe, z: 0.0 },
    chestRot: { x: 0.02, y: 0, z: 0 },
    headRot: { x: -0.30, y: 0.10, z: 0.02 },
    armL: { x: IDLE_ARM.x - 0.05, y: 0, z: IDLE_ARM.z - 0.06, fore: { x: -0.22 } },
    armR: { x: IDLE_ARM.x - 0.02, y: 0, z: -IDLE_ARM.z + 0.05, fore: { x: -0.18 } },
    legL: { x: 0.06, z: -0.03, knee: 0.05 },
    legR: { x: -0.05, z: 0.03, knee: 0.04 },
    express: { ...EXPRESSIONS.choque },
  };

  if (t < 2.0) {
    // olha para cima e reage ao portal (choque crescendo)
    const rise = smoothstep(0.10, 0.85, t);
    s.headRot.x = lerp(-0.10, -0.34, rise);
    s.headRot.y = lerp(0.05, 0.16, rise);
    s.express = mixExpr(EXPRESSIONS.neutro, EXPRESSIONS.choque, rise);
    s.express.eyeOpen = lerp(0.8, 1.0, rise);
    s.armL.z -= 0.30 * rise;
    s.armR.z += 0.34 * rise;
    s.armL.x += 0.10 * rise;
    s.armR.x += 0.13 * rise;
    s.lean.x -= 0.05 * rise;
    s.hipDrop += 0.01 * rise;
  } else if (t < 5.0) {
    // observa a queda, tensão subindo
    const w = smoothstep(2.1, 3.2, t);
    s.headRot.x = lerp(-0.12, -0.5, w);
    s.headRot.y = lerp(0.2, 0.42, w);
    s.express = mixExpr(EXPRESSIONS.choque, EXPRESSIONS.tensao, w);
    s.express.eyeOpen = lerp(0.98, 0.7, w);
    s.armL = { x: -0.18, y: 0, z: -0.40, fore: { x: -0.32 } };
    s.armR = { x: -0.15, y: 0, z: 0.36, fore: { x: -0.30 } };
    s.hipDrop = 0.03;
    s.legL = { x: 0.1, z: -0.04, knee: 0.12 };
    s.legR = { x: -0.08, z: 0.03, knee: 0.1 };
  } else if (t < 8.0) {
    // desvio rápido para a esquerda + recuo após o impacto
    const dodge = smoothstep(5.15, 5.75, t);
    const flinch = smoothstep(IMPACT_T - 0.02, IMPACT_T + 0.25, t);
    const relax = smoothstep(7.1, 7.9, t);
    s.pos.x = lerp(LAYOUT.stick1.x, -0.55, easeInOut(dodge));
    s.pos.z = LAYOUT.stick1.z + lerp(0, 0.22, dodge) - 0.1 * flinch;
    s.yaw = lerp(DEG(-6), DEG(16), dodge);
    s.lean = { x: -0.05 - 0.12 * flinch, z: -0.20 * dodge + 0.1 * flinch };
    s.hipDrop = lerp(0.03, 0.085, dodge) + 0.03 * flinch - 0.02 * relax;
    s.headRot = { x: lerp(-0.35, 0.05, flinch), y: lerp(0.3, -0.35, dodge), z: 0.08 * dodge };
    s.express = mixExpr(EXPRESSIONS.tensao, EXPRESSIONS.susto, flinch);
    s.express = mixExpr(s.express, EXPRESSIONS.alivio, relax * 0.85);
    s.armL = { x: lerp(-0.30, -0.95, dodge) + 0.25 * flinch, y: 0, z: lerp(-0.42, -1.05, dodge), fore: { x: lerp(-0.55, -1.35, dodge) } };
    s.armR = { x: lerp(-0.22, -0.55, dodge), y: 0, z: lerp(0.38, 0.95, dodge), fore: { x: lerp(-0.45, -0.85, dodge) } };
    s.legL = { x: lerp(0.1, 0.34, dodge), z: lerp(-0.04, -0.30, dodge), knee: lerp(0.12, 0.46, dodge) };
    s.legR = { x: lerp(-0.08, -0.22, dodge), z: lerp(0.03, 0.16, dodge), knee: lerp(0.1, 0.22, dodge) };
  } else if (t < CUT_T) {
    // PLANO 4a: recupera o equilíbrio e assiste ao portal fechar
    const k = smoothstep(8.0, 8.9, t);
    s.pos.x = lerp(-0.55, -0.62, k);
    s.pos.z = LAYOUT.stick1.z;
    s.yaw = lerp(DEG(16), DEG(34), k);
    s.hipDrop = lerp(0.085, 0.02, k);
    s.lean = { x: lerp(-0.17, -0.02, k), z: lerp(-0.1, 0.02, k) };
    s.headRot = { x: lerp(0.05, -0.22, k), y: lerp(-0.35, 0.35, k), z: 0 };
    s.express = mixExpr(EXPRESSIONS.alivio, EXPRESSIONS.olhar, k);
    s.express.eyeOpen = lerp(0.55, 0.86, k);
    s.armL = { x: lerp(-0.6, 0.05, k), z: lerp(-1.05, -0.19, k), fore: { x: lerp(-1.35, -0.25, k) } };
    s.armR = { x: lerp(-0.5, 0.06, k), z: lerp(0.95, 0.18, k), fore: { x: lerp(-0.85, -0.2, k) } };
    s.legL = { x: lerp(0.3, 0.05, k), z: lerp(-0.3, -0.03, k), knee: lerp(0.46, 0.05, k) };
    s.legR = { x: lerp(-0.2, -0.04, k), z: lerp(0.16, 0.02, k), knee: lerp(0.22, 0.05, k) };
  } else {
    // PLANO 4b: escuro, vira o rosto para a câmera — "Olha o rastro"
    const k = smoothstep(CUT_T, CUT_T + 0.45, t);
    const micro = Math.sin((t - CUT_T) * 2.4);
    s.pos.x = -0.62;
    s.pos.z = LAYOUT.stick1.z;
    s.yaw = lerp(DEG(34), DEG(-43), k);
    s.hipDrop = 0.02 + micro * 0.004;
    s.lean = { x: -0.02, z: 0.02 };
    s.headRot = { x: lerp(-0.22, 0.02, k), y: lerp(0.35, 0.06, k), z: 0.03 };
    s.express = mixExpr(EXPRESSIONS.olhar, EXPRESSIONS.tensao, 0.45 * (1 - k));
    s.express.eyeOpen = lerp(0.9, 1.0, k);
    s.express.mouthCurve = lerp(0.3, 0.62, k);
    s.express.browRaise = lerp(0.2, 0.45, k);
    s.armL = { x: 0.04, z: -0.18, fore: { x: -0.2 } };
    s.armR = { x: 0.05, z: 0.16, fore: { x: -0.22 } };
    s.legL = { x: 0.05, knee: 0.05 };
    s.legR = { x: -0.04, knee: 0.04 };
  }

  // piscada ocasional (determinística)
  const blinkPhase = (t * 0.9 + 0.35) % 3.1;
  s.express.blink = blinkPhase < 0.075;

  return s;
}

/** Stickman 2: olha para cima e recua */
export function poseStick2(t) {
  const breathe = Math.sin(t * 1.9 + 1.2) * 0.01;
  const s = {
    pos: { x: LAYOUT.stick2.x, y: 0, z: LAYOUT.stick2.z },
    yaw: DEG(-16),
    hipDrop: 0.012,
    lean: { x: -0.02 + breathe, z: 0 },
    headRot: { x: -0.08, y: 0.1, z: 0 },
    armL: { x: 0.05, z: -0.14, fore: { x: -0.2 } },
    armR: { x: 0.05, z: 0.14, fore: { x: -0.2 } },
    legL: { x: 0.05, knee: 0.05 },
    legR: { x: -0.05, knee: 0.05 },
    express: { ...EXPRESSIONS.neutro },
  };

  if (t >= 2.0 && t < 5.0) {
    const look = smoothstep(2.05, 2.5, t);
    const recoil = smoothstep(2.6, 4.3, t);
    s.headRot = { x: lerp(-0.08, -0.72, look) + recoil * 0.35, y: lerp(0.1, 0.42, look), z: 0 };
    s.pos.z = LAYOUT.stick2.z + recoil * 0.95;
    s.pos.x = LAYOUT.stick2.x + recoil * 0.42;
    s.yaw = lerp(DEG(-16), DEG(-32), recoil);
    s.lean = { x: 0.16 * recoil, z: 0.06 * recoil };
    s.hipDrop = 0.012 + recoil * 0.075;
    s.express = mixExpr(EXPRESSIONS.susto, EXPRESSIONS.tensao, recoil * 0.6);
    s.express.eyeOpen = lerp(0.95, 0.72, recoil);
    s.armL = { x: lerp(0.1, -1.0, recoil), z: lerp(-0.2, -0.85, recoil), fore: { x: lerp(-0.25, -1.25, recoil) } };
    s.armR = { x: lerp(0.1, -0.85, recoil), z: lerp(0.2, 0.72, recoil), fore: { x: lerp(-0.25, -1.0, recoil) } };
    s.legL = { x: lerp(0.05, 0.42, recoil), knee: lerp(0.05, 0.5, recoil) };
    s.legR = { x: lerp(-0.05, -0.3, recoil), knee: lerp(0.05, 0.3, recoil) };
  } else if (t >= 5.0) {
    // continua recuando / recompõe, ainda olhando para cima
    const k = smoothstep(5.0, 6.0, t);
    const up = smoothstep(6.2, 6.8, t);
    s.pos.z = lerp(LAYOUT.stick2.z + 0.95, LAYOUT.stick2.z + 1.25, k);
    s.pos.x = lerp(LAYOUT.stick2.x + 0.42, LAYOUT.stick2.x + 0.62, k);
    s.yaw = DEG(-40);
    s.headRot = { x: lerp(-0.4, -0.55, up), y: -0.3, z: 0 };
    s.lean = { x: 0.05, z: 0.03 };
    s.hipDrop = 0.05;
    s.express = mixExpr(EXPRESSIONS.susto, EXPRESSIONS.choque, up);
    s.armL = { x: -0.7, z: -0.7, fore: { x: -0.9 } };
    s.armR = { x: -0.55, z: 0.62, fore: { x: -0.8 } };
    s.legL = { x: 0.3, knee: 0.3 };
    s.legR = { x: -0.2, knee: 0.2 };
  }
  const blinkPhase = (t * 0.8 + 1.9) % 2.7;
  s.express.blink = blinkPhase < 0.07;
  return s;
}
