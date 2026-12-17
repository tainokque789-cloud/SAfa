/**
 * world.js — a CASA 3D (three.js puro, sem addons) e o URSO 3D.
 *
 * Regra desta casa: tudo é construído por função determinística a partir de um
 * plano de planta em METROS. Nada de asset externo, nada de Math.random() sem
 * semente — o mesmo build gera a mesma casa, e é isso que permite renderizar
 * o vídeo depois quadro a quadro (Remotion) vendo exatamente o que o preview
 * mostra no navegador.
 *
 * Planta (x → leste, z → sul, y → cima; chão em y = 0):
 *
 *   x: -17 ─────── -9 ────────┬─ -1.1 ─┬──── 1.1 ──────── 9
 *   z -7  ┌───────────────────┤ cozinha│ corredor│ banheiro ┐
 *         │      GARAGEM      │        │         │          │
 *   z -1  └───────────────────┤        │         │          │
 *   z 0.5                     ├────────┼─────────┼──────────┤
 *         │                   │  sala  │ corredor│  quarto  │
 *   z  7  └───────────────────┴────────┴─────────┴──────────┘
 *
 * Convenção de porta: todo vão é uma interrupção na parede, com o batente.
 */

import * as THREE from '../vendor/three.module.js';

// ───────────────────────────────────────────────────────────── cores / paleta
export const PAL = {
  floorWood: 0x6b4a2f,
  floorTile: 0x2f3a3f,
  wall: 0x8d8577,
  wallDark: 0x5f5a51,
  ceiling: 0xcfc9bd,
  trim: 0xd8d2c6,
  counter: 0x2b2a27,
  cabinet: 0x5b4a37,
  metal: 0xb9bec6,
  fabric: 0x3d4457,
  rug: 0x4a2f2f,
  wood: 0x7a5634,
  glass: 0x9fd3dd,
  // urso (o mesmo âmbar do 2D, agora em PBR)
  fur: 0xd79a2b,
  furDark: 0xb0761c,
  muzzle: 0xf0cf9a,
  shirt: 0xc0392b,
  shirtDark: 0x8f271c,
  nose: 0x1b1512,
};

// ─────────────────────────────────────────────────────── texturas procedurais
/** CanvasTexture a partir de um desenho 2D. Repetição sempre declarada. */
function canvasTex(size, draw, repeat = [1, 1]) {
  const c = document.createElement('canvas');
  c.width = c.height = size;
  const ctx = c.getContext('2d');
  draw(ctx, size);
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(repeat[0], repeat[1]);
  t.anisotropy = 4;
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

/** PRNG determinístico (mesma textura em toda execução). */
function rng(seed = 1) {
  let s = seed >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

function woodTex(dark = 0x6b4a2f) {
  return canvasTex(512, (ctx, s) => {
    const r = rng(7);
    ctx.fillStyle = '#6b4a2f';
    ctx.fillRect(0, 0, s, s);
    for (let i = 0; i < 90; i++) {
      const y = r() * s;
      ctx.strokeStyle = `rgba(${30 + r() * 40},${18 + r() * 25},${8 + r() * 18},${0.05 + r() * 0.18})`;
      ctx.lineWidth = 0.6 + r() * 2.2;
      ctx.beginPath();
      ctx.moveTo(0, y);
      for (let x = 0; x <= s; x += 32) ctx.lineTo(x, y + Math.sin((x + i) * 0.05) * (1.5 + r() * 2));
      ctx.stroke();
    }
    // juntas das tábuas
    ctx.fillStyle = 'rgba(0,0,0,0.35)';
    for (let y = 0; y < s; y += s / 6) ctx.fillRect(0, y, s, 2);
    void dark;
  }, [4, 4]);
}

function tileTex(base = '#2f3a3f', line = '#20272b', n = 4) {
  return canvasTex(512, (ctx, s) => {
    ctx.fillStyle = base;
    ctx.fillRect(0, 0, s, s);
    const cell = s / n;
    const r = rng(3);
    for (let i = 0; i < n; i++)
      for (let j = 0; j < n; j++) {
        ctx.fillStyle = `rgba(255,255,255,${r() * 0.05})`;
        ctx.fillRect(i * cell + 1, j * cell + 1, cell - 2, cell - 2);
      }
    ctx.strokeStyle = line;
    ctx.lineWidth = 4;
    for (let i = 0; i <= n; i++) {
      ctx.beginPath();
      ctx.moveTo(i * cell, 0);
      ctx.lineTo(i * cell, s);
      ctx.moveTo(0, i * cell);
      ctx.lineTo(s, i * cell);
      ctx.stroke();
    }
  }, [3, 3]);
}

function plasterTex() {
  return canvasTex(256, (ctx, s) => {
    ctx.fillStyle = '#8d8577';
    ctx.fillRect(0, 0, s, s);
    const r = rng(11);
    for (let i = 0; i < 2600; i++) {
      ctx.fillStyle = `rgba(${r() > 0.5 ? 255 : 0},${r() > 0.5 ? 250 : 0},${r() > 0.5 ? 240 : 0},${r() * 0.035})`;
      ctx.fillRect(r() * s, r() * s, 2, 2);
    }
  }, [2, 2]);
}

function concreteTex() {
  return canvasTex(256, (ctx, s) => {
    ctx.fillStyle = '#4a4a48';
    ctx.fillRect(0, 0, s, s);
    const r = rng(23);
    for (let i = 0; i < 1800; i++) {
      ctx.fillStyle = `rgba(${r() > 0.5 ? 255 : 0},255,255,${r() * 0.05})`;
      ctx.fillRect(r() * s, r() * s, 3, 3);
    }
  }, [6, 6]);
}

function fabricTex(hex = '#3d4457') {
  return canvasTex(256, (ctx, s) => {
    ctx.fillStyle = hex;
    ctx.fillRect(0, 0, s, s);
    const r = rng(5);
    for (let i = 0; i < 2400; i++) {
      ctx.fillStyle = `rgba(255,255,255,${r() * 0.05})`;
      ctx.fillRect(r() * s, r() * s, 1.5, 3);
    }
  }, [3, 3]);
}

/** Pelo: ruído curto e direcional, usado como bumpMap (não muda a cor). */
export function furBump(repeat = 6) {
  return canvasTex(256, (ctx, s) => {
    ctx.fillStyle = '#808080';
    ctx.fillRect(0, 0, s, s);
    const r = rng(97);
    for (let i = 0; i < 5200; i++) {
      const x = r() * s;
      const y = r() * s;
      const len = 4 + r() * 9;
      const a = -Math.PI / 2 + (r() - 0.5) * 0.7;
      ctx.strokeStyle = `rgba(${r() > 0.5 ? 235 : 40},${r() > 0.5 ? 235 : 40},${r() > 0.5 ? 235 : 40},${0.10 + r() * 0.2})`;
      ctx.lineWidth = 0.8 + r() * 1.1;
      ctx.beginPath();
      ctx.moveTo(x, y);
      ctx.lineTo(x + Math.cos(a) * len, y + Math.sin(a) * len);
      ctx.stroke();
    }
  }, [repeat, repeat]);
}

// ─────────────────────────────────────────────────────────────────── materiais
export function makeMaterials() {
  const plaster = plasterTex();
  const T = (mat, tileM) => {
    // textura em escala de MUNDO: 1 tile a cada `tileM` metros (ver worldUV em
    // house.js). Sem isso, uma parede de 18 m esticava o ruído do reboco em
    // 9 m por tile e a parede virava uma cor chapada.
    if (mat.map) {
      mat.map.wrapS = mat.map.wrapT = THREE.RepeatWrapping;
      mat.map.repeat.set(1, 1);
    }
    mat.userData = {...(mat.userData ?? {}), tileM};
    return mat;
  };
  return {
    floorWood: T(new THREE.MeshLambertMaterial({map: woodTex()}), 1.7),
    floorTile: T(new THREE.MeshLambertMaterial({map: tileTex('#2f3a3f', '#1d2427', 3)}), 1.2),
    floorBath: T(new THREE.MeshLambertMaterial({map: tileTex('#3a4a4c', '#26302f', 5)}), 1.0),
    wall: T(new THREE.MeshLambertMaterial({map: plaster}), 1.6),
    wallTiled: T(new THREE.MeshLambertMaterial({map: tileTex('#7d8f90', '#5c6b6c', 4)}), 1.0),
    concrete: T(new THREE.MeshLambertMaterial({map: concreteTex()}), 2.4),
    wood: T(new THREE.MeshLambertMaterial({map: woodTex(0x7a5634)}), 1.0),
    ceiling: new THREE.MeshLambertMaterial({color: PAL.ceiling}),
    trim: new THREE.MeshLambertMaterial({color: PAL.trim}),
    concreteWall: new THREE.MeshLambertMaterial({color: 0x6a6a66}),
    cabinet: new THREE.MeshLambertMaterial({color: PAL.cabinet}),
    counter: new THREE.MeshStandardMaterial({color: 0x1f1f1d, roughness: 0.25, metalness: 0.35}),
    metal: new THREE.MeshStandardMaterial({color: PAL.metal, roughness: 0.35, metalness: 0.85}),
    darkMetal: new THREE.MeshStandardMaterial({color: 0x2a2d31, roughness: 0.45, metalness: 0.7}),
    fabric: T(new THREE.MeshLambertMaterial({map: fabricTex('#3d4457')}), 0.28),
    fabricLight: T(new THREE.MeshLambertMaterial({map: fabricTex('#7d7367')}), 0.28),
    bedding: T(new THREE.MeshLambertMaterial({map: fabricTex('#8b8f9c')}), 0.34),
    rug: T(new THREE.MeshLambertMaterial({map: fabricTex('#4a2f2f')}), 0.7),
    // VIDRO sem `transmission`: transmission/`MeshPhysicalMaterial` obriga o
    // renderer a desenhar a cena INTEIRA de novo num render target por quadro
    // (era isso que dobrava o custo do render por software). Opacidade simples
    // entrega o mesmo efeito aqui.
    glass: new THREE.MeshStandardMaterial({
      color: 0xbcd8e2, roughness: 0.05, metalness: 0.1,
      transparent: true, opacity: 0.22, side: THREE.DoubleSide, depthWrite: false,
    }),
    mirror: new THREE.MeshStandardMaterial({color: 0x9aa8b0, roughness: 0.05, metalness: 0.95}),
    windowLight: new THREE.MeshBasicMaterial({color: 0x9fd0ff, transparent: true, opacity: 0.22}),
    ceramic: new THREE.MeshStandardMaterial({color: 0xe9eef1, roughness: 0.18, metalness: 0.05}),
    black: new THREE.MeshStandardMaterial({color: 0x121417, roughness: 0.5}),
    screen: new THREE.MeshStandardMaterial({color: 0x0b0f14, roughness: 0.12, metalness: 0.4, emissive: 0x0a1a26, emissiveIntensity: 0.6}),
    honey: new THREE.MeshStandardMaterial({color: 0xe8a33d, roughness: 0.16, metalness: 0.05, transparent: true, opacity: 0.86, emissive: 0x3d2405, emissiveIntensity: 0.6}),
    carBody: new THREE.MeshStandardMaterial({color: 0x3d5470, roughness: 0.38, metalness: 0.45}),
    rubber: new THREE.MeshStandardMaterial({color: 0x14161a, roughness: 0.95}),
    plant: new THREE.MeshStandardMaterial({color: 0x2f6b3a, roughness: 0.85}),
    paper: new THREE.MeshStandardMaterial({color: 0xd8cfb8, roughness: 0.9}),
  };
}

// ──────────────────────────────────────────────────────────────── helpers geo
const box = (w, h, d, mat, x = 0, y = 0, z = 0) => {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
  m.position.set(x, y, z);
  m.castShadow = true;
  m.receiveShadow = true;
  return m;
};

const cyl = (rt, rb, h, mat, seg = 20) => {
  const m = new THREE.Mesh(new THREE.CylinderGeometry(rt, rb, h, seg), mat);
  m.castShadow = true;
  m.receiveShadow = true;
  return m;
};

const sphere = (r, mat, seg = 20) => {
  const m = new THREE.Mesh(new THREE.SphereGeometry(r, seg, Math.max(8, seg / 2)), mat);
  m.castShadow = true;
  m.receiveShadow = true;
  return m;
};

/**
 * Parede com vãos. `axis` diz se a parede corre em x ou z.
 * openings: [{at, w, bottom, top}] em coordenadas do eixo.
 */
function wallWithOpenings(mats, axis, fixed, from, to, height, thickness, openings = [], mat) {
  const g = new THREE.Group();
  const cuts = [...openings].sort((a, b) => a.at - b.at);
  let cursor = Math.min(from, to);
  const end = Math.max(from, to);
  const push = (a, b, y0, y1) => {
    if (b - a < 0.001 || y1 - y0 < 0.001) return;
    const w = b - a;
    const h = y1 - y0;
    const mid = (a + b) / 2;
    const yMid = (y0 + y1) / 2;
    if (axis === 'x') g.add(box(w, h, thickness, mat, mid, yMid, fixed));
    else g.add(box(thickness, h, w, mat, fixed, yMid, mid));
  };
  for (const o of cuts) {
    const o0 = o.at - o.w / 2;
    const o1 = o.at + o.w / 2;
    const bottom = o.bottom ?? 0;
    const top = o.top ?? 2.05;
    if (o0 > cursor) push(cursor, o0, 0, height);
    if (bottom > 0) push(o0, o1, 0, bottom); // peitoril
    if (top < height) push(o0, o1, top, height); // verga
    cursor = Math.max(cursor, o1);
  }
  if (cursor < end) push(cursor, end, 0, height);
  return g;
}

/** Portal/batente em volta de um vão (dá escala e "acabamento"). */
function doorFrame(mats, axis, fixed, at, width, height = 2.05, t = 0.14) {
  const g = new THREE.Group();
  const jamb = 0.06;
  if (axis === 'x') {
    g.add(box(width + jamb * 2, jamb, t, mats.trim, at, height, fixed));
    g.add(box(jamb, height, t, mats.trim, at - width / 2, height / 2, fixed));
    g.add(box(jamb, height, t, mats.trim, at + width / 2, height / 2, fixed));
  } else {
    g.add(box(t, jamb, width + jamb * 2, mats.trim, fixed, height, at));
    g.add(box(t, height, jamb, mats.trim, fixed, height / 2, at - width / 2));
    g.add(box(t, height, jamb, mats.trim, fixed, height / 2, at + width / 2));
  }
  return g;
}

function windowUnit(mats, axis, fixed, at, w = 1.6, sill = 0.95, h = 1.25) {
  const g = new THREE.Group();
  const frame = 0.07;
  const glass = new THREE.Mesh(
    axis === 'x' ? new THREE.PlaneGeometry(w, h) : new THREE.PlaneGeometry(w, h),
    mats.glass,
  );
  glass.rotation.y = axis === 'x' ? 0 : Math.PI / 2;
  if (axis === 'x') glass.position.set(at, sill + h / 2, fixed);
  else glass.position.set(fixed, sill + h / 2, at);
  g.add(glass);
  const bar = (bw, bh, bd, x, y, z) => g.add(box(bw, bh, bd, mats.trim, x, y, z));
  if (axis === 'x') {
    bar(w + frame * 2, frame, 0.1, at, sill, fixed);
    bar(w + frame * 2, frame, 0.1, at, sill + h, fixed);
    bar(frame, h, 0.1, at - w / 2, sill + h / 2, fixed);
    bar(frame, h, 0.1, at + w / 2, sill + h / 2, fixed);
    bar(frame * 0.8, h, 0.08, at, sill + h / 2, fixed);
  } else {
    bar(0.1, frame, w + frame * 2, fixed, sill, at);
    bar(0.1, frame, w + frame * 2, fixed, sill + h, at);
    bar(0.1, h, frame, fixed, sill + h / 2, at - w / 2);
    bar(0.1, h, frame, fixed, sill + h / 2, at + w / 2);
    bar(0.08, h, frame * 0.8, fixed, sill + h / 2, at);
  }
  // luz fria entrando (o "lado de fora" é sempre noite)
  const glow = new THREE.Mesh(
    axis === 'x' ? new THREE.PlaneGeometry(w, h) : new THREE.PlaneGeometry(w, h),
    mats.windowLight,
  );
  glow.rotation.y = axis === 'x' ? 0 : Math.PI / 2;
  if (axis === 'x') glow.position.set(at, sill + h / 2, fixed + (fixed > 0 ? 0.06 : -0.06));
  else glow.position.set(fixed + (fixed > 0 ? 0.06 : -0.06), sill + h / 2, at);
  g.add(glow);
  return g;
}

// ────────────────────────────────────────────────────────────────── mobiliário
export function sofa(mats, w = 2.5) {
  const g = new THREE.Group();
  g.add(box(w, 0.35, 0.95, mats.fabric, 0, 0.32, 0)); // assento
  g.add(box(w, 0.75, 0.22, mats.fabric, 0, 0.72, -0.37)); // encosto
  g.add(box(0.22, 0.55, 0.95, mats.fabric, -w / 2, 0.5, 0)); // braço
  g.add(box(0.22, 0.55, 0.95, mats.fabric, w / 2, 0.5, 0));
  for (const s of [-1, 1]) {
    g.add(box(0.16, 0.06, 0.92, mats.darkMetal, s * (w / 2 - 0.08), 0.12, 0));
  }
  g.add(box(0.4, 0.3, 0.14, mats.fabricLight, -w * 0.28, 0.68, -0.24));
  g.add(box(0.36, 0.26, 0.13, mats.fabricLight, w * 0.24, 0.66, -0.24));
  return g;
}

export function coffeeTable(mats) {
  const g = new THREE.Group();
  g.add(box(1.2, 0.07, 0.65, mats.wood, 0, 0.42, 0));
  for (const [x, z] of [[-0.5, -0.24], [0.5, -0.24], [-0.5, 0.24], [0.5, 0.24]]) {
    g.add(box(0.06, 0.4, 0.06, mats.darkMetal, x, 0.2, z));
  }
  g.add(box(0.24, 0.03, 0.16, mats.paper, -0.2, 0.47, 0.02));
  g.add(cyl(0.045, 0.045, 0.1, mats.ceramic).translateX(0.3).translateY(0.5));
  return g;
}

/** Chuvisco de TV: ruído cinza + faixas de varredura. Some quando a TV desliga. */
function tvStaticTex() {
  const t = canvasTex(128, (ctx, s) => {
    const r = rng(83);
    for (let y = 0; y < s; y += 2) {
      for (let x = 0; x < s; x += 2) {
        const v = 40 + Math.floor(r() * 200);
        ctx.fillStyle = `rgb(${v},${v},${v})`;
        ctx.fillRect(x, y, 2, 2);
      }
      ctx.fillStyle = `rgba(0,0,0,${0.12 + r() * 0.2})`;
      ctx.fillRect(0, y, s, 1);
    }
  });
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(1, 1);
  return t;
}

export function tvWall(mats) {
  const g = new THREE.Group();
  g.add(box(1.9, 1.35, 0.6, mats.wood, 0, 0.3, 0.3));
  // TELA: material próprio e Basic (não entra no merge, não depende de luz).
  // Antes ela nascia apagada — o vídeo abria com a TV preta mesmo com a
  // narração dizendo "a televisão perde o sinal".
  const screenMat = new THREE.MeshBasicMaterial({map: tvStaticTex(), color: 0x8fa3ae});
  const screen = box(1.5, 0.86, 0.05, screenMat, 0, 1.55, 0.12);
  screen.userData.noMerge = true;
  g.add(screen);
  g.userData.screen = screen;
  g.userData.screenMat = screenMat;
  // moldura ATRÁS da tela (z menor): estava em 0,16, na frente do painel em
  // 0,12 e maior que ele — cobria a tela inteira. Era por isso que a TV
  // aparecia apagada mesmo estando ligada.
  g.add(box(1.56, 0.92, 0.04, mats.black, 0, 1.55, 0.07));
  g.add(box(0.2, 0.22, 0.16, mats.black, 0, 1.05, 0.2));
  return g;
}

// 6 materiais de livro, compartilhados por toda a casa (custo de draw call)
const BOOK_MATS = [0x6d2f2f, 0x2f4a6d, 0x6d5b2f, 0x3a5c3a, 0x5a3a6d, 0x7a4a2a].map(
  (c) => new THREE.MeshStandardMaterial({color: c, roughness: 0.9}),
);

export function shelfUnit(mats) {
  const g = new THREE.Group();
  const w = 1.4;
  const h = 1.9;
  g.add(box(0.05, h, 0.32, mats.wood, -w / 2, h / 2, 0));
  g.add(box(0.05, h, 0.32, mats.wood, w / 2, h / 2, 0));
  for (let i = 0; i < 5; i++) g.add(box(w, 0.04, 0.32, mats.wood, 0, 0.22 + i * 0.42, 0));
  // livros
  const r = rng(41);
  for (let i = 0; i < 5; i++) {
    const n = 4 + Math.floor(r() * 6);
    for (let b = 0; b < n; b++) {
      const bh = 0.18 + r() * 0.08;
      const bm = BOOK_MATS[Math.floor(r() * BOOK_MATS.length)];
      g.add(box(0.035 + r() * 0.02, bh, 0.2, bm, -w / 2 + 0.1 + b * 0.05, 0.24 + i * 0.42 + bh / 2, 0));
    }
  }
  return g;
}

export function plant(mats) {
  const g = new THREE.Group();
  g.add(cyl(0.19, 0.14, 0.36, mats.ceramic, 14).translateY(0.18));
  for (let i = 0; i < 9; i++) {
    const a = (i / 9) * Math.PI * 2;
    const leaf = new THREE.Mesh(new THREE.SphereGeometry(0.16, 8, 6), mats.plant);
    leaf.scale.set(0.5, 1.5, 0.28);
    leaf.position.set(Math.cos(a) * 0.16, 0.5 + (i % 3) * 0.12, Math.sin(a) * 0.16);
    leaf.rotation.set(Math.cos(a) * 0.5, a, Math.sin(a) * 0.5);
    leaf.castShadow = true;
    g.add(leaf);
  }
  return g;
}

export function floorLamp(mats, lightGroup) {
  const g = new THREE.Group();
  g.add(cyl(0.16, 0.18, 0.03, mats.darkMetal, 16).translateY(0.015));
  g.add(cyl(0.02, 0.02, 1.5, mats.darkMetal, 10).translateY(0.75));
  const shade = cyl(0.2, 0.26, 0.26, mats.paper, 18);
  shade.position.y = 1.55;
  g.add(shade);
  if (lightGroup) {
    const l = new THREE.PointLight(0xffb066, 6, 6, 2);
    l.position.set(0, 1.5, 0);
    g.add(l);
    lightGroup.push(l);
  }
  return g;
}

const ART_MATS = [0.02, 0.08, 0.12, 0.42, 0.55, 0.6].map((hue) =>
  new THREE.MeshStandardMaterial({
    color: new THREE.Color().setHSL(hue, 0.26, 0.32), roughness: 0.9,
    emissive: new THREE.Color().setHSL(hue, 0.28, 0.09), emissiveIntensity: 0.4,
  }),
);

export function wallArt(mats, w = 0.7, h = 0.95, hue = 0.55) {
  const g = new THREE.Group();
  g.add(box(w + 0.06, h + 0.06, 0.04, mats.trim, 0, 0, 0));
  // material compartilhado por faixa de cor (custo de draw call)
  const idx = Math.min(ART_MATS.length - 1, Math.max(0, Math.round(hue * 6)));
  g.add(box(w, h, 0.02, ART_MATS[idx], 0, 0, 0.03));
  return g;
}

export function kitchenRun(mats, len = 3.2) {
  const g = new THREE.Group();
  g.add(box(len, 0.86, 0.6, mats.cabinet, 0, 0.43, 0)); // inferior
  g.add(box(len + 0.04, 0.06, 0.64, mats.counter, 0, 0.89, 0)); // bancada
  for (let i = 0; i < Math.round(len / 0.6); i++) {
    const x = -len / 2 + 0.3 + i * 0.6;
    g.add(box(0.56, 0.01, 0.02, mats.black, x, 0.7, 0.31));
    g.add(box(0.02, 0.16, 0.02, mats.metal, x + 0.2, 0.78, 0.32)); // puxador
  }
  g.add(box(len, 0.7, 0.34, mats.cabinet, 0, 2.1, -0.13)); // aéreo
  for (let i = 0; i < Math.round(len / 0.6); i++) {
    g.add(box(0.02, 0.7, 0.01, mats.black, -len / 2 + 0.3 + i * 0.6, 2.1, 0.05));
  }
  return g;
}

export function sinkUnit(mats) {
  const g = new THREE.Group();
  const basin = box(0.62, 0.16, 0.44, mats.metal, 0, 0.9, 0.02);
  g.add(basin);
  const inner = box(0.5, 0.1, 0.32, mats.darkMetal, 0, 0.94, 0.02);
  g.add(inner);
  const tap = cyl(0.02, 0.02, 0.3, mats.metal, 10);
  tap.position.set(0, 1.02, -0.16);
  g.add(tap);
  const spout = cyl(0.018, 0.018, 0.22, mats.metal, 10);
  spout.rotation.z = Math.PI / 2.4;
  spout.position.set(0.07, 1.14, -0.14);
  g.add(spout);
  return g;
}

export function stove(mats) {
  const g = new THREE.Group();
  g.add(box(0.62, 0.05, 0.6, mats.black, 0, 0.9, 0));
  for (const [x, z] of [[-0.16, -0.14], [0.16, -0.14], [-0.16, 0.16], [0.16, 0.16]]) {
    g.add(cyl(0.1, 0.1, 0.02, mats.darkMetal, 16).translateX(x).translateY(0.93).translateZ(z));
  }
  // panela com tampa
  const pot = cyl(0.15, 0.14, 0.16, mats.darkMetal, 18);
  pot.position.set(-0.16, 1.02, 0.16);
  g.add(pot);
  const lid = cyl(0.155, 0.155, 0.03, mats.metal, 18);
  lid.position.set(-0.16, 1.11, 0.16);
  g.add(lid);
  g.add(box(0.6, 0.35, 0.02, mats.glass, 0, 0.68, 0.31)); // forno
  g.add(box(0.6, 0.02, 0.02, mats.metal, 0, 0.88, 0.31));
  return g;
}

export function fridge(mats) {
  const g = new THREE.Group();
  g.add(box(0.72, 1.85, 0.68, mats.metal, 0, 0.93, 0));
  g.add(box(0.72, 0.02, 0.7, mats.darkMetal, 0, 1.24, 0));
  g.add(box(0.02, 0.5, 0.03, mats.darkMetal, 0.3, 1.0, 0.35));
  g.add(box(0.02, 0.4, 0.03, mats.darkMetal, 0.3, 1.5, 0.35));
  // ímãs
  const r = rng(13);
  for (let i = 0; i < 5; i++) {
    const m = new THREE.Mesh(new THREE.CircleGeometry(0.035, 10), BOOK_MATS[i % BOOK_MATS.length]);
    m.position.set(-0.24 + r() * 0.4, 1.3 + r() * 0.4, 0.345);
    g.add(m);
  }
  return g;
}

export function kitchenIsland(mats) {
  const g = new THREE.Group();
  g.add(box(1.6, 0.9, 0.9, mats.cabinet, 0, 0.45, 0));
  g.add(box(1.7, 0.07, 1.0, mats.counter, 0, 0.93, 0));
  // tigela + pote de mel (o prop do roteiro)
  const bowl = cyl(0.16, 0.1, 0.09, mats.ceramic, 18);
  bowl.position.set(-0.4, 1.0, 0.1);
  g.add(bowl);
  return g;
}

/** Pote de mel em vidro — o objeto que o roteiro inteiro persegue. */
export function honeyPot(mats, withLid = true) {
  const g = new THREE.Group();
  const jar = cyl(0.075, 0.065, 0.16, mats.glass, 20);
  jar.position.y = 0.08;
  g.add(jar);
  const honey = cyl(0.066, 0.057, 0.1, mats.honey, 20);
  honey.position.y = 0.06;
  g.add(honey);
  if (withLid) {
    const lid = cyl(0.08, 0.08, 0.025, mats.metal, 20);
    lid.position.y = 0.172;
    g.add(lid);
  }
  g.userData.isHoney = true;
  return g;
}

export function diningSet(mats) {
  const g = new THREE.Group();
  g.add(box(1.3, 0.06, 0.85, mats.wood, 0, 0.74, 0));
  for (const [x, z] of [[-0.58, -0.36], [0.58, -0.36], [-0.58, 0.36], [0.58, 0.36]]) {
    g.add(box(0.06, 0.72, 0.06, mats.wood, x, 0.36, z));
  }
  for (const side of [-1, 1]) {
    const chair = new THREE.Group();
    chair.add(box(0.44, 0.05, 0.44, mats.wood, 0, 0.45, 0));
    chair.add(box(0.44, 0.5, 0.05, mats.wood, 0, 0.7, -0.2));
    for (const [x, z] of [[-0.18, -0.18], [0.18, -0.18], [-0.18, 0.18], [0.18, 0.18]]) {
      chair.add(box(0.045, 0.45, 0.045, mats.wood, x, 0.22, z));
    }
    chair.position.set(0, 0, side * 0.72);
    chair.rotation.y = side > 0 ? 0 : Math.PI;
    g.add(chair);
  }
  return g;
}

export function bed(mats) {
  const g = new THREE.Group();
  g.add(box(1.5, 0.28, 2.05, mats.wood, 0, 0.2, 0)); // base
  g.add(box(1.46, 0.22, 1.96, mats.bedding, 0, 0.44, 0)); // colchão
  g.add(box(1.5, 0.06, 1.2, mats.rug, 0, 0.56, 0.36)); // manta
  g.add(box(1.5, 0.9, 0.1, mats.wood, 0, 0.55, -1.02)); // cabeceira
  for (const s of [-1, 1]) {
    const p = box(0.62, 0.16, 0.36, mats.fabricLight, s * 0.34, 0.62, -0.78);
    p.rotation.x = -0.12;
    g.add(p);
  }
  return g;
}

export function nightstand(mats, lightGroup) {
  const g = new THREE.Group();
  g.add(box(0.44, 0.5, 0.4, mats.wood, 0, 0.25, 0));
  g.add(box(0.4, 0.02, 0.36, mats.darkMetal, 0, 0.34, 0));
  const lampBase = cyl(0.06, 0.08, 0.22, mats.metal, 12);
  lampBase.position.y = 0.6;
  g.add(lampBase);
  const shade = cyl(0.1, 0.14, 0.16, mats.paper, 16);
  shade.position.y = 0.78;
  g.add(shade);
  if (lightGroup) {
    const l = new THREE.PointLight(0xffb478, 2.4, 4, 2);
    l.position.set(0, 0.78, 0);
    g.add(l);
    lightGroup.push(l);
  }
  return g;
}

export function wardrobe(mats) {
  const g = new THREE.Group();
  g.add(box(1.5, 2.1, 0.6, mats.wood, 0, 1.05, 0));
  g.add(box(0.02, 2.0, 0.02, mats.darkMetal, 0, 1.05, 0.31));
  for (const s of [-1, 1]) g.add(box(0.03, 0.4, 0.04, mats.metal, s * 0.12, 1.1, 0.32));
  return g;
}

export function bathtub(mats) {
  const g = new THREE.Group();
  g.add(box(1.7, 0.55, 0.8, mats.ceramic, 0, 0.28, 0));
  g.add(box(1.52, 0.34, 0.64, mats.wallTiled, 0, 0.42, 0.02));
  const water = new THREE.Mesh(new THREE.PlaneGeometry(1.5, 0.62), mats.glass);
  water.rotation.x = -Math.PI / 2;
  water.position.set(0, 0.44, 0.02);
  g.add(water);
  const tap = cyl(0.02, 0.02, 0.24, mats.metal, 10);
  tap.position.set(0.72, 0.68, 0);
  g.add(tap);
  return g;
}

export function toilet(mats) {
  const g = new THREE.Group();
  g.add(box(0.38, 0.4, 0.62, mats.ceramic, 0, 0.2, 0));
  g.add(box(0.4, 0.1, 0.44, mats.ceramic, 0, 0.44, 0.04));
  g.add(box(0.4, 0.42, 0.16, mats.ceramic, 0, 0.62, -0.28));
  g.add(box(0.34, 0.03, 0.3, mats.metal, 0, 0.7, -0.28));
  return g;
}

export function vanity(mats) {
  const g = new THREE.Group();
  g.add(box(0.9, 0.8, 0.5, mats.wood, 0, 0.4, 0));
  g.add(box(0.86, 0.08, 0.46, mats.ceramic, 0, 0.84, 0));
  const bowl = cyl(0.16, 0.13, 0.12, mats.ceramic, 18);
  bowl.position.y = 0.9;
  g.add(bowl);
  const tap = cyl(0.015, 0.015, 0.2, mats.metal, 10);
  tap.position.set(0, 1.0, -0.18);
  g.add(tap);
  return g;
}

export function car(mats) {
  const g = new THREE.Group();
  g.add(box(1.85, 0.55, 4.2, mats.carBody, 0, 0.62, 0)); // carroceria
  g.add(box(1.6, 0.5, 2.1, mats.carBody, 0, 1.1, -0.15)); // cabine
  g.add(box(1.52, 0.34, 0.03, mats.glass, 0, 1.12, 0.92)); // para-brisa
  g.add(box(1.52, 0.34, 0.03, mats.glass, 0, 1.12, -1.22));
  for (const s of [-1, 1]) {
    g.add(box(0.03, 0.3, 1.6, mats.glass, s * 0.8, 1.12, -0.1));
    g.add(box(0.16, 0.12, 0.1, mats.metal, s * 0.72, 0.95, 1.0)); // farol
  }
  for (const [x, z] of [[-0.9, 1.35], [0.9, 1.35], [-0.9, -1.35], [0.9, -1.35]]) {
    const w = cyl(0.33, 0.33, 0.24, mats.rubber, 18);
    w.rotation.z = Math.PI / 2;
    w.position.set(x, 0.34, z);
    g.add(w);
    const rim = cyl(0.18, 0.18, 0.26, mats.metal, 16);
    rim.rotation.z = Math.PI / 2;
    rim.position.set(x, 0.34, z);
    g.add(rim);
  }
  return g;
}

export function workbench(mats) {
  const g = new THREE.Group();
  g.add(box(1.9, 0.08, 0.7, mats.wood, 0, 0.9, 0));
  for (const [x, z] of [[-0.85, -0.26], [0.85, -0.26], [-0.85, 0.26], [0.85, 0.26]]) {
    g.add(box(0.07, 0.88, 0.07, mats.darkMetal, x, 0.44, z));
  }
  g.add(box(1.86, 0.04, 0.66, mats.darkMetal, 0, 0.3, 0));
  // ferramentas soltas
  g.add(box(0.1, 0.06, 0.28, mats.metal, -0.5, 0.96, 0));
  g.add(box(0.06, 0.3, 0.06, mats.metal, 0.2, 1.08, 0.1));
  g.add(box(0.3, 0.16, 0.2, mats.carBody, 0.62, 1.0, 0));
  return g;
}

export function shelfRack(mats) {
  const g = new THREE.Group();
  const h = 2.0;
  for (const s of [-1, 1]) {
    for (const z of [-0.3, 0.3]) g.add(box(0.06, h, 0.06, mats.darkMetal, s * 1.1, h / 2, z));
  }
  const r = rng(77);
  for (let i = 0; i < 4; i++) {
    const y = 0.4 + i * 0.5;
    g.add(box(2.3, 0.05, 0.62, mats.metal, 0, y, 0));
    for (let b = 0; b < 3; b++) {
      if (r() > 0.75) continue;
      const bh = 0.16 + r() * 0.14;
      const bm = BOOK_MATS[Math.floor(r() * BOOK_MATS.length)];
      g.add(box(0.4 + r() * 0.3, bh, 0.36, bm, -0.7 + b * 0.7, y + 0.03 + bh / 2, 0));
    }
  }
  return g;
}

// ──────────────────────────────────────────────────────────────────── o URSO
/**
 * Bear3D — o personagem em 3D.
 *
 * É um urso de pelúcia ORIGINAL: âmbar-dourado, camiseta vermelha de manga
 * curta, barriga grande, focinho claro, nariz preto, orelhas pequenas. Não é
 * o personagem da Disney (camiseta vermelha e urso amarelo são lugar-comum);
 * os traços de desenho são meus, e o pelo tem costura visível.
 */
export function makeBear({height = 2.0} = {}) {
  const mats = {
    fur: new THREE.MeshStandardMaterial({color: PAL.fur, roughness: 0.92, metalness: 0, bumpMap: furBump(5), bumpScale: 0.006}),
    furDark: new THREE.MeshStandardMaterial({color: PAL.furDark, roughness: 0.95, bumpMap: furBump(6), bumpScale: 0.006}),
    muzzle: new THREE.MeshStandardMaterial({color: PAL.muzzle, roughness: 0.88}),
    shirt: new THREE.MeshStandardMaterial({color: PAL.shirt, roughness: 0.82}),
    shirtDark: new THREE.MeshStandardMaterial({color: PAL.shirtDark, roughness: 0.88}),
    nose: new THREE.MeshStandardMaterial({color: PAL.nose, roughness: 0.3}),
    eye: new THREE.MeshStandardMaterial({color: 0x100b07, roughness: 0.1, metalness: 0.15}),
    white: new THREE.MeshBasicMaterial({color: 0xf8f4ea}),
  };

  const root = new THREE.Group();
  const body = new THREE.Group();
  root.add(body);

  // ── TRONCO: barriga esférica grande (a silhueta do urso é a barriga) ─────
  const BELLY = {r: 0.6, y: 0.95, s: [1.06, 1.1, 0.9]};
  const belly = sphere(BELLY.r, mats.fur, 32);
  belly.scale.set(...BELLY.s);
  belly.position.y = BELLY.y;
  body.add(belly);

  // ── CAMISETA: calota esférica colada no tronco (não é "faixa") ──────────
  const TH = 1.6;
  const shirt = new THREE.Mesh(
    new THREE.SphereGeometry(BELLY.r * 1.012, 32, 24, 0, Math.PI * 2, 0, TH),
    mats.shirt,
  );
  shirt.scale.set(...BELLY.s);
  shirt.position.y = BELLY.y;
  shirt.castShadow = true;
  shirt.receiveShadow = true;
  body.add(shirt);
  // barra da camiseta (segue a borda da calota)
  const hemY = BELLY.y + BELLY.r * BELLY.s[1] * Math.cos(TH);
  const hemR = BELLY.r * Math.sin(TH) * BELLY.s[0];
  const hem = new THREE.Mesh(new THREE.TorusGeometry(hemR, 0.022, 8, 40), mats.shirtDark);
  hem.rotation.x = Math.PI / 2;
  hem.scale.set(1, (BELLY.s[2] / BELLY.s[0]), 1);
  hem.position.set(0, hemY, 0);
  body.add(hem);
  // gola
  const collar = new THREE.Mesh(new THREE.TorusGeometry(0.215, 0.032, 8, 28), mats.shirtDark);
  collar.rotation.x = Math.PI / 2;
  collar.position.y = 1.52;
  body.add(collar);

  // ── CABEÇA ─────────────────────────────────────────────────────────────
  const head = new THREE.Group();
  head.position.y = 1.76;
  body.add(head);
  const skull = sphere(0.43, mats.fur, 32);
  skull.scale.set(1.04, 0.98, 0.96);
  head.add(skull);

  for (const s of [-1, 1]) {
    const ear = sphere(0.155, mats.fur, 20);
    ear.position.set(s * 0.31, 0.32, -0.02);
    ear.scale.set(1, 1, 0.66);
    head.add(ear);
    const inner = sphere(0.092, mats.furDark, 16);
    inner.position.set(s * 0.32, 0.33, 0.05);
    inner.scale.set(1, 1, 0.36);
    head.add(inner);
  }

  // focinho saliente
  const muzzle = sphere(0.255, mats.muzzle, 26);
  muzzle.scale.set(1.28, 0.9, 0.78);
  muzzle.position.set(0, -0.1, 0.31);
  head.add(muzzle);
  const nose = sphere(0.078, mats.nose, 18);
  nose.scale.set(1.25, 0.92, 0.85);
  nose.position.set(0, -0.015, 0.5);
  head.add(nose);
  // boca: arco fino sob o focinho
  // sorriso desenhado no plano da cara (o toro já nasce no plano XY)
  const mouth = new THREE.Mesh(new THREE.TorusGeometry(0.1, 0.017, 8, 26, Math.PI * 0.95), mats.nose);
  mouth.rotation.z = Math.PI * 1.03;
  mouth.position.set(0, -0.12, 0.515);
  head.add(mouth);

  for (const s of [-1, 1]) {
    const eye = sphere(0.057, mats.eye, 18);
    eye.position.set(s * 0.155, 0.075, 0.385);
    head.add(eye);
    const spark = sphere(0.018, mats.white, 8);
    spark.position.set(s * 0.14, 0.1, 0.428);
    head.add(spark);
  }

  // ── BRAÇOS (manga curta + pata) ────────────────────────────────────────
  const arms = [];
  for (const s of [-1, 1]) {
    const arm = new THREE.Group();
    arm.position.set(s * 0.55, 1.3, 0.08);
    // manga curta: cilindro curto abraçando o ombro (não é bola solta)
    const sleeve = cyl(0.185, 0.165, 0.3, mats.shirt, 18);
    sleeve.position.y = -0.09;
    arm.add(sleeve);
    const sleeveCap = sphere(0.185, mats.shirt, 16);
    sleeveCap.position.y = 0.02;
    sleeveCap.scale.set(1, 0.8, 1);
    arm.add(sleeveCap);
    const upper = new THREE.Mesh(new THREE.CapsuleGeometry(0.145, 0.32, 6, 14), mats.fur);
    upper.position.y = -0.42;
    arm.add(upper);
    const paw = sphere(0.17, mats.furDark, 18);
    paw.position.y = -0.64;
    paw.scale.set(1, 0.95, 1.05);
    arm.add(paw);
    arm.rotation.z = s * -0.13;
    arm.rotation.x = -0.05;
    body.add(arm);
    arms.push(arm);
  }

  // ── PERNAS curtas + pés grandes ────────────────────────────────────────
  // Cada perna é um Group com pivô no QUADRIL: sem isso a perna é uma cápsula
  // soldada no corpo e o urso anda deslizando (defeito do v3: "urso não tem
  // animação"). Girar `rotation.x` do grupo = passada.
  const legs = [];
  const HIP_Y = 0.64;
  for (const s of [-1, 1]) {
    const leg = new THREE.Group();
    leg.position.set(s * 0.26, HIP_Y, 0);
    const thigh = new THREE.Mesh(new THREE.CapsuleGeometry(0.185, 0.26, 6, 14), mats.fur);
    thigh.position.y = 0.36 - HIP_Y;
    leg.add(thigh);
    const foot = sphere(0.21, mats.furDark, 20);
    foot.scale.set(1, 0.72, 1.35);
    foot.position.set(0, 0.13 - HIP_Y, 0.05);
    leg.add(foot);
    const sole = sphere(0.185, mats.muzzle, 16);
    sole.scale.set(0.92, 0.32, 1.2);
    sole.position.set(0, 0.055 - HIP_Y, 0.08);
    leg.add(sole);
    body.add(leg);
    legs.push(leg);
  }

  // mancha clara da barriga (o "peito" do urso de pelúcia)
  const chest = sphere(0.34, mats.muzzle, 26);
  chest.scale.set(1.05, 1.15, 0.55);
  chest.position.set(0, 0.86, 0.33);
  body.add(chest);

  // narinas
  for (const s2 of [-1, 1]) {
    const nostril = sphere(0.017, mats.nose, 8);
    nostril.position.set(s2 * 0.032, -0.028, 0.575);
    head.add(nostril);
  }
  // sobrancelhas (dão expressão sem virar desenho)
  for (const s2 of [-1, 1]) {
    const brow = new THREE.Mesh(new THREE.TorusGeometry(0.07, 0.012, 6, 14, Math.PI * 0.7), mats.furDark);
    brow.position.set(s2 * 0.155, 0.19, 0.4);
    brow.rotation.set(Math.PI * 0.15, 0, s2 > 0 ? Math.PI * 1.15 : Math.PI * 1.85);
    head.add(brow);
  }

  // costura de pelúcia no meio da barriga
  const seam = new THREE.Mesh(new THREE.TorusGeometry(0.53, 0.007, 6, 34), mats.furDark);
  seam.rotation.x = Math.PI / 2;
  seam.scale.set(1, 0.86, 1);
  seam.position.set(0, 0.78, 0.1);
  body.add(seam);

  const k = height / 2.1;
  root.scale.setScalar(k);
  root.userData.body = body;
  root.userData.head = head;
  root.userData.arms = arms;
  root.userData.legs = legs;
  root.traverse((o) => {
    if (o.isMesh) {
      o.castShadow = true;
      o.receiveShadow = true;
    }
  });
  return root;
}

/**
 * Passada do urso. `phase` em radianos (2π = dois passos), `swing` em rad.
 *
 * Sem isso o urso desliza pela casa como um recorte colado — foi o defeito
 * nº 1 do v3. Aqui: pernas alternadas, braços em contrafase, tronco subindo e
 * descendo duas vezes por ciclo e cabeça que pode olhar para a câmera.
 */
export function bearPose(root, phase, swing = 0.5, {headYaw = 0, lookUp = 0, lean = 0, armSwing = 1} = {}) {
  const ud = (root && root.userData) || {};
  const sn = Math.sin(phase);
  const cs = Math.cos(phase);
  if (ud.legs) {
    ud.legs[0].rotation.x = sn * swing;
    ud.legs[1].rotation.x = -sn * swing;
  }
  if (ud.arms) {
    ud.arms[0].rotation.x = -0.05 - sn * swing * 0.8 * armSwing;
    ud.arms[1].rotation.x = -0.05 + sn * swing * 0.8 * armSwing;
  }
  if (ud.body) {
    ud.body.position.y = Math.abs(cs) * 0.04 - 0.02;
    ud.body.rotation.z = sn * 0.022;
    ud.body.rotation.x = lean;
  }
  if (ud.head) {
    ud.head.rotation.y = headYaw;
    ud.head.rotation.x = lookUp;
  }
}

/**
 * MÃOS em primeira pessoa, presas à câmera.
 *
 * Antes eram PATAS de urso — mas neste roteiro quem assiste é uma PESSOA (o
 * urso é a ameaça que aparece na casa). Pata de pelúcia fazia o vídeo parecer
 * jogo de ursinho. Agora: antebraço com manga, munheca, dorso da mão, 4 dedos
 * com unha, polegar e as dobras do nó — pele, não pelo.
 *
 * A mão DIREITA é a que pega o pote de mel: a palma fica virada para cima.
 */
export function makePaws() {
  const g = new THREE.Group();
  const skin = new THREE.MeshStandardMaterial({color: 0xb87a5a, roughness: 0.82});
  const skinDark = new THREE.MeshStandardMaterial({color: 0x9a6248, roughness: 0.84});
  const nail = new THREE.MeshStandardMaterial({color: 0xd9bda9, roughness: 0.45});
  const sleeve = new THREE.MeshStandardMaterial({color: 0x2b3340, roughness: 0.9});
  const cuff = new THREE.MeshStandardMaterial({color: 0x222a35, roughness: 0.95});

  for (const s of [-1, 1]) {
    const arm = new THREE.Group(); // origem = munheca
    const right = s > 0;

    const fore = new THREE.Mesh(new THREE.CapsuleGeometry(0.042, 0.26, 6, 14), skin);
    fore.rotation.x = Math.PI * 0.44;
    fore.position.set(0, -0.03, 0.13);
    arm.add(fore);
    const slv = new THREE.Mesh(new THREE.CapsuleGeometry(0.052, 0.2, 6, 14), sleeve);
    slv.rotation.x = Math.PI * 0.44;
    slv.position.set(0, -0.09, 0.22);
    arm.add(slv);
    const cu = new THREE.Mesh(new THREE.TorusGeometry(0.049, 0.011, 8, 18), cuff);
    cu.rotation.x = Math.PI * 0.5 - 0.44;
    cu.position.set(0, -0.035, 0.13);
    arm.add(cu);

    // palma ARREDONDADA (caixa virava um tijolo no close-up): esfera achatada
    const palm = new THREE.Mesh(new THREE.SphereGeometry(0.05, 18, 14), skin);
    palm.scale.set(0.92, 0.42, 1.12);
    palm.position.set(0, 0.012, -0.022);
    arm.add(palm);
    const thenar = new THREE.Mesh(new THREE.SphereGeometry(0.03, 14, 10), skin);
    thenar.scale.set(1.1, 0.7, 1.3);
    thenar.position.set(-s * 0.036, 0.012, -0.045);
    arm.add(thenar);

    for (let i2 = 0; i2 < 4; i2++) {
      const finger = new THREE.Group();
      const len = 0.058 - Math.abs(i2 - 1.2) * 0.007;
      const seg = new THREE.Mesh(new THREE.CapsuleGeometry(0.0115, len, 5, 10), skin);
      seg.rotation.x = Math.PI / 2;
      seg.position.set(0, 0, -len / 2 - 0.012);
      finger.add(seg);
      const n = new THREE.Mesh(new THREE.BoxGeometry(0.014, 0.006, 0.014), nail);
      n.position.set(0, 0.011, -len - 0.016);
      finger.add(n);
      // dedos À FRENTE da palma e curvados para cima: no close-up da pegada eles
      // aparecem na frente do vidro (antes ficavam DENTRO do pote, invisíveis)
      finger.position.set((i2 - 1.5) * 0.0225, 0.014, -0.085);
      finger.rotation.set(-0.95 - i2 * 0.04, (i2 - 1.5) * 0.05, 0);
      arm.add(finger);
    }

    const thumb = new THREE.Group();
    const tseg = new THREE.Mesh(new THREE.CapsuleGeometry(0.0125, 0.045, 5, 10), skin);
    tseg.rotation.z = Math.PI * 0.42;
    tseg.position.set(-s * 0.026, 0, 0);
    thumb.add(tseg);
    const tnail = new THREE.Mesh(new THREE.BoxGeometry(0.012, 0.006, 0.014), nail);
    tnail.position.set(-s * 0.048, 0.004, 0.006);
    thumb.add(tnail);
    thumb.position.set(-s * 0.042, 0.012, -0.062);
    thumb.rotation.y = s * 0.55;
    arm.add(thumb);

    for (let i2 = 0; i2 < 3; i2++) {
      const crease = new THREE.Mesh(new THREE.TorusGeometry(0.016, 0.0022, 4, 10, Math.PI), skinDark);
      crease.rotation.set(-Math.PI / 2, 0, 0);
      crease.position.set((i2 - 1) * 0.026, 0.0, -0.058);
      arm.add(crease);
    }

    if (right) {
      arm.position.set(0.2, -0.3, -0.5);
      arm.rotation.set(0.28, -0.16, -0.1);
      arm.userData.holds = true;
    } else {
      arm.position.set(-0.24, -0.33, -0.52);
      arm.rotation.set(0.3, 0.2, 0.12);
    }
    arm.scale.setScalar(0.95);
    g.add(arm);
  }
  return g;
}

/** Onde o pote de mel senta na palma direita (espaço local da mão). */
export const POT_IN_HAND = [0, 0.055, -0.03];

// ─────────────────────────────────────────── mobiliário extra (casa cheia)
export function armchair(mats) {
  const g = new THREE.Group();
  g.add(box(0.92, 0.32, 0.9, mats.fabric, 0, 0.3, 0));
  g.add(box(0.92, 0.62, 0.2, mats.fabric, 0, 0.62, -0.35));
  for (const s of [-1, 1]) g.add(box(0.16, 0.5, 0.9, mats.fabric, s * 0.5, 0.5, 0));
  g.add(box(0.4, 0.26, 0.12, mats.fabricLight, 0, 0.6, -0.2));
  for (const [x, z] of [[-0.36, -0.34], [0.36, -0.34], [-0.36, 0.34], [0.36, 0.34]]) {
    g.add(box(0.06, 0.18, 0.06, mats.darkMetal, x, 0.1, z));
  }
  return g;
}

export function sideboard(mats) {
  const g = new THREE.Group();
  g.add(box(1.5, 0.72, 0.45, mats.wood, 0, 0.36, 0));
  g.add(box(1.54, 0.05, 0.48, mats.counter, 0, 0.74, 0));
  const vase = cyl(0.09, 0.12, 0.26, mats.ceramic, 16);
  vase.position.set(-0.45, 0.9, 0);
  g.add(vase);
  const vase2 = cyl(0.07, 0.09, 0.18, mats.metal, 14);
  vase2.position.set(0.5, 0.86, 0.02);
  g.add(vase2);
  const candle = cyl(0.035, 0.035, 0.14, mats.paper, 12);
  candle.position.set(0.18, 0.84, 0);
  g.add(candle);
  return g;
}

export function curtain(mats, w = 1.6, h = 2.0) {
  const g = new THREE.Group();
  const cloth = new THREE.MeshStandardMaterial({color: 0x2e2a33, roughness: 0.98, side: THREE.DoubleSide});
  for (const s of [-1, 1]) {
    const panel = new THREE.Mesh(new THREE.PlaneGeometry(w * 0.35, h, 6, 1), cloth);
    panel.position.set(s * (w * 0.34), h / 2, 0);
    panel.rotation.y = s * 0.12;
    g.add(panel);
  }
  g.add(box(w + 0.16, 0.05, 0.05, mats.metal, 0, h + 0.02, 0));
  return g;
}

export function wallClock(mats) {
  const g = new THREE.Group();
  const face = cyl(0.19, 0.19, 0.05, mats.paper, 22);
  face.rotation.x = Math.PI / 2;
  g.add(face);
  const rim = new THREE.Mesh(new THREE.TorusGeometry(0.19, 0.02, 8, 26), mats.darkMetal);
  g.add(rim);
  g.add(box(0.015, 0.11, 0.01, mats.darkMetal, 0, 0.045, 0.03));
  g.add(box(0.09, 0.014, 0.01, mats.darkMetal, 0.04, 0, 0.03));
  return g;
}

export function dresser(mats) {
  const g = new THREE.Group();
  g.add(box(1.2, 0.85, 0.5, mats.wood, 0, 0.42, 0));
  for (let i = 0; i < 3; i++) {
    g.add(box(1.1, 0.24, 0.02, mats.wood, 0, 0.22 + i * 0.26, 0.26));
    g.add(box(0.16, 0.02, 0.03, mats.metal, 0, 0.22 + i * 0.26, 0.28));
  }
  const mirror = new THREE.Mesh(new THREE.PlaneGeometry(0.9, 0.7), mats.mirror);
  mirror.position.set(0, 1.25, 0.02);
  g.add(mirror);
  g.add(box(0.96, 0.76, 0.03, mats.trim, 0, 1.25, 0));
  return g;
}

export function towelRail(mats) {
  const g = new THREE.Group();
  const bar = cyl(0.015, 0.015, 0.7, mats.metal, 8);
  bar.rotation.z = Math.PI / 2;
  bar.position.y = 0.02;
  g.add(bar);
  const towel = new THREE.MeshStandardMaterial({color: 0x5d6b74, roughness: 0.98});
  g.add(box(0.34, 0.5, 0.03, towel, -0.1, -0.26, 0.02));
  return g;
}

export function showerBox(mats) {
  const g = new THREE.Group();
  g.add(box(0.02, 1.9, 0.9, mats.glass, -0.45, 0.95, 0));
  g.add(box(0.9, 0.02, 0.9, mats.glass, 0, 1.9, 0));
  g.add(box(0.02, 1.9, 0.02, mats.metal, -0.45, 0.95, 0.44));
  const pipe = cyl(0.02, 0.02, 0.9, mats.metal, 8);
  pipe.rotation.z = Math.PI / 2;
  pipe.position.set(0.1, 1.9, 0);
  g.add(pipe);
  const head = cyl(0.11, 0.11, 0.04, mats.metal, 16);
  head.position.set(0.4, 1.82, 0);
  g.add(head);
  return g;
}

export function bathroomShelf(mats) {
  const g = new THREE.Group();
  g.add(box(0.8, 0.03, 0.22, mats.trim, 0, 0, 0));
  const colors = [0xd8cfc0, 0x9bb5a8, 0xc9a98f, 0x8f9bb0];
  for (let i = 0; i < 4; i++) {
    const m = new THREE.MeshStandardMaterial({color: colors[i], roughness: 0.7});
    const b = cyl(0.05, 0.045, 0.16 + (i % 2) * 0.06, m, 12);
    b.position.set(-0.3 + i * 0.2, 0.09 + (i % 2) * 0.03, 0);
    g.add(b);
  }
  return g;
}

export function bicycle(mats) {
  const g = new THREE.Group();
  const frameMat = new THREE.MeshStandardMaterial({color: 0x2f6e6a, roughness: 0.4, metalness: 0.6});
  for (const z of [-0.5, 0.5]) {
    const wheel = new THREE.Mesh(new THREE.TorusGeometry(0.34, 0.035, 8, 26), mats.rubber);
    wheel.rotation.y = Math.PI / 2;
    wheel.position.set(0, 0.35, z);
    g.add(wheel);
  }
  const bar = (a, b) => {
    const len = Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]);
    const m = cyl(0.025, 0.025, len, frameMat, 8);
    m.position.set((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2);
    const dir = new THREE.Vector3(b[0] - a[0], b[1] - a[1], b[2] - a[2]).normalize();
    m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir);
    g.add(m);
  };
  bar([0, 0.35, -0.5], [0, 0.75, 0.1]);
  bar([0, 0.35, 0.5], [0, 0.75, 0.1]);
  bar([0, 0.35, 0.5], [0, 0.6, -0.4]);
  bar([0, 0.75, 0.1], [0, 0.6, -0.4]);
  bar([0, 0.75, 0.1], [0, 0.95, -0.45]);
  g.add(box(0.06, 0.04, 0.28, mats.black, 0, 0.98, -0.45));
  return g;
}

export function tires(mats) {
  const g = new THREE.Group();
  for (let i = 0; i < 3; i++) {
    const t = new THREE.Mesh(new THREE.TorusGeometry(0.32, 0.11, 8, 20), mats.rubber);
    t.rotation.x = Math.PI / 2;
    t.position.y = 0.11 + i * 0.19;
    g.add(t);
  }
  return g;
}

export function paintCans(mats) {
  const g = new THREE.Group();
  const colors = [0x8a5b2a, 0x6b7a52, 0x9a3b2f];
  colors.forEach((c, i) => {
    const m = new THREE.MeshStandardMaterial({color: c, roughness: 0.6, metalness: 0.3});
    const can = cyl(0.14, 0.14, 0.26, m, 16);
    can.position.set((i - 1) * 0.32, 0.13, i === 1 ? 0.12 : 0);
    g.add(can);
    const lid = cyl(0.145, 0.145, 0.02, mats.metal, 18);
    lid.position.set((i - 1) * 0.32, 0.27, i === 1 ? 0.12 : 0);
    g.add(lid);
  });
  return g;
}

export function stepLadder(mats) {
  const g = new THREE.Group();
  for (const s of [-1, 1]) g.add(box(0.05, 1.5, 0.05, mats.metal, s * 0.22, 0.75, 0));
  for (let i = 0; i < 4; i++) g.add(box(0.44, 0.04, 0.16, mats.metal, 0, 0.22 + i * 0.36, 0));
  g.rotation.z = 0.06;
  return g;
}

export function kitchenClutter(mats) {
  const g = new THREE.Group();
  g.add(box(0.42, 0.03, 0.26, mats.wood, -0.5, 0.02, 0));
  const bowl = new THREE.Mesh(new THREE.SphereGeometry(0.14, 16, 10, 0, Math.PI * 2, 0.6, Math.PI / 2), mats.ceramic);
  bowl.position.set(0.35, 0.02, 0);
  g.add(bowl);
  for (let i = 0; i < 3; i++) {
    const f = new THREE.Mesh(
      new THREE.SphereGeometry(0.05, 10, 8),
      new THREE.MeshStandardMaterial({color: [0xd0532e, 0xc9a227, 0x6d8a3a][i], roughness: 0.65}),
    );
    f.position.set(0.3 + i * 0.06, 0.11, (i % 2) * 0.06 - 0.03);
    g.add(f);
  }
  for (let i = 0; i < 3; i++) {
    const jar = cyl(0.06, 0.06, 0.14 + i * 0.04, mats.glass, 14);
    jar.position.set(-0.05 + i * 0.14, 0.07 + i * 0.02, 0.12);
    g.add(jar);
  }
  const kettle = cyl(0.09, 0.11, 0.16, mats.metal, 16);
  kettle.position.set(0.62, 0.08, -0.06);
  g.add(kettle);
  const knob = cyl(0.05, 0.03, 0.06, mats.darkMetal, 12);
  knob.position.set(0.62, 0.19, -0.06);
  g.add(knob);
  const cloth = box(0.22, 0.01, 0.18, mats.fabricLight, -0.85, 0.01, 0.05);
  cloth.rotation.y = 0.3;
  g.add(cloth);
  return g;
}
