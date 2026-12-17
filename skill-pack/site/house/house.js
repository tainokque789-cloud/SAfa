/**
 * house.js — monta a CASA inteira (planta, móveis, luzes) a partir de world.js.
 *
 * Tudo em METROS. A planta está documentada em world.js. As medidas abaixo são
 * a fonte da verdade: se um móvel encostar numa parede, o número muda aqui.
 */

import * as THREE from '../vendor/three.module.js';
import {makeMaterials, makeBear, makePaws, honeyPot, PAL} from './world.js';

export const HOUSE = {
  xMin: -9, xMax: 9, zMin: -7, zMax: 7, h: 2.7, wall: 0.16,
  garage: {xMin: -17, xMax: -9, zMin: -7, zMax: -1, h: 3.0},
  corridor: {xMin: -1.1, xMax: 1.1},
  split: 0.5, // parede que separa (sala|quarto) de (cozinha|banheiro)
};

const box = (w, h, d, mat, x = 0, y = 0, z = 0) => {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
  m.position.set(x, y, z);
  m.castShadow = true;
  m.receiveShadow = true;
  return m;
};

/** Parede com vãos (mesma lógica de world.js, local para não exportar demais). */
function wall(mats, axis, fixed, from, to, height, thickness, openings, mat) {
  const g = new THREE.Group();
  const cuts = [...openings].sort((a, b) => a.at - b.at);
  let cursor = Math.min(from, to);
  const end = Math.max(from, to);
  const push = (a, b, y0, y1) => {
    if (b - a < 0.002 || y1 - y0 < 0.002) return;
    const w = b - a;
    const h = y1 - y0;
    const mid = (a + b) / 2;
    const yMid = (y0 + y1) / 2;
    g.add(axis === 'x' ? box(w, h, thickness, mat, mid, yMid, fixed) : box(thickness, h, w, mat, fixed, yMid, mid));
  };
  for (const o of cuts) {
    const o0 = o.at - o.w / 2;
    const o1 = o.at + o.w / 2;
    const bottom = o.bottom ?? 0;
    const top = o.top ?? 2.05;
    if (o0 > cursor) push(cursor, o0, 0, height);
    if (bottom > 0) push(o0, o1, 0, bottom);
    if (top < height) push(o0, o1, top, height);
    cursor = Math.max(cursor, o1);
  }
  if (cursor < end) push(cursor, end, 0, height);
  return g;
}

function floorSlab(mats, mat, x0, x1, z0, z1, y = 0) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(x1 - x0, 0.1, z1 - z0), mat);
  m.position.set((x0 + x1) / 2, y - 0.05, (z0 + z1) / 2);
  m.receiveShadow = true;
  return m;
}

function ceilingSlab(mats, x0, x1, z0, z1, h) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(x1 - x0, 0.1, z1 - z0), mats.ceiling);
  m.position.set((x0 + x1) / 2, h + 0.05, (z0 + z1) / 2);
  m.receiveShadow = true;
  return m;
}

/** Luminária de teto (plafonier) + luz quente opcional. */
function ceilingLight(mats, x, y, z, intensity = 5, dist = 7) {
  const g = new THREE.Group();
  const disc = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.16, 0.04, 18), mats.paper);
  disc.position.y = -0.02;
  g.add(disc);
  const bulb = new THREE.Mesh(
    new THREE.SphereGeometry(0.1, 12, 10),
    new THREE.MeshBasicMaterial({color: 0xffd9a0}),
  );
  g.add(bulb);
  const l = new THREE.PointLight(0xffb877, intensity, dist, 2);
  l.position.y = -0.12;
  g.add(l);
  g.position.set(x, y, z);
  return g;
}

// ───────────────────────────────────────────────────── o modelo do urso (único)
// O urso é criado UMA vez e reaproveitado (reflexo do espelho usa clone).
function buildBearForMirror(bear, mirrorZ) {
  const clone = bear.clone(true);
  clone.scale.z *= -1; // espelho
  clone.position.set(bear.position.x, bear.position.y, 2 * mirrorZ - bear.position.z);
  clone.rotation.y = bear.rotation.y + Math.PI;
  clone.traverse((o) => {
    if (!o.isMesh) return;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    o.material = mats.map((m) => {
      const c = m.clone();
      c.side = THREE.DoubleSide; // winding invertido pelo scale.z = -1
      return c;
    });
    if (o.material.length === 1) o.material = o.material[0];
    o.castShadow = false;
  });
  return clone;
}

export function buildHouse() {
  const mats = makeMaterials();
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x05070b);
  scene.fog = new THREE.FogExp2(0x05070b, 0.013);

  const H = HOUSE;
  const colliders = [];
  const addColliders = (g) => {
    g.updateMatrixWorld(true);
    g.traverse((o) => {
      if (o.isMesh) colliders.push(new THREE.Box3().setFromObject(o));
    });
  };

  // ── piso e teto por ambiente ──────────────────────────────────────────────
  const sala = {x0: H.xMin, x1: H.corridor.xMin, z0: H.split, z1: H.zMax};
  const quarto = {x0: H.corridor.xMax, x1: H.xMax, z0: H.split, z1: H.zMax};
  const cozinha = {x0: H.xMin, x1: H.corridor.xMin, z0: H.zMin, z1: H.split};
  const banheiro = {x0: H.corridor.xMax, x1: H.xMax, z0: H.zMin, z1: H.split};
  const corredor = {x0: H.corridor.xMin, x1: H.corridor.xMax, z0: H.zMin, z1: H.zMax};

  scene.add(floorSlab(mats, mats.floorWood, sala.x0, sala.x1, sala.z0, sala.z1));
  scene.add(floorSlab(mats, mats.floorWood, quarto.x0, quarto.x1, quarto.z0, quarto.z1));
  scene.add(floorSlab(mats, mats.floorTile, cozinha.x0, cozinha.x1, cozinha.z0, cozinha.z1));
  scene.add(floorSlab(mats, mats.floorBath, banheiro.x0, banheiro.x1, banheiro.z0, banheiro.z1));
  scene.add(floorSlab(mats, mats.floorWood, corredor.x0, corredor.x1, corredor.z0, corredor.z1));
  scene.add(floorSlab(mats, mats.concrete, H.garage.xMin, H.garage.xMax, H.garage.zMin, H.garage.zMax));

  for (const r of [sala, quarto, cozinha, banheiro, corredor]) scene.add(ceilingSlab(mats, r.x0, r.x1, r.z0, r.z1, H.h));
  scene.add(ceilingSlab(mats, H.garage.xMin, H.garage.xMax, H.garage.zMin, H.garage.zMax, H.garage.h));

  // rodapé (dá escala humana ao corredor)
  const skirt = (x0, x1, z0, z1) => {
    const g = new THREE.Group();
    const h = 0.09;
    g.add(box(x1 - x0, h, 0.02, mats.trim, (x0 + x1) / 2, h / 2, z0 + 0.02));
    g.add(box(x1 - x0, h, 0.02, mats.trim, (x0 + x1) / 2, h / 2, z1 - 0.02));
    g.add(box(0.02, h, z1 - z0, mats.trim, x0 + 0.02, h / 2, (z0 + z1) / 2));
    g.add(box(0.02, h, z1 - z0, mats.trim, x1 - 0.02, h / 2, (z0 + z1) / 2));
    return g;
  };
  for (const r of [sala, quarto, cozinha, corredor, banheiro]) scene.add(skirt(r.x0 + 0.02, r.x1 - 0.02, r.z0 + 0.02, r.z1 - 0.02));

  // ── paredes externas ──────────────────────────────────────────────────────
  const T = H.wall;
  const ext = mats.wall;
  // sul (frente): porta de entrada em x=0, janela da sala e do quarto
  const sul = wall(mats, 'x', H.zMax, H.xMin, H.xMax, H.h, T, [
    {at: 0, w: 1.1, top: 2.1},
    {at: -6.2, w: 1.5, bottom: 1.0, top: 2.2},
    {at: 6.2, w: 1.5, bottom: 1.0, top: 2.2},
  ], ext);
  scene.add(sul);
  addColliders(sul);
  // norte: janelas (cozinha e banheiro)
  const norte = wall(mats, 'x', H.zMin, H.xMin, H.xMax, H.h, T, [
    {at: -6.4, w: 1.4, bottom: 1.05, top: 2.2},
    {at: 7.5, w: 1.2, bottom: 1.15, top: 2.2},
    {at: 4.6, w: 1.0, bottom: 1.05, top: 2.2}, // vão do ESPELHO do banheiro
  ], ext);
  scene.add(norte);
  addColliders(norte);
  // oeste: porta da garagem + janela da cozinha
  const oeste = wall(mats, 'z', H.xMin, H.zMin, H.zMax, H.h, T, [
    {at: -4.2, w: 1.1, top: 2.1},
    {at: -1.6, w: 1.3, bottom: 1.05, top: 2.2},
  ], ext);
  scene.add(oeste);
  addColliders(oeste);
  // leste: janela do quarto
  const leste = wall(mats, 'z', H.xMax, H.zMin, H.zMax, H.h, T, [
    {at: 3.4, w: 1.5, bottom: 1.0, top: 2.2},
  ], ext);
  scene.add(leste);
  addColliders(leste);

  // garagem: paredes de concreto
  const gW = wall(mats, 'z', H.garage.xMin, H.garage.zMin, H.garage.zMax, H.garage.h, T, [{at: -4.0, w: 3.4, bottom: 0.05, top: 2.4}], mats.concreteWall);
  const gN = wall(mats, 'x', H.garage.zMin, H.garage.xMin, H.garage.xMax, H.garage.h, T, [], mats.concreteWall);
  const gS = wall(mats, 'x', H.garage.zMax, H.garage.xMin, H.garage.xMax, H.garage.h, T, [], mats.concreteWall);
  for (const g of [gW, gN, gS]) {
    scene.add(g);
    addColliders(g);
  }

  // ── paredes internas ─────────────────────────────────────────────────────
  // parede central z = split (separa sul/norte dos dois lados do corredor)
  const meioW = wall(mats, 'x', H.split, H.xMin, H.corridor.xMin, H.h, T, [{at: -7.6, w: 1.2, top: 2.2}], ext);
  const meioE = wall(mats, 'x', H.split, H.corridor.xMax, H.xMax, H.h, T, [{at: 7.0, w: 1.1, top: 2.1}], ext);
  // paredes do corredor
  const corrW = wall(mats, 'z', H.corridor.xMin, H.zMin, H.zMax, H.h, T, [
    {at: 3.9, w: 1.05, top: 2.1}, // sala
    {at: -4.2, w: 1.05, top: 2.1}, // cozinha
  ], ext);
  const corrE = wall(mats, 'z', H.corridor.xMax, H.zMin, H.zMax, H.h, T, [
    {at: 3.9, w: 1.05, top: 2.1}, // quarto
    {at: -4.2, w: 1.05, top: 2.1}, // banheiro
  ], ext);
  for (const g of [meioW, meioE, corrW, corrE]) {
    scene.add(g);
    addColliders(g);
  }

  // batentes dos vãos (acabamento)
  const frame = (axis, fixed, at, w, h = 2.1) => {
    const g = new THREE.Group();
    if (axis === 'x') {
      g.add(box(w + 0.1, 0.06, T + 0.02, mats.trim, at, h, fixed));
      g.add(box(0.05, h, T + 0.02, mats.trim, at - w / 2, h / 2, fixed));
      g.add(box(0.05, h, T + 0.02, mats.trim, at + w / 2, h / 2, fixed));
    } else {
      g.add(box(T + 0.02, 0.06, w + 0.1, mats.trim, fixed, h, at));
      g.add(box(T + 0.02, h, 0.05, mats.trim, fixed, h / 2, at - w / 2));
      g.add(box(T + 0.02, h, 0.05, mats.trim, fixed, h / 2, at + w / 2));
    }
    return g;
  };
  scene.add(frame('x', H.split, -7.6, 1.2, 2.2));
  scene.add(frame('x', H.split, 7.0, 1.1));
  scene.add(frame('z', H.corridor.xMin, 3.9, 1.05));
  scene.add(frame('z', H.corridor.xMin, -4.2, 1.05));
  scene.add(frame('z', H.corridor.xMax, 3.9, 1.05));
  scene.add(frame('z', H.corridor.xMax, -4.2, 1.05));
  scene.add(frame('z', H.xMin, -4.2, 1.1));
  scene.add(frame('x', H.zMax, 0, 1.1, 2.1));

  // janelas com vidro e a luz fria da rua
  const win = (axis, fixed, at, w, sill, h) => {
    const g = new THREE.Group();
    const glass = new THREE.Mesh(new THREE.PlaneGeometry(w, h), mats.glass);
    glass.rotation.y = axis === 'x' ? 0 : Math.PI / 2;
    glass.position.set(
      axis === 'x' ? at : fixed,
      sill + h / 2,
      axis === 'x' ? fixed : at,
    );
    g.add(glass);
    const glow = new THREE.Mesh(new THREE.PlaneGeometry(w, h), mats.windowLight);
    glow.rotation.y = glass.rotation.y;
    glow.position.copy(glass.position);
    glow.position.z += axis === 'x' ? (fixed > 0 ? -0.05 : 0.05) : 0;
    glow.position.x += axis === 'z' ? (fixed > 0 ? -0.05 : 0.05) : 0;
    g.add(glow);
    for (let i = -1; i <= 1; i++) {
      const bar = axis === 'x'
        ? box(0.05, h, 0.08, mats.trim, at + (i * w) / 2.2, sill + h / 2, fixed)
        : box(0.08, h, 0.05, mats.trim, fixed, sill + h / 2, at + (i * w) / 2.2);
      g.add(bar);
    }
    const sillMesh = axis === 'x'
      ? box(w + 0.16, 0.06, 0.22, mats.trim, at, sill - 0.03, fixed + (fixed > 0 ? -0.08 : 0.08))
      : box(0.22, 0.06, w + 0.16, mats.trim, fixed + (fixed > 0 ? -0.08 : 0.08), sill - 0.03, at);
    g.add(sillMesh);
    return g;
  };
  scene.add(win('x', H.zMax, -6.2, 1.5, 1.0, 1.2));
  scene.add(win('x', H.zMax, 6.2, 1.5, 1.0, 1.2));
  scene.add(win('x', H.zMin, -6.4, 1.4, 1.05, 1.15));
  scene.add(win('x', H.zMin, 7.5, 1.2, 1.15, 1.05));
  scene.add(win('z', H.xMin, -1.6, 1.3, 1.05, 1.15));
  scene.add(win('z', H.xMax, 3.4, 1.5, 1.0, 1.2));

  // ── móveis: SALA ─────────────────────────────────────────────────────────
  const {sofa, coffeeTable, tvWall, shelfUnit, plant, floorLamp, wallArt} = furnitureKit(mats);

  const tv = tvWall();
  tv.position.set(-8.5, 0, 3.6);
  tv.rotation.y = Math.PI / 2;
  scene.add(tv);
  const sf = sofa(2.6);
  sf.position.set(-5.3, 0, 3.6);
  sf.rotation.y = -Math.PI / 2;
  scene.add(sf);
  const ct = coffeeTable();
  ct.position.set(-6.7, 0, 3.6);
  scene.add(ct);
  const rugSala = new THREE.Mesh(new THREE.PlaneGeometry(4.2, 3.2), mats.rug);
  rugSala.rotation.x = -Math.PI / 2;
  rugSala.position.set(-6.4, 0.012, 3.6);
  rugSala.receiveShadow = true;
  scene.add(rugSala);
  const sh = shelfUnit();
  sh.position.set(-8.7, 0, 1.5);
  sh.rotation.y = Math.PI / 2;
  scene.add(sh);
  const pl = plant();
  pl.position.set(-2.0, 0, 6.3);
  scene.add(pl);
  const lamp = floorLamp(null);
  lamp.position.set(-2.3, 0, 2.2);
  scene.add(lamp);
  const lampLight = new THREE.PointLight(0xffb066, 9, 7, 2);
  lampLight.position.set(-2.3, 1.55, 2.2);
  scene.add(lampLight);
  const art1 = wallArt(1.0, 0.7, 0.55);
  art1.position.set(-4.6, 1.7, 6.86);
  scene.add(art1);
  const sh2 = shelfUnit();
  sh2.position.set(-1.45, 0, 5.5);
  sh2.rotation.y = -Math.PI / 2;
  scene.add(sh2);
  const pl2 = plant();
  pl2.position.set(-1.55, 0, 6.55);
  scene.add(pl2);
  const art4 = wallArt(0.7, 0.5, 0.12);
  art4.position.set(-1.02, 1.75, 4.3);
  art4.rotation.y = -Math.PI / 2;
  scene.add(art4);
  const chair1 = kit.armchair(mats);
  chair1.position.set(-6.9, 0, 5.5);
  chair1.rotation.y = Math.PI * 0.92;
  scene.add(chair1);
  const side = kit.sideboard(mats);
  side.position.set(-5.0, 0, 6.55);
  side.rotation.y = Math.PI;
  scene.add(side);
  const curS = kit.curtain(mats, 1.6, 2.0);
  curS.position.set(-6.2, 0, 6.86);
  scene.add(curS);
  const curQ = kit.curtain(mats, 1.6, 2.0);
  curQ.position.set(6.2, 0, 6.86);
  scene.add(curQ);
  const clock = kit.wallClock(mats);
  clock.position.set(-2.6, 1.95, 6.86);
  scene.add(clock);
  const art2 = wallArt(0.6, 0.8, 0.08);
  art2.position.set(-8.86, 1.65, 5.6);
  art2.rotation.y = Math.PI / 2;
  scene.add(art2);

  // ── móveis: COZINHA ──────────────────────────────────────────────────────
  const {kitchenRun, sinkUnit, stove, fridge, kitchenIsland, diningSet} = furnitureKit(mats);
  const run = kitchenRun(3.8);
  run.position.set(-8.6, 0, -3.0);
  run.rotation.y = Math.PI / 2;
  scene.add(run);
  const sink = sinkUnit();
  sink.position.set(-8.42, 0, -1.4);
  sink.rotation.y = Math.PI / 2;
  scene.add(sink);
  const st = stove();
  st.position.set(-8.42, 0, -4.6);
  st.rotation.y = Math.PI / 2;
  scene.add(st);
  const fr = fridge();
  fr.position.set(-8.5, 0, -6.2);
  fr.rotation.y = -Math.PI / 2;
  scene.add(fr);
  const island = kitchenIsland();
  island.position.set(-5.6, 0, -3.2);
  scene.add(island);
  const pot = honeyPot(mats, true);
  pot.position.set(-5.45, 0.965, -3.15);
  pot.scale.setScalar(1.35);
  scene.add(pot);
  const clutter1 = kit.kitchenClutter(mats);
  clutter1.position.set(-8.35, 0.92, -2.9);
  clutter1.rotation.y = Math.PI / 2;
  scene.add(clutter1);
  const clutter2 = kit.kitchenClutter(mats);
  clutter2.position.set(-4.5, 0.99, -3.05);
  clutter2.rotation.y = -Math.PI * 0.55;
  clutter2.scale.setScalar(0.72);
  scene.add(clutter2);
  const dining = diningSet();
  dining.position.set(-4.6, 0, -5.9);
  dining.rotation.y = Math.PI * 0.06;
  scene.add(dining);
  const kitchenPendant = new THREE.Group();
  const cord = new THREE.Mesh(new THREE.CylinderGeometry(0.008, 0.008, 0.7, 6), mats.darkMetal);
  cord.position.y = -0.35;
  kitchenPendant.add(cord);
  const shade = new THREE.Mesh(new THREE.ConeGeometry(0.26, 0.24, 20, 1, true), mats.darkMetal);
  shade.position.y = -0.78;
  kitchenPendant.add(shade);
  const pLamp = new THREE.PointLight(0xffc287, 9, 7, 2);
  pLamp.position.y = -0.9;
  kitchenPendant.add(pLamp);
  kitchenPendant.position.set(-5.6, 2.7, -3.2);
  scene.add(kitchenPendant);

  // ── móveis: QUARTO ───────────────────────────────────────────────────────
  const {bed, nightstand, wardrobe} = furnitureKit(mats);
  const b = bed();
  b.position.set(6.9, 0, 3.6);
  b.rotation.y = -Math.PI / 2;
  scene.add(b);
  const n1 = nightstand(null);
  n1.position.set(6.9, 0, 2.5);
  scene.add(n1);
  const n2 = nightstand(null);
  n2.position.set(6.9, 0, 4.7);
  scene.add(n2);
  const ward = wardrobe();
  ward.position.set(2.2, 0, 6.3);
  ward.rotation.y = Math.PI;
  scene.add(ward);
  const rugQ = new THREE.Mesh(new THREE.PlaneGeometry(3.2, 2.6), mats.rug);
  rugQ.rotation.x = -Math.PI / 2;
  rugQ.position.set(6.6, 0.012, 3.6);
  rugQ.receiveShadow = true;
  scene.add(rugQ);
  const dr = kit.dresser(mats);
  dr.position.set(3.2, 0, 6.6);
  dr.rotation.y = Math.PI;
  scene.add(dr);
  const bench = box(1.2, 0.42, 0.42, mats.fabricLight, 6.9, 0.21, 5.2);
  scene.add(bench);
  const bag = box(0.55, 0.3, 0.24, mats.cabinet, 4.4, 0.15, 6.5);
  bag.rotation.y = 0.4;
  scene.add(bag);
  const art3 = wallArt(0.8, 1.0, 0.02);
  art3.position.set(3.4, 1.7, 0.58); // fora do vão do arco
  scene.add(art3);

  // ── móveis: BANHEIRO ─────────────────────────────────────────────────────
  const {bathtub, toilet, vanity} = furnitureKit(mats);
  const tub = bathtub();
  tub.position.set(7.2, 0, -6.0);
  scene.add(tub);
  const wc = toilet();
  wc.position.set(2.1, 0, -6.4);
  scene.add(wc);
  const van = vanity();
  van.position.set(4.6, 0, -6.62);
  scene.add(van);
  // azulejo até 1,5 m nas paredes do banheiro
  const tileWall = (x0, x1, z0, z1) => {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(x1 - x0, z1 - z0), mats.wallTiled);
    return m;
  };
  const tw1 = tileWall(banheiro.x0 + 0.02, banheiro.x1 - 0.02, 0, 1.5);
  tw1.position.set((banheiro.x0 + banheiro.x1) / 2, 0.75, banheiro.zMin + 0.09);
  scene.add(tw1);
  const tw2 = tileWall(banheiro.z0 + 0.02, banheiro.z1 - 0.02, 0, 1.5);
  tw2.rotation.y = Math.PI / 2;
  tw2.position.set(banheiro.xMax - 0.09, 0.75, (banheiro.z0 + banheiro.z1) / 2);
  scene.add(tw2);

  const shower = kit.showerBox(mats);
  shower.position.set(7.2, 0, -2.6);
  shower.rotation.y = Math.PI;
  scene.add(shower);
  const bshelf = kit.bathroomShelf(mats);
  bshelf.position.set(4.6, 1.4, -6.82);
  scene.add(bshelf);
  const rail = kit.towelRail(mats);
  rail.position.set(2.05, 1.35, -4.6);
  rail.rotation.y = Math.PI / 2;
  scene.add(rail);

  // ESPELHO: vão na parede norte + "mundo atrás do espelho"
  const mirrorZ = H.zMin + 0.02;
  const mirrorGlass = new THREE.Mesh(
    new THREE.PlaneGeometry(1.0, 1.15),
    new THREE.MeshStandardMaterial({
      color: 0x93a7b1, roughness: 0.05, metalness: 0.9,
      transparent: true, opacity: 0.55,
    }),
  );
  mirrorGlass.position.set(4.6, 1.62, mirrorZ + 0.02);
  scene.add(mirrorGlass);
  const mirrorFrame = new THREE.Group();
  mirrorFrame.add(box(1.12, 0.05, 0.05, mats.trim, 0, -0.6, 0));
  mirrorFrame.add(box(1.12, 0.05, 0.05, mats.trim, 0, 0.6, 0));
  mirrorFrame.add(box(0.05, 1.25, 0.05, mats.trim, -0.55, 0, 0));
  mirrorFrame.add(box(0.05, 1.25, 0.05, mats.trim, 0.55, 0, 0));
  mirrorFrame.position.set(4.6, 1.62, mirrorZ + 0.04);
  scene.add(mirrorFrame);
  // fundo do "mundo do espelho" (não se vê o vazio lá fora)
  const mirrorRoom = new THREE.Group();
  const mrMat = new THREE.MeshStandardMaterial({color: 0x2b3238, roughness: 0.95});
  mirrorRoom.add(box(4.2, 3.0, 0.1, mrMat, 4.6, 1.5, H.zMin - 1.45)); // fundo
  mirrorRoom.add(box(0.1, 3.0, 1.6, mrMat, 2.55, 1.5, H.zMin - 0.75)); // lateral
  mirrorRoom.add(box(0.1, 3.0, 1.6, mrMat, 6.65, 1.5, H.zMin - 0.75));
  mirrorRoom.add(box(4.2, 0.1, 1.6, mrMat, 4.6, 2.9, H.zMin - 0.75)); // teto
  mirrorRoom.add(box(4.2, 0.1, 1.6, mrMat, 4.6, 0.05, H.zMin - 0.75)); // piso
  scene.add(mirrorRoom);

  // ── móveis: GARAGEM ──────────────────────────────────────────────────────
  const {car, workbench, shelfRack} = furnitureKit(mats);
  const c = car();
  c.position.set(-13.0, 0, -4.2);
  c.rotation.y = Math.PI / 2;
  scene.add(c);
  const wb = workbench();
  wb.position.set(-16.3, 0, -2.2);
  wb.rotation.y = Math.PI / 2;
  scene.add(wb);
  const rack = shelfRack();
  rack.position.set(-16.2, 0, -6.2);
  rack.rotation.y = Math.PI / 2;
  scene.add(rack);
  const bike = kit.bicycle(mats);
  bike.position.set(-11.0, 0, -6.2);
  bike.rotation.y = Math.PI * 0.5;
  scene.add(bike);
  const t1 = kit.tires(mats);
  t1.position.set(-16.4, 0, -4.4);
  scene.add(t1);
  const paints = kit.paintCans(mats);
  paints.position.set(-16.1, 0.9, -2.2);
  scene.add(paints);
  const ladder = kit.stepLadder(mats);
  ladder.position.set(-14.9, 0, -6.5);
  scene.add(ladder);

  // porta de garagem (seccionada, fechada)
  const doorG = new THREE.Group();
  for (let i = 0; i < 6; i++) {
    const panel = box(0.06, 0.38, 3.3, mats.metal, 0, 0.22 + i * 0.4, 0);
    doorG.add(panel);
  }
  doorG.position.set(H.garage.xMin + 0.02, 0, -4.0);
  scene.add(doorG);

  const hall = kit.sideboard(mats);
  hall.position.set(-0.98, 0, 1.2);
  hall.rotation.y = Math.PI / 2;
  hall.scale.setScalar(0.72);
  scene.add(hall);
  const hallArt = kit.wallArt(mats, 0.5, 0.7, 0.42);
  hallArt.position.set(1.02, 1.75, 1.2);
  hallArt.rotation.y = -Math.PI / 2;
  scene.add(hallArt);

  // ── luzes ────────────────────────────────────────────────────────────────
  const hemi = new THREE.HemisphereLight(0x4b5d76, 0x17140f, 1.15);
  scene.add(hemi);
  const moon = new THREE.DirectionalLight(0x9fc4ff, 0.65);
  moon.position.set(-14, 12, 14);
  moon.castShadow = false;
  scene.add(moon);

  // corredor (3 pontos) + salas
  // Corredor: 2 plafoniers (antes 3) — o resto é spill das salas
  scene.add(ceilingLight(mats, 0, H.h - 0.02, 4.6, 8, 9));
  scene.add(ceilingLight(mats, 0, H.h - 0.02, -3.4, 8, 9));
  scene.add(ceilingLight(mats, -5.6, H.h - 0.02, 4.2, 18, 13));  // sala
  scene.add(ceilingLight(mats, -6.2, H.h - 0.02, -4.2, 10, 10)); // cozinha
  scene.add(ceilingLight(mats, 5.8, H.h - 0.02, 4.4, 10, 10));   // quarto
  scene.add(ceilingLight(mats, 5.6, H.h - 0.02, -3.4, 9, 9));    // banheiro
  scene.add(ceilingLight(mats, -13, H.garage.h - 0.1, -4.0, 16, 15)); // garagem

  // ── urso (o corpo de quem assiste) + reflexo no espelho ──────────────────
  const bear = makeBear({height: 1.95});
  bear.position.set(4.55, 0, -5.85);
  bear.rotation.y = Math.PI; // de frente para o espelho
  bear.visible = false; // em primeira pessoa o urso é QUEM ASSISTE
  scene.add(bear);
  const bearReflection = buildBearForMirror(bear, mirrorZ);
  scene.add(bearReflection);

  // patas em primeira pessoa (entram na câmera)
  const paws = makePaws();
  scene.add(paws);

  return {
    scene, mats, colliders, bear, bearReflection, paws, pot,
    rooms: {
      sala, quarto, cozinha, banheiro, corredor,
      garagem: {x0: H.garage.xMin, x1: H.garage.xMax, z0: H.garage.zMin, z1: H.garage.zMax},
    },
    labels: [
      {name: 'corredor', box: [corredor.x0, corredor.z0, corredor.x1, corredor.z1]},
      {name: 'sala', box: [sala.x0, sala.z0, sala.x1, sala.z1]},
      {name: 'cozinha', box: [cozinha.x0, cozinha.z0, cozinha.x1, cozinha.z1]},
      {name: 'quarto', box: [quarto.x0, quarto.z0, quarto.x1, quarto.z1]},
      {name: 'banheiro', box: [banheiro.x0, banheiro.z0, banheiro.x1, banheiro.z1]},
      {name: 'garagem', box: [H.garage.xMin, H.garage.zMin, H.garage.xMax, H.garage.zMax]},
    ],
  };
}

/** Importa o kit de móveis de world.js (uma vez só, para não duplicar código). */
function furnitureKit(mats) {
  // reexportado de world.js — import dinâmico não funcionaria offline, então
  // world.js é importado no topo do módulo e este kit existe só para legibilidade
  return {
    sofa: (w) => kit.sofa(mats, w),
    coffeeTable: () => kit.coffeeTable(mats),
    tvWall: () => kit.tvWall(mats),
    shelfUnit: () => kit.shelfUnit(mats),
    plant: () => kit.plant(mats),
    floorLamp: () => kit.floorLamp(mats, null),
    wallArt: (w, h, hue) => kit.wallArt(mats, w, h, hue),
    kitchenRun: (len) => kit.kitchenRun(mats, len),
    sinkUnit: () => kit.sinkUnit(mats),
    stove: () => kit.stove(mats),
    fridge: () => kit.fridge(mats),
    kitchenIsland: () => kit.kitchenIsland(mats),
    diningSet: () => kit.diningSet(mats),
    bed: () => kit.bed(mats),
    nightstand: () => kit.nightstand(mats, null),
    wardrobe: () => kit.wardrobe(mats),
    bathtub: () => kit.bathtub(mats),
    toilet: () => kit.toilet(mats),
    vanity: () => kit.vanity(mats),
    car: () => kit.car(mats),
    workbench: () => kit.workbench(mats),
    shelfRack: () => kit.shelfRack(mats),
  };
}

import * as kit from './world.js';
