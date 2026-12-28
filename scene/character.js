// character.js — stickman 3D articulado: tubos finos, juntas esféricas cianas,
// cabeça oval grande com rosto expressivo (olhos, pupilas, sobrancelhas, boca).
import * as THREE from 'three';
import { lerp, clamp, DEG } from './util.js';

export const SKIN = 0xe8edf7;
export const JOINT = 0x00e5ff;
export const BAND = 0xff3b5c;
export const DARK = 0x141a2c;

const MAT = {
  skin: () =>
    new THREE.MeshStandardMaterial({ color: SKIN, roughness: 0.35, metalness: 0.15, envMapIntensity: 0.9 }),
  joint: () =>
    new THREE.MeshStandardMaterial({
      color: JOINT, roughness: 0.3, metalness: 0.2, emissive: JOINT, emissiveIntensity: 0.42, envMapIntensity: 1.1,
    }),
  band: () =>
    new THREE.MeshStandardMaterial({ color: BAND, roughness: 0.4, metalness: 0.1, emissive: BAND, emissiveIntensity: 0.22 }),
  white: () => new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.22, metalness: 0.0, emissive: 0xbfd6ff, emissiveIntensity: 0.08 }),
  dark: () => new THREE.MeshStandardMaterial({ color: DARK, roughness: 0.5, metalness: 0.05 }),
  pupil: () => new THREE.MeshStandardMaterial({ color: 0x0a0d16, roughness: 0.18, metalness: 0.35 }),
};

function joint(r = 0.038, geoCache = null) {
  const m = new THREE.Mesh(geoCache || new THREE.SphereGeometry(r, 18, 12), MAT.joint());
  m.castShadow = true;
  return m;
}

/** Segmento: cilindro de `len` que sai de y=0 para y=-len (o grupo gira na junta).
 *  up=true → cresce para +Y (tronco, pescoço). */
function segment(len, radius, mat, radial = 12, up = false) {
  const g = new THREE.Group();
  const geo = new THREE.CylinderGeometry(radius, up ? radius * 0.92 : radius, len, radial, 1, false);
  const m = new THREE.Mesh(geo, mat);
  m.position.y = up ? len / 2 : -len / 2;
  m.castShadow = true;
  m.receiveShadow = true;
  g.add(m);
  return g;
}

/** Mão de 3 dedos */
function hand(scale = 1) {
  const g = new THREE.Group();
  const skin = MAT.skin();
  const palm = new THREE.Mesh(new THREE.SphereGeometry(0.026 * scale, 12, 8), skin);
  palm.scale.set(1, 1.25, 0.7);
  palm.castShadow = true;
  g.add(palm);
  for (let i = 0; i < 3; i++) {
    const f = new THREE.Mesh(new THREE.CylinderGeometry(0.0075 * scale, 0.0055 * scale, 0.042 * scale, 6), skin);
    const a = (i - 1) * 0.42;
    f.position.set(Math.sin(a) * 0.016 * scale, -0.036 * scale, Math.cos(a) * 0.008 * scale);
    f.rotation.z = -a * 0.8;
    f.rotation.x = 0.12;
    f.castShadow = true;
    g.add(f);
  }
  return g;
}

function foot() {
  const g = new THREE.Group();
  const m = new THREE.Mesh(new THREE.BoxGeometry(0.062, 0.028, 0.135), MAT.skin());
  m.position.set(0, -0.014, 0.032);
  m.castShadow = true;
  m.receiveShadow = true;
  g.add(m);
  const heel = new THREE.Mesh(new THREE.SphereGeometry(0.028, 10, 8), MAT.skin());
  heel.position.set(0, -0.014, -0.026);
  heel.scale.set(1, 0.8, 0.9);
  g.add(heel);
  return g;
}

/**
 * Monta um stickman. Altura total ≈ 1,20 m, cabeça ≈ 1/4 da altura.
 * Convenção: personagem olha para +Z; rotação X positiva inclina o membro para trás.
 */
export function createStickman({ height = 1.0, name = 'stickman' } = {}) {
  const S = height; // escala global
  const P = {
    hipY: 0.60,
    torso: 0.26,
    neck: 0.055,
    headR: 0.128, // raio base; altura da cabeça = 0.30
    shoulderX: 0.104,
    upperArm: 0.215,
    foreArm: 0.195,
    thigh: 0.30,
    shin: 0.275,
    ankleY: 0.048,
  };

  const root = new THREE.Group();
  root.name = name;
  const body = new THREE.Group(); // permite agachar sem mexer no root
  root.add(body);

  const hips = new THREE.Group();
  hips.position.y = P.hipY;
  body.add(hips);

  const pelvisMesh = new THREE.Mesh(new THREE.SphereGeometry(0.044, 16, 12), MAT.skin());
  pelvisMesh.scale.set(1, 0.82, 0.78);
  pelvisMesh.castShadow = true;
  hips.add(pelvisMesh);

  // spine → chest
  const spine = new THREE.Group();
  hips.add(spine);
  const spineSeg = segment(P.torso, 0.026, MAT.skin(), 12, true);
  // tronco achatado em Z (fino, sem volume de manequim)
  spineSeg.children[0].scale.z = 0.72;
  spine.add(spineSeg);

  const chest = new THREE.Group();
  chest.position.y = P.torso;
  spine.add(chest);
  const chestMesh = new THREE.Mesh(new THREE.SphereGeometry(0.048, 16, 12), MAT.skin());
  chestMesh.scale.set(1.05, 0.8, 0.7);
  chestMesh.castShadow = true;
  chest.add(chestMesh);

  // faixa no peito (#FF3B5C)
  const band = new THREE.Mesh(new THREE.TorusGeometry(0.045, 0.0092, 8, 26), MAT.band());
  band.rotation.x = Math.PI / 2;
  band.position.y = P.torso * 0.28;
  band.scale.set(1.02, 0.74, 1.0);
  chest.add(band);

  // pescoço + cabeça
  const neck = new THREE.Group();
  neck.position.y = P.torso * 0.16;
  chest.add(neck);
  const neckJoint = joint(0.026);
  neckJoint.position.y = 0.0;
  neck.add(neckJoint);
  neck.add(segment(P.neck, 0.021, MAT.skin(), 12, true));

  const head = new THREE.Group();
  head.position.y = P.neck + 0.012;
  neck.add(head);

  const headMesh = new THREE.Mesh(new THREE.SphereGeometry(P.headR, 28, 22), MAT.skin());
  headMesh.scale.set(1.0, 1.17, 0.96);
  headMesh.position.y = P.headR * 1.12;
  headMesh.castShadow = true;
  headMesh.receiveShadow = true;
  head.add(headMesh);

  // olhos
  const eyeY = P.headR * 1.19;
  const eyeX = P.headR * 0.36;
  const eyeZ = P.headR * 0.80;
  const eyes = { l: {}, r: {} };
  for (const side of ['l', 'r']) {
    const sx = side === 'l' ? -1 : 1;
    const g = new THREE.Group();
    g.position.set(sx * eyeX, eyeY, eyeZ);
    head.add(g);
    const white = new THREE.Mesh(new THREE.SphereGeometry(0.0355, 18, 14), MAT.white());
    white.scale.set(1.02, 1.08, 0.46);
    g.add(white);
    const pupilG = new THREE.Group();
    pupilG.position.z = 0.0152;
    g.add(pupilG);
    const pupil = new THREE.Mesh(new THREE.SphereGeometry(0.0168, 14, 12), MAT.pupil());
    pupil.scale.set(1, 1, 0.5);
    pupilG.add(pupil);
    const glint = new THREE.Mesh(new THREE.SphereGeometry(0.0048, 8, 6), MAT.white());
    glint.position.set(sx * 0.005, 0.005, 0.007);
    pupilG.add(glint);
    eyes[side] = { group: g, white, pupilG, pupil, glint };
  }

  // sobrancelhas
  const brows = {};
  for (const side of ['l', 'r']) {
    const sx = side === 'l' ? -1 : 1;
    const b = new THREE.Mesh(new THREE.BoxGeometry(0.048, 0.0075, 0.009), MAT.dark());
    b.position.set(sx * eyeX, eyeY + 0.042, eyeZ * 0.99);
    head.add(b);
    brows[side] = b;
  }

  // boca: arco (curva) + variante aberta
  const mouth = new THREE.Group();
  mouth.position.set(0, eyeY - 0.065, P.headR * 0.84);
  head.add(mouth);
  const mouthArc = new THREE.Mesh(new THREE.TorusGeometry(0.038, 0.0062, 8, 22, Math.PI * 0.9), MAT.dark());
  mouthArc.rotation.z = Math.PI * 0.5 + Math.PI * 0.46; // abre para cima (sorriso base)
  mouth.add(mouthArc);
  const mouthOpen = new THREE.Mesh(new THREE.SphereGeometry(0.034, 16, 12), MAT.dark());
  mouthOpen.scale.set(1, 0.62, 0.34);
  mouthOpen.visible = false;
  mouth.add(mouthOpen);

  // braços
  const arms = {};
  for (const side of ['l', 'r']) {
    const sx = side === 'l' ? -1 : 1;
    const shoulder = new THREE.Group();
    shoulder.position.set(sx * P.shoulderX, P.torso * 0.86, 0);
    chest.add(shoulder);
    shoulder.add(joint(0.037));
    const upper = segment(P.upperArm, 0.0235, MAT.skin());
    shoulder.add(upper);
    const elbow = new THREE.Group();
    elbow.position.y = -P.upperArm;
    upper.add(elbow);
    elbow.add(joint(0.033));
    const fore = segment(P.foreArm, 0.0215, MAT.skin());
    elbow.add(fore);
    const wrist = new THREE.Group();
    wrist.position.y = -P.foreArm;
    fore.add(wrist);
    const h = hand(1);
    wrist.add(h);
    arms[side] = { shoulder, upper, elbow, fore, wrist, handMesh: h };
  }

  // pernas
  const legs = {};
  for (const side of ['l', 'r']) {
    const sx = side === 'l' ? -1 : 1;
    const hip = new THREE.Group();
    hip.position.set(sx * 0.062, -0.02, 0);
    hips.add(hip);
    hip.add(joint(0.039));
    const thigh = segment(P.thigh, 0.0255, MAT.skin());
    hip.add(thigh);
    const knee = new THREE.Group();
    knee.position.y = -P.thigh;
    thigh.add(knee);
    knee.add(joint(0.034));
    const shin = segment(P.shin, 0.0225, MAT.skin());
    knee.add(shin);
    const ankle = new THREE.Group();
    ankle.position.y = -P.shin;
    shin.add(ankle);
    ankle.add(joint(0.029));
    const f = foot();
    ankle.add(f);
    legs[side] = { hip, thigh, knee, shin, ankle, foot: f };
  }

  root.scale.setScalar(S);

  // ------- aplicação de pose -------
  const tmp = new THREE.Euler();

  function setRot(obj, x = 0, y = 0, z = 0) {
    obj.rotation.set(x, y, z);
  }

  /**
   * state: {
   *   pos:{x,y,z}, yaw, hipDrop, lean:{x,z}, chestYaw, headRot:{x,y,z},
   *   armL:{x,y,z, fore:{x,z}}, armR:{...}, legL:{x,z, knee, foot}, legR:{...},
   *   express:{eyeOpen, browAngle, browRaise, mouthCurve, mouthOpen, pupilX, pupilY, blink},
   * }
   */
  function apply(s = {}) {
    const pos = s.pos || { x: 0, y: 0, z: 0 };
    root.position.set(pos.x, pos.y, pos.z);
    root.rotation.y = s.yaw ?? 0;

    hips.position.y = P.hipY - (s.hipDrop || 0);
    hips.rotation.set((s.hipRot && s.hipRot.x) || 0, (s.hipRot && s.hipRot.y) || 0, (s.hipRot && s.hipRot.z) || 0);

    const lean = s.lean || { x: 0, z: 0 };
    setRot(spine, lean.x, s.spineYaw || 0, lean.z);

    setRot(chest, (s.chestRot && s.chestRot.x) || 0, (s.chestRot && s.chestRot.y) || 0, (s.chestRot && s.chestRot.z) || 0);

    const hr = s.headRot || {};
    setRot(neck, (hr.nx || 0) * 0.45, (hr.ny || 0) * 0.4, (hr.nz || 0) * 0.4);
    setRot(head, hr.x || 0, hr.y || 0, hr.z || 0);

    for (const side of ['l', 'r']) {
      const a = (side === 'l' ? s.armL : s.armR) || {};
      setRot(arms[side].shoulder, a.x || 0, a.y || 0, a.z || 0);
      setRot(arms[side].elbow, (a.fore && a.fore.x) || 0, (a.fore && a.fore.y) || 0, (a.fore && a.fore.z) || 0);
      const l = (side === 'l' ? s.legL : s.legR) || {};
      setRot(legs[side].hip, l.x || 0, l.y || 0, l.z || 0);
      setRot(legs[side].knee, l.knee || 0, 0, 0);
      setRot(legs[side].ankle, l.foot || 0, 0, 0);
    }

    const e = s.express || {};
    const eyeOpen = clamp(e.eyeOpen ?? 0.78, 0.02, 1);
    const blink = e.blink ? 0.06 : 1;
    for (const side of ['l', 'r']) {
      const g = eyes[side];
      g.group.scale.set(1, eyeOpen * blink, 1);
      g.pupilG.position.x = (e.pupilX || 0) * 0.012;
      g.pupilG.position.y = (e.pupilY || 0) * 0.009;
      const bs = side === 'l' ? -1 : 1;
      brows[side].position.y = eyeY + 0.038 + (e.browRaise || 0) * 0.032;
      brows[side].position.z = eyeZ * 0.96;
      brows[side].rotation.z = (e.browAngle || 0) * (side === 'l' ? 1 : -1);
      brows[side].rotation.x = (e.browTilt || 0) * bs * 0.2;
    }

    const curve = e.mouthCurve ?? 0.55; // 0 = reta, 1 = sorriso cheio, <0 = triste
    const open = clamp(e.mouthOpen ?? 0, 0, 1);
    mouthArc.visible = open < 0.35;
    mouthOpen.visible = open >= 0.35;
    if (mouthArc.visible) {
      mouthArc.scale.set(1 + 0.12 * Math.abs(curve), Math.sign(curve || 1) * (0.28 + 0.72 * Math.abs(curve)), 1);
      mouthArc.position.y = 0;
    }
    if (mouthOpen.visible) {
      const k = 0.50 + 0.52 * open;
      mouthOpen.scale.set(1.05 + 0.3 * open, k, 0.32);
      mouthOpen.position.y = -0.004;
    }
    // --- plantio no chão: garante que o pé mais baixo toque y=0
    // (sem IK, uma flexão de joelho levantaria o personagem no ar)
    if (s.plant !== false) {
      root.updateMatrixWorld(true);
      let lowest = Infinity;
      for (const side of ['l', 'r']) {
        const f = legs[side].foot;
        const p = new THREE.Vector3();
        f.getWorldPosition(p);
        lowest = Math.min(lowest, p.y - 0.03);
      }
      if (Number.isFinite(lowest)) root.position.y -= lowest - (s.airLift || 0);
    }
  }

  const parts = { root, body, hips, spine, chest, neck, head, headMesh, arms, legs, eyes, brows, mouth, mouthArc, mouthOpen, band };
  return { root, apply, parts, P, scale: S };
}

/** Biblioteca de expressões faciais (pesos 0..1 misturáveis) */
export const EXPRESSIONS = {
  neutro: { eyeOpen: 0.76, browAngle: 0, browRaise: 0, mouthCurve: 0.5, mouthOpen: 0, pupilY: 0 },
  choque: { eyeOpen: 1.0, browAngle: -0.14, browRaise: 0.85, mouthCurve: 0.2, mouthOpen: 1.0, pupilY: 0.15 },
  tensao: { eyeOpen: 0.62, browAngle: 0.42, browRaise: -0.35, mouthCurve: -0.28, mouthOpen: 0.1, pupilY: -0.1 },
  alivio: { eyeOpen: 0.5, browAngle: -0.05, browRaise: 0.1, mouthCurve: 0.85, mouthOpen: 0.06, pupilY: 0 },
  susto: { eyeOpen: 0.95, browAngle: 0.1, browRaise: 0.6, mouthCurve: 0.0, mouthOpen: 0.75, pupilY: 0.1 },
  olhar: { eyeOpen: 0.8, browAngle: 0.06, browRaise: 0.2, mouthCurve: 0.35, mouthOpen: 0.05, pupilY: 0 },
};

export function mixExpr(a, b, t) {
  const out = {};
  for (const k of Object.keys(a)) out[k] = lerp(a[k] ?? 0, b[k] ?? 0, t);
  return out;
}
