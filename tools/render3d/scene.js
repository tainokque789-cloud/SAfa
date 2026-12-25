// Cena 3D: "Oficina Cyberpunk — conserto de 47 segundos" (Three.js, PBR, sombras, neblina)
import * as THREE from 'three';
import { RoomEnvironment } from '/node_modules/three/examples/jsm/environments/RoomEnvironment.js';

const canvas = document.getElementById('c');
const capEl = document.getElementById('cap');

const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1);
renderer.setSize(1080, 1920, false);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.0;
renderer.outputColorSpace = THREE.SRGBColorSpace;

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x06080f);
scene.fog = new THREE.FogExp2(0x0c1428, 0.05);
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;

const camera = new THREE.PerspectiveCamera(38, 1080 / 1920, 0.05, 80);

// ---------- utilidades determinísticas ----------
let seed = 20261225;
function rnd() { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; }
const rr = (a, b) => a + (b - a) * rnd();
function hash1(x) { const s = Math.sin(x * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); }
const smooth = u => u * u * (3 - 2 * u);
function easeBack(u) { const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(u - 1, 3) + c1 * Math.pow(u - 1, 2); }
// trilho de keyframes [[t, valor, easing?]] com easing: smooth | lin | back | hold
function kf(track, t) {
  if (t <= track[0][0]) return track[0][1];
  for (let i = 0; i < track.length - 1; i++) {
    const a = track[i], b = track[i + 1];
    if (t <= b[0]) {
      let u = (t - a[0]) / (b[0] - a[0]);
      const e = b[2] || 'smooth';
      if (e === 'lin') { /* linear */ } else if (e === 'back') u = easeBack(u); else if (e === 'hold') u = 0; else u = smooth(u);
      return a[1] + (b[1] - a[1]) * u;
    }
  }
  return track[track.length - 1][1];
}

function canvasTex(w, h, draw, rep = null) {
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  const g = c.getContext('2d'); draw(g, w, h);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8;
  if (rep) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(rep[0], rep[1]); }
  return t;
}
const M = (o) => new THREE.MeshStandardMaterial(Object.assign({ roughness: 0.6, metalness: 0.1, envMapIntensity: 0.35 }, o));
const MP = (o) => new THREE.MeshPhysicalMaterial(Object.assign({ roughness: 0.5, envMapIntensity: 0.45 }, o));
function add(mesh, parent = scene, cast = true, recv = true) { mesh.castShadow = cast; mesh.receiveShadow = recv; parent.add(mesh); return mesh; }
function box(w, h, d, mat, x, y, z, parent = scene, cast = true) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat); m.position.set(x, y, z); return add(m, parent, cast);
}
function cyl(rt, rb, h, mat, x, y, z, parent = scene, seg = 28) {
  const m = new THREE.Mesh(new THREE.CylinderGeometry(rt, rb, h, seg), mat); m.position.set(x, y, z); return add(m, parent);
}

// ---------- texturas procedurais ----------
const floorTex = canvasTex(1024, 1024, (g, w, h) => {
  g.fillStyle = '#1b1f2b'; g.fillRect(0, 0, w, h);
  for (let i = 0; i < 260; i++) {
    const x = rnd() * w, y = rnd() * h, r = rr(20, 160);
    const gr = g.createRadialGradient(x, y, 0, x, y, r);
    gr.addColorStop(0, rnd() < 0.5 ? 'rgba(0,0,0,0.30)' : 'rgba(90,100,125,0.10)');
    gr.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = gr; g.fillRect(x - r, y - r, 2 * r, 2 * r);
  }
  g.strokeStyle = 'rgba(4,5,9,0.75)'; g.lineWidth = 2;
  for (let i = 0; i < 46; i++) {
    let x = rnd() * w, y = rnd() * h; g.beginPath(); g.moveTo(x, y);
    for (let k = 0; k < 6; k++) { x += rr(-60, 60); y += rr(-60, 60); g.lineTo(x, y); }
    g.stroke();
  }
  for (let i = 0; i < 7; i++) {
    const x = rnd() * w; const gr = g.createLinearGradient(x, 0, x + 60, 0);
    gr.addColorStop(0, 'rgba(255,40,200,0)'); gr.addColorStop(0.5, 'rgba(255,40,200,0.12)'); gr.addColorStop(1, 'rgba(255,40,200,0)');
    g.fillStyle = gr; g.fillRect(x, 0, 60, h);
  }
}, [5, 5]);
const wallTex = canvasTex(512, 512, (g, w, h) => {
  g.fillStyle = '#222838'; g.fillRect(0, 0, w, h);
  for (let x = 0; x < w; x += 128) { g.fillStyle = '#141824'; g.fillRect(x, 0, 6, h); }
  for (let y = 0; y < h; y += 170) { g.fillStyle = '#171c28'; g.fillRect(0, y, w, 4); }
  for (let i = 0; i < 30; i++) { const x = rnd() * w, y = rnd() * h, r = rr(10, 50); const gr = g.createRadialGradient(x, y, 0, x, y, r); gr.addColorStop(0, 'rgba(130,70,35,0.18)'); gr.addColorStop(1, 'rgba(130,70,35,0)'); g.fillStyle = gr; g.fillRect(x - r, y - r, 2 * r, 2 * r); }
  g.fillStyle = '#0c0f16'; for (let x = 20; x < w; x += 128) for (let y = 20; y < h; y += 170) { g.beginPath(); g.arc(x, y, 3, 0, 7); g.fill(); }
}, [1.2, 1.2]);
const bldgTex = canvasTex(256, 512, (g, w, h) => {
  g.fillStyle = '#0d1322'; g.fillRect(0, 0, w, h);
  for (let y = 10; y < h - 10; y += 18) for (let x = 8; x < w - 8; x += 16) {
    if (rnd() < 0.33) { const r = rnd(); g.fillStyle = r < 0.45 ? '#ffd27a' : (r < 0.75 ? '#3fe6ff' : '#ff3fd0'); g.fillRect(x, y, 8, 10); }
  }
});
function signTex(col) {
  return canvasTex(512, 160, (g, w, h) => {
    g.fillStyle = '#050208'; g.fillRect(0, 0, w, h);
    g.strokeStyle = col; g.shadowColor = col; g.shadowBlur = 26; g.lineCap = 'round';
    g.lineWidth = 10; g.strokeRect(14, 14, w - 28, h - 28);
    g.lineWidth = 13;
    for (let i = 0; i < 5; i++) { const x = 70 + i * 90; g.beginPath(); g.moveTo(x, 36 + rnd() * 20); g.lineTo(x + rr(-22, 22), 124 - rnd() * 26); g.stroke(); }
    g.beginPath(); g.arc(w / 2, h / 2, 24, 0, Math.PI * 2); g.stroke();
  });
}
const radialTex = canvasTex(128, 128, (g, w, h) => {
  const gr = g.createRadialGradient(w / 2, h / 2, 0, w / 2, h / 2, w / 2);
  gr.addColorStop(0, 'rgba(255,255,255,1)'); gr.addColorStop(0.3, 'rgba(255,255,255,0.35)'); gr.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = gr; g.fillRect(0, 0, w, h);
});
const shadowTex = canvasTex(128, 128, (g, w, h) => {
  const gr = g.createRadialGradient(w / 2, h / 2, 0, w / 2, h / 2, w / 2);
  gr.addColorStop(0, 'rgba(0,0,0,0.85)'); gr.addColorStop(0.45, 'rgba(0,0,0,0.5)'); gr.addColorStop(1, 'rgba(0,0,0,0)');
  g.fillStyle = gr; g.fillRect(0, 0, w, h);
});

// ---------- luzes: key, fill, rim ----------
scene.add(new THREE.HemisphereLight(0x3c5aa0, 0x140c1a, 0.45));
const key = new THREE.DirectionalLight(0xfff0dc, 2.8);
key.position.set(2.5, 5, 4.5); key.target.position.set(0, 1, -0.8);
key.castShadow = true; key.shadow.mapSize.set(1024, 1024);
Object.assign(key.shadow.camera, { left: -3.5, right: 3.5, top: 3.5, bottom: -1.5, near: 0.5, far: 20 });
key.shadow.bias = -0.0004; key.shadow.normalBias = 0.02;
scene.add(key, key.target);
const fill = new THREE.PointLight(0x6aa6ff, 7, 0, 2); fill.position.set(-3, 2.4, 3.2); scene.add(fill);
const rimC = new THREE.SpotLight(0x00e5ff, 70, 0, 0.55, 0.5, 2); rimC.position.set(-2.6, 2.9, -3.4);
rimC.target.position.set(-0.3, 1.2, -0.8); scene.add(rimC, rimC.target);
const rimM = new THREE.SpotLight(0xff2bd6, 70, 0, 0.55, 0.5, 2); rimM.position.set(3.2, 2.9, -3.2);
rimM.target.position.set(1.5, 1.2, -0.5); scene.add(rimM, rimM.target);
const neonM = new THREE.PointLight(0xff2bd6, 6, 0, 2); neonM.position.set(-1.2, 3.0, -5.3); scene.add(neonM);
const neonC = new THREE.PointLight(0x00e5ff, 5, 0, 2); neonC.position.set(3.9, 3.2, -5.3); scene.add(neonC);
const lampL = new THREE.PointLight(0xffb070, 5, 0, 2); lampL.position.set(0.9, 2.4, -1.4); scene.add(lampL);
const droneL = new THREE.PointLight(0x00e5ff, 0.6, 0, 2); scene.add(droneL);

// ---------- cenário: sala, paredes com janela, chão molhado ----------
const floor = add(new THREE.Mesh(new THREE.PlaneGeometry(16, 16), M({ map: floorTex, roughness: 0.32, metalness: 0.25, envMapIntensity: 0.6 })), scene, false, true);
floor.rotation.x = -Math.PI / 2; floor.position.set(0, 0, -3);
const wallShape = new THREE.Shape();
wallShape.moveTo(-7, -0.5); wallShape.lineTo(7, -0.5); wallShape.lineTo(7, 4.2); wallShape.lineTo(-7, 4.2); wallShape.closePath();
const hole = new THREE.Path(); hole.moveTo(1.2, 1.9); hole.lineTo(3.6, 1.9); hole.lineTo(3.6, 3.7); hole.lineTo(1.2, 3.7); hole.closePath();
wallShape.holes.push(hole);
const backWall = add(new THREE.Mesh(new THREE.ShapeGeometry(wallShape), M({ map: wallTex, roughness: 0.8 })), scene, false, true);
backWall.position.z = -6;
const leftWall = add(new THREE.Mesh(new THREE.PlaneGeometry(16, 4.7), M({ map: wallTex, roughness: 0.8 })), scene, false, true);
leftWall.position.set(-4.5, 2.1, -3); leftWall.rotation.y = Math.PI / 2;
const rightWall = add(new THREE.Mesh(new THREE.PlaneGeometry(16, 4.7), M({ map: wallTex, roughness: 0.8 })), scene, false, true);
rightWall.position.set(4.5, 2.1, -3); rightWall.rotation.y = -Math.PI / 2;
const ceiling = add(new THREE.Mesh(new THREE.PlaneGeometry(16, 16), M({ color: 0x0d1019, roughness: 0.9 })), scene, false, false);
ceiling.rotation.x = Math.PI / 2; ceiling.position.set(0, 4.2, -3);

// fundo: skyline com neblina atrás da janela (plano de fundo)
const skyline = new THREE.Group(); scene.add(skyline); skyline.position.z = -13;
for (let i = 0; i < 46; i++) {
  const bw = rr(1.2, 3.2), bh = rr(3, 13), x = -14 + i * 0.7 + rr(-0.3, 0.3);
  const bt = bldgTex.clone(); bt.needsUpdate = true; bt.repeat.set(Math.max(1, bw / 1.5), Math.max(1, bh / 3)); bt.wrapS = bt.wrapT = THREE.RepeatWrapping;
  const bm = new THREE.Mesh(new THREE.BoxGeometry(bw, bh, 1.5), M({ map: bt, emissiveMap: bt, emissive: 0xffffff, emissiveIntensity: 0.9, roughness: 0.7 }));
  bm.position.set(x, bh / 2 - 0.5, rr(-3, 2)); skyline.add(bm);
}

// sinais de neon na parede (magenta e ciano) + halos
const signM = add(new THREE.Mesh(new THREE.PlaneGeometry(1.4, 0.44), new THREE.MeshStandardMaterial({ map: signTex('#ff2bd6'), emissiveMap: signTex('#ff2bd6'), emissive: 0xffffff, emissiveIntensity: 1.6 })), scene, false, false);
signM.position.set(-1.2, 3.0, -5.96);
const signC = add(new THREE.Mesh(new THREE.PlaneGeometry(1.1, 0.34), new THREE.MeshStandardMaterial({ map: signTex('#00e5ff'), emissiveMap: signTex('#00e5ff'), emissive: 0xffffff, emissiveIntensity: 1.6 })), scene, false, false);
signC.position.set(3.9, 3.2, -5.96);
for (const [x, y, col] of [[-1.2, 3.0, 0xff2bd6], [3.9, 3.2, 0x00e5ff]]) {
  const gl = new THREE.Sprite(new THREE.SpriteMaterial({ map: radialTex, color: col, transparent: true, opacity: 0.45, blending: THREE.AdditiveBlending, depthWrite: false }));
  gl.position.set(x, y, -5.8); gl.scale.set(2.8, 1.6, 1); scene.add(gl);
}

// poças refletoras
for (const [x, z, r] of [[-1.5, 0.6, 0.7], [2.2, 1.0, 0.9], [0.6, -1.2, 0.6], [-2.6, -1.0, 0.8], [3.0, -2.6, 1.1]]) {
  const p = new THREE.Mesh(new THREE.CircleGeometry(r, 48), MP({ color: 0x0a1a2c, metalness: 0.7, roughness: 0.05, transparent: true, opacity: 0.85 }));
  p.rotation.x = -Math.PI / 2; p.position.set(x, 0.004, z); p.receiveShadow = true; scene.add(p);
}

// ---------- props: bancada, monitor, drone-peças, prateleiras, caixas, barris, canos, cabos, lâmpada, ventilador, banco, banquinho ----------
const steel = MP({ color: 0x3a414d, metalness: 0.75, roughness: 0.38, envMapIntensity: 0.8 });
const darkSteel = MP({ color: 0x1d222b, metalness: 0.6, roughness: 0.5, envMapIntensity: 0.6 });
const cardboard = M({ color: 0x7d5e3c, roughness: 0.9 });
const cardboard2 = M({ color: 0x5c4730, roughness: 0.9 });
const redPaint = MP({ color: 0x8c1d1d, metalness: 0.2, roughness: 0.45 });
const rust = M({ color: 0x5a3320, metalness: 0.4, roughness: 0.75 });

// bancada (1)
const bench = new THREE.Group(); scene.add(bench); bench.position.set(0.5, 0, -1.9);
box(2.6, 0.06, 0.9, steel, 0, 0.93, 0, bench);
for (const [x, z] of [[-1.25, -0.38], [1.25, -0.38], [-1.25, 0.38], [1.25, 0.38]]) box(0.06, 0.9, 0.06, darkSteel, x, 0.45, z, bench);
box(0.9, 0.25, 0.8, darkSteel, -0.6, 0.78, 0, bench); // gaveteiro (2)
box(0.4, 0.16, 0.22, redPaint, 1.0, 1.02, -0.25, bench); // caixa de ferramentas vermelha (3)
box(0.2, 0.06, 0.1, M({ color: 0x1e2a3a, roughness: 0.4 }), -0.7, 1.0, -0.2, bench); // bateria (4)
cyl(0.12, 0.12, 0.05, M({ color: 0x0b0b0d }), 0.2, 1.0, 0.15, bench); // rolo de cabo (4b)
box(0.3, 0.02, 0.22, M({ color: 0xc8c8c0, roughness: 0.9 }), -0.2, 0.99, -0.05, bench); // papéis

// monitor com cronômetro emissivo (5)
const monCv = document.createElement('canvas'); monCv.width = 512; monCv.height = 300;
const monG = monCv.getContext('2d'); const monTex = new THREE.CanvasTexture(monCv); monTex.colorSpace = THREE.SRGBColorSpace;
const monMat = new THREE.MeshStandardMaterial({ map: monTex, emissiveMap: monTex, emissive: 0xffffff, emissiveIntensity: 1.25, roughness: 0.2 });
function drawMon(sec) {
  monG.fillStyle = '#03080d'; monG.fillRect(0, 0, 512, 300);
  monG.fillStyle = '#00e5ff'; monG.fillRect(0, 0, 512, 44);
  monG.fillStyle = '#03080d'; monG.font = 'bold 26px DJ'; monG.fillText('DRONE-07  DIAG', 14, 33);
  monG.fillStyle = '#00e5ff'; monG.font = 'bold 150px DJ'; monG.textAlign = 'center';
  monG.fillText('00:' + String(sec).padStart(2, '0'), 256, 196);
  monG.fillStyle = 'rgba(0,229,255,0.25)'; monG.fillRect(30, 236, 452, 18);
  monG.fillStyle = '#ff2bd6'; monG.fillRect(30, 236, 452 * (sec / 47), 18); monG.textAlign = 'left';
  monTex.needsUpdate = true;
}
drawMon(47);
box(0.72, 0.44, 0.04, darkSteel, 1.0, 1.24, -2.2, scene, true);
const monScreen = new THREE.Mesh(new THREE.PlaneGeometry(0.66, 0.38), monMat); monScreen.position.set(1.0, 1.24, -2.177); scene.add(monScreen);
box(0.06, 0.2, 0.06, darkSteel, 1.0, 1.06, -2.2); box(0.26, 0.02, 0.18, darkSteel, 1.0, 0.97, -2.2);

// prateleiras com caixas (6) na parede esquerda
for (const y of [1.0, 1.6, 2.2]) box(2.2, 0.05, 0.5, steel, -2.7, y, -5.7);
for (const [x, y, s] of [[-3.6, 1.12, 0.3], [-3.2, 1.12, 0.26], [-2.4, 1.12, 0.34], [-3.4, 1.72, 0.28], [-2.5, 1.72, 0.22], [-3.0, 2.32, 0.3]]) {
  box(s, s * 0.8, s * 0.9, rr(0, 1) < 0.5 ? cardboard : cardboard2, x, y + s * 0.4, -5.7);
}
// caixas empilhadas no chão (7)
for (const [x, y, z, s] of [[2.8, 0.25, -4.6, 0.5], [3.3, 0.25, -4.4, 0.45], [2.9, 0.75, -4.6, 0.4]]) box(s, s, s, cardboard, x, y, z);
// barris (8)
for (const [x, z] of [[-3.0, -4.4], [-2.4, -4.9]]) { cyl(0.32, 0.32, 0.9, rust, x, 0.45, z); cyl(0.33, 0.33, 0.03, darkSteel, x, 0.25, z); cyl(0.33, 0.33, 0.03, darkSteel, x, 0.7, z); }
// canos no teto (9)
const pipeMat = M({ color: 0x2b313c, metalness: 0.7, roughness: 0.4 });
const pipe = cyl(0.07, 0.07, 9, pipeMat, 0, 3.95, -5.6); pipe.rotation.z = Math.PI / 2;
const pipe2 = cyl(0.05, 0.05, 4.4, pipeMat, -3.9, 2.5, -5.6);
// cabos (10)
const cableCols = [0x101216, 0x00b8d0, 0xd81bb0];
[[-1.0, 3.9, -5.5, 0.35], [-0.5, 3.9, -5.5, -0.25], [0.2, 3.9, -5.6, 0.1]].forEach(([x, y, z, bulge], i) => {
  const curve = new THREE.CatmullRomCurve3([
    new THREE.Vector3(x, y, z), new THREE.Vector3(x + bulge, y - 0.8, z + 0.6),
    new THREE.Vector3(x - bulge * 0.5, y - 1.9, z + 1.1), new THREE.Vector3(x + 0.3, 1.9 + i * 0.1, -2.6)]);
  const tube = new THREE.Mesh(new THREE.TubeGeometry(curve, 80, 0.018, 8, false), M({ color: cableCols[i], roughness: 0.5 }));
  add(tube);
});
// lâmpada pendurada (11)
const lampShade = new THREE.Mesh(new THREE.ConeGeometry(0.22, 0.2, 32, 1, true), M({ color: 0x20242e, side: THREE.DoubleSide, metalness: 0.5 }));
lampShade.position.set(0.9, 2.55, -1.4); lampShade.rotation.x = Math.PI; scene.add(lampShade);
cyl(0.004, 0.004, 1.4, M({ color: 0x111111 }), 0.9, 3.5, -1.4);
const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.06, 16, 12), new THREE.MeshStandardMaterial({ color: 0xffe0b0, emissive: 0xffb070, emissiveIntensity: 3 })); bulb.position.set(0.9, 2.45, -1.4); scene.add(bulb);
// ventilador de teto na parede (12)
const fan = new THREE.Group(); fan.position.set(-3.6, 3.3, -5.95); scene.add(fan);
cyl(0.22, 0.22, 0.12, darkSteel, 0, 0, 0.05, fan).rotation.x = Math.PI / 2;
const fanBlades = new THREE.Group(); fan.add(fanBlades);
for (let i = 0; i < 4; i++) { const b = box(0.5, 0.06, 0.02, M({ color: 0x3a3f4a, metalness: 0.5 }), 0.25, 0, 0.1, fanBlades); b.rotation.z = i * Math.PI / 2; }
// banquinho e lixeira (13, 14)
cyl(0.22, 0.22, 0.06, cardboard2, 0.9, 0.62, -0.15); cyl(0.03, 0.03, 0.6, darkSteel, 0.9, 0.3, -0.15);
cyl(0.2, 0.18, 0.5, darkSteel, 2.5, 0.25, -2.8);
// vapor de respiro de ventilação (15)
const steam = [];
for (const [x, z] of [[-2.1, -5.2], [0.4, -5.6], [2.6, -5.5]]) {
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: radialTex, color: 0x9fd8ff, transparent: true, opacity: 0.12, depthWrite: false, blending: THREE.AdditiveBlending }));
  s.position.set(x, 2.0, z); s.scale.set(1.1, 1.1, 1); scene.add(s); steam.push({ s, x, z });
}
// tapete de respingo/lixo no chão (16)
const sheet = new THREE.Mesh(new THREE.PlaneGeometry(0.9, 0.6), M({ color: 0x9a9a92, roughness: 0.95 })); sheet.rotation.x = -Math.PI / 2; sheet.rotation.z = 0.4; sheet.position.set(-1.8, 0.005, 0.1); sheet.receiveShadow = true; scene.add(sheet);

// ---------- drone ----------
const drone = new THREE.Group(); scene.add(drone);
const droneMat = MP({ color: 0x7f8a98, metalness: 0.85, roughness: 0.28, envMapIntensity: 1.0 });
const dBody = new THREE.Mesh(new THREE.SphereGeometry(0.16, 40, 24), droneMat); dBody.scale.set(1, 0.42, 1); add(dBody, drone);
const dEye = new THREE.Mesh(new THREE.SphereGeometry(0.04, 20, 16), new THREE.MeshStandardMaterial({ color: 0x00e5ff, emissive: 0x00e5ff, emissiveIntensity: 3 }));
dEye.position.set(0, -0.01, 0.15); drone.add(dEye);
box(0.1, 0.04, 0.12, darkSteel, 0, -0.08, 0, drone); // bateria
const rotors = [];
for (const sx of [1, -1]) for (const sz of [1, -1]) {
  const cx = sx * 0.14, cz = sz * 0.14;
  cyl(0.035, 0.035, 0.03, darkSteel, cx, 0.04, cz, drone);
  const rg = new THREE.Group(); rg.position.set(cx, 0.08, cz); drone.add(rg); rotors.push(rg);
  box(0.24, 0.005, 0.02, M({ color: 0x222831, roughness: 0.5 }), 0, 0, 0, rg);
  box(0.02, 0.005, 0.24, M({ color: 0x222831, roughness: 0.5 }), 0, 0, 0, rg);
}
box(0.4, 0.02, 0.03, darkSteel, 0, 0.03, 0, drone).rotation.y = Math.PI / 4;
box(0.4, 0.02, 0.03, darkSteel, 0, 0.03, 0, drone).rotation.y = -Math.PI / 4;
drone.scale.setScalar(1.25);

// ---------- chuva em camadas (primeiro plano) ----------
const RAIN_N = 280;
const rain = new THREE.InstancedMesh(new THREE.BoxGeometry(0.008, 0.5, 0.008), new THREE.MeshBasicMaterial({ color: 0xa8dcff, transparent: true, opacity: 0.12, depthWrite: false }), RAIN_N);
const rainData = [];
for (let i = 0; i < RAIN_N; i++) rainData.push({ x: rr(-2.6, 2.6), y0: rr(0, 4.2), z: rr(-1.0, 2.2) });
scene.add(rain);
const dummy = new THREE.Object3D();

// ---------- faíscas (partículas balísticas) ----------
const SP_MAX = 240;
const spPos = new Float32Array(SP_MAX * 3);
const spGeo = new THREE.BufferGeometry(); spGeo.setAttribute('position', new THREE.BufferAttribute(spPos, 3));
const sparks = new THREE.Points(spGeo, new THREE.PointsMaterial({ color: 0xffb040, size: 0.03, transparent: true, opacity: 0.95, blending: THREE.AdditiveBlending, depthWrite: false }));
scene.add(sparks);
const particles = [];
function addBurst(t0, p, n, speed, life = 0.9, col = 0xffb040) {
  for (let i = 0; i < n; i++) {
    const th = rr(0, Math.PI * 2), ph = rr(0.1, 1.3);
    const sp = speed * rr(0.4, 1.0);
    particles.push({ t0, life, p: [p[0], p[1], p[2]], v: [Math.cos(th) * Math.sin(ph) * sp, Math.cos(ph) * sp * 0.9 + 0.5, Math.sin(th) * Math.sin(ph) * sp] });
  }
}
addBurst(0.0, [0.45, 1.45, 0.4], 70, 2.6);
addBurst(10.0, [0.45, 1.2, 0.4], 40, 2.2, 0.6);
addBurst(14.82, [0.45, 1.28, 0.4], 36, 1.6, 0.7);
while (particles.length < SP_MAX) particles.push({ t0: 1e9, life: 1, p: [0, -50, 0], v: [0, 0, 0] });

// ---------- personagens: stickmen 3D ----------
const mecMat = MP({ color: 0x0d0e12, roughness: 0.6, clearcoat: 0.25, clearcoatRoughness: 0.5, envMapIntensity: 0.5 });
const cliMat = MP({ color: 0xeeeeea, roughness: 0.22, clearcoat: 0.8, clearcoatRoughness: 0.15, envMapIntensity: 0.6 });
const cyanGlow = new THREE.MeshStandardMaterial({ color: 0x00e5ff, emissive: 0x00e5ff, emissiveIntensity: 2.6 });
const eyeWhite = new THREE.MeshStandardMaterial({ color: 0xffffff, emissive: 0xffffff, emissiveIntensity: 2.2 });
const capMat = MP({ color: 0xff2bd6, roughness: 0.45, clearcoat: 0.4 });
const shadowMat = new THREE.MeshBasicMaterial({ map: shadowTex, transparent: true, opacity: 0.85, depthWrite: false });

function capsule(r, L, mat) { const m = new THREE.Mesh(new THREE.CapsuleGeometry(r, L, 8, 20), mat); m.castShadow = true; m.receiveShadow = true; return m; }
function ball(r, mat, x, y, z, parent) { const m = new THREE.Mesh(new THREE.SphereGeometry(r, 32, 20), mat); m.position.set(x, y, z); m.castShadow = true; parent.add(m); return m; }

function makeStick(o) {
  const root = new THREE.Group(); scene.add(root);
  const shadow = new THREE.Mesh(new THREE.PlaneGeometry(1.0, 0.7), shadowMat);
  shadow.rotation.x = -Math.PI / 2; shadow.position.y = 0.006; root.add(shadow);
  const hips = new THREE.Group(); hips.position.y = 0.985; root.add(hips);
  const torso = new THREE.Group(); hips.add(torso);
  const tor = capsule(0.085, 0.36, o.mat); tor.position.y = 0.26; torso.add(tor);
  const neck = new THREE.Group(); neck.position.y = 0.56; torso.add(neck);
  const head = new THREE.Group(); neck.add(head);
  ball(0.15, o.mat, 0, 0.17, 0, head);
  for (const s of [-1, 1]) {
    ball(0.024, o.eye, s * 0.055, 0.19, 0.138, head);
  }
  const brows = [];
  for (const s of [-1, 1]) { const b = box(0.07, 0.012, 0.014, o.browMat || cyanGlow, s * 0.055, 0.235, 0.14, head, false); brows.push(b); }
  if (o.cap) {
    const dome = new THREE.Mesh(new THREE.SphereGeometry(0.158, 32, 16, 0, Math.PI * 2, 0, Math.PI * 0.5), o.cap);
    dome.position.y = 0.17; head.add(dome);
    box(0.16, 0.018, 0.1, o.cap, 0, 0.19, 0.14, head);
  }
  if (o.goggles) { box(0.2, 0.035, 0.03, cyanGlow, 0, 0.2, 0.146, head, false); }
  const arms = {};
  for (const side of [1, -1]) {
    const name = side === 1 ? 'R' : 'L';
    const sh = new THREE.Group(); sh.position.set(side * 0.13, 0.44, 0); torso.add(sh);
    ball(0.05, o.mat, 0, 0, 0, sh);
    const up = capsule(0.04, 0.26, o.mat); up.position.y = -0.15; sh.add(up);
    const el = new THREE.Group(); el.position.y = -0.30; sh.add(el);
    ball(0.045, o.mat, 0, 0, 0, el);
    const fo = capsule(0.036, 0.24, o.mat); fo.position.y = -0.14; el.add(fo);
    const hand = new THREE.Group(); hand.position.y = -0.30; el.add(hand);
    ball(0.055, o.mat, 0, 0, 0, hand);
    arms[name] = { sh, el, hand, side };
  }
  if (o.wrench) {
    const wr = new THREE.Group(); wr.position.set(0, -0.02, 0.05); wr.rotation.x = 0.3; arms.R.hand.add(wr);
    box(0.035, 0.26, 0.02, M({ color: 0x9aa4b0, metalness: 0.9, roughness: 0.3 }), 0, 0.12, 0, wr);
    box(0.09, 0.04, 0.03, M({ color: 0x9aa4b0, metalness: 0.9, roughness: 0.3 }), 0, 0.26, 0, wr);
  }
  const legs = {};
  for (const side of [1, -1]) {
    const name = side === 1 ? 'R' : 'L';
    const hp = new THREE.Group(); hp.position.set(side * 0.085, 0, 0); hips.add(hp);
    ball(0.058, o.mat, 0, 0, 0, hp);
    const th = capsule(0.055, 0.36, o.mat); th.position.y = -0.235; hp.add(th);
    const kn = new THREE.Group(); kn.position.y = -0.46; hp.add(kn);
    ball(0.05, o.mat, 0, 0, 0, kn);
    const sh2 = capsule(0.045, 0.36, o.mat); sh2.position.y = -0.225; kn.add(sh2);
    const an = new THREE.Group(); an.position.y = -0.46; kn.add(an);
    ball(0.045, o.mat, 0, 0, 0, an);
    const foot = new THREE.Mesh(new THREE.SphereGeometry(1, 24, 16), o.mat);
    foot.scale.set(0.05, 0.035, 0.13); foot.position.set(0, -0.025, 0.035); foot.castShadow = true; an.add(foot);
    legs[name] = { hp };
  }
  return { root, hips, torso, neck, head, brows, arms, legs };
}

function poseStick(s, p) {
  const sq = p.squash;
  s.torso.scale.set(1 + (1 - sq) * 0.6, sq, 1 + (1 - sq) * 0.6);
  s.torso.rotation.x = p.lean;
  s.torso.rotation.z = p.roll || 0;
  s.head.rotation.set(p.pitch, p.yaw, 0);
  s.arms.R.sh.rotation.set(-p.aR, 0, p.abR);
  s.arms.L.sh.rotation.set(-p.aL, 0, -p.abL);
  s.arms.R.el.rotation.x = -p.eR;
  s.arms.L.el.rotation.x = -p.eL;
  s.brows[0].rotation.z = p.brow; s.brows[1].rotation.z = -p.brow;
  s.brows[0].position.y = 0.235 + p.browLift; s.brows[1].position.y = 0.235 + p.browLift;
}

const mech = makeStick({ mat: mecMat, eye: cyanGlow, browMat: cyanGlow, goggles: true, wrench: true });
const client = makeStick({ mat: cliMat, eye: eyeWhite, browMat: M({ color: 0x222222, roughness: 0.6 }), cap: capMat });
mech.root.position.set(-0.3, 0, -0.8); mech.root.rotation.y = 0.15;
client.root.position.set(1.5, 0, -0.5);
client.root.rotation.y = Math.atan2(-1.8, -0.3);

// trilhos de pose (tempo global, segundos)
const MECH = {
  lean: [[0, 0.08], [0.5, 0.2, 'back'], [2.8, 0.1], [6.0, 0.22], [9.2, 0.1], [10, 0.05, 'back'], [12.4, 0.08], [15, 0.08]],
  yaw: [[0, 0.35], [2.8, 0.2], [6.0, -0.6, 'back'], [9.2, -0.2], [10, 0.5, 'back'], [12.4, 0.1], [15, 0.35]],
  aR: [[0, 1.4], [0.5, 2.1, 'back'], [2.8, 1.9], [6.0, 1.2], [9.2, 1.0], [10, 0.4, 'back'], [12.4, 0.9], [14.0, 1.7, 'back'], [15, 1.4]],
  eR: [[0, 0.9], [0.5, 1.5], [2.8, 1.1], [6.0, 1.6], [9.2, 1.6], [10, 0.7], [12.4, 1.0], [15, 0.9]],
  aL: [[0, 1.2], [2.8, 1.0], [6.0, 1.1], [9.2, 1.0], [10, 0.3, 'back'], [12.4, 0.9], [15, 1.2]],
  eL: [[0, 1.3], [15, 1.3]],
  abR: [[0, 0.25], [6.0, 0.35], [10, 0.1], [15, 0.25]],
  abL: [[0, 0.3], [15, 0.3]],
  squash: [[0, 0.92], [0.2, 1.04, 'back'], [0.45, 1.0], [10, 0.92], [10.2, 1.05, 'back'], [10.5, 1.0]],
  brow: [[0, 0.25], [1.2, 0.5], [3.0, 0.1], [9.2, 0.1], [10, -0.4, 'back'], [12.4, 0.0]],
  browLift: [[0, 0.0], [10, 0.012, 'back'], [11, 0.0]],
  pitch: [[0, 0.0], [10, -0.15, 'back'], [12.4, 0.05]],
  roll: [[0, 0], [15, 0]],
};
const CLI = {
  lean: [[0, 0.05], [15, 0.05]],
  yaw: [[0, 0.0], [2.8, 0.2], [6.0, 0.5], [15, 0.0]],
  aR: [[0, 0.25], [15, 0.25]],
  eR: [[0, 0.3], [15, 0.3]],
  aL: [[0, 0.2], [2.8, 0.4], [3.4, 1.9, 'back'], [5.8, 1.9], [6.4, 0.4], [15, 0.4]],
  eL: [[0, 0.2], [3.4, 0.3], [6.4, 0.3], [15, 0.3]],
  abR: [[0, 0.1], [15, 0.1]],
  abL: [[0, 0.1], [3.4, 0.6, 'back'], [5.8, 0.6], [6.4, 0.1]],
  squash: [[0, 1.0], [15, 1.0]],
  brow: [[0, 0.45], [1.5, 0.45], [2.8, 0.2], [15, 0.2]],
  browLift: [[0, 0.01], [1.5, 0.02], [15, 0.0]],
  pitch: [[0, 0.0], [15, 0.0]],
  roll: [[0, 0], [15, 0]],
};
const RAIN_SPEED = 2.8; // 2.8 m/s * 15 s = 42 m = 10 * 4.2 m -> ciclo perfeito para o loop

// ---------- câmera (cortes/movimentos em 9:16) ----------
const CUTS = [
  { t0: 0.0, t1: 2.8, px: [[0, 0.45], [2.8, 0.1]], py: [[0, 1.2], [2.8, 1.3]], pz: [[0, 4.0], [2.8, 3.3]],
    lx: [[0, -0.15], [2.8, 0.0]], ly: [[0, 1.15], [2.8, 1.3]], lz: [[0, -0.8], [2.8, -0.2]], fov: 38 },
  { t0: 2.8, t1: 6.0, px: [[2.8, -0.5, 'lin'], [6.0, 0.9, 'lin']], py: [[2.8, 1.2]], pz: [[2.8, 4.0]],
    lx: [[2.8, -0.4, 'lin'], [6.0, 1.1, 'lin']], ly: [[2.8, 1.15]], lz: [[2.8, -0.8]], fov: 38 },
  { t0: 6.0, t1: 9.2, px: [[6.0, -0.9], [9.2, -0.7]], py: [[6.0, 1.3]], pz: [[6.0, 1.6], [9.2, 1.8]],
    lx: [[6.0, 1.0], [9.2, 1.0]], ly: [[6.0, 1.2]], lz: [[6.0, -1.9]], fov: 36 },
  { t0: 9.2, t1: 12.4, px: [[9.2, 0.2], [12.4, 0.25]], py: [[9.2, 1.4], [12.4, 1.38]], pz: [[9.2, 3.2], [12.4, 2.9]],
    lx: [[9.2, -0.1], [12.4, 0.0]], ly: [[9.2, 1.35]], lz: [[9.2, -0.5]], fov: 38 },
  { t0: 12.4, t1: 15.0, px: [[12.4, 0.25], [15, 0.45]], py: [[12.4, 1.38], [15, 1.2]], pz: [[12.4, 2.9], [15, 4.0]],
    lx: [[12.4, 0.0], [15, -0.15]], ly: [[12.4, 1.35], [15, 1.15]], lz: [[12.4, -0.5], [15, -0.8]], fov: 38 },
];
const CAPS = [
  [0.0, 2.8, 'EM 47 SEGUNDOS, ELE VOLTOU A VOAR'],
  [2.8, 6.0, 'O DRONE ESTAVA MORTO ONTEM'],
  [6.0, 9.2, 'CRONÔMETRO LIGADO, PEÇA POR PEÇA'],
  [9.2, 12.4, 'MAS ISSO NEM É O PIOR'],
  [12.4, 15.0, 'EU DERRUBEI O DRONE DE PROPÓSITO'],
];
const DRONE_Y = [[0, 1.45], [0.9, 1.62, 'back'], [2.8, 1.5], [5.0, 1.6], [6.0, 1.42], [9.2, 1.45], [10.0, 1.05, 'lin'], [10.5, 1.35, 'back'], [12.4, 1.4], [14.5, 1.6, 'lin'], [14.9, 1.45, 'back'], [15, 1.45]];

let lastCapText = null;
function shake(t, t0, dur, amp) {
  if (t < t0 || t > t0 + dur) return [0, 0];
  const k = 1 - (t - t0) / dur; const w = t * 40;
  return [Math.sin(w * 1.7) * amp * k, Math.cos(w * 2.3) * amp * k];
}

function renderAt(t) {
  // câmera
  const cut = CUTS.find(c => t >= c.t0 && t < c.t1) || CUTS[CUTS.length - 1];
  let px = kf(cut.px, t), py = kf(cut.py, t), pz = kf(cut.pz, t);
  const lx = kf(cut.lx, t), ly = kf(cut.ly, t), lz = kf(cut.lz, t);
  let s1 = shake(t, 0.0, 0.6, 0.02), s2 = shake(t, 10.0, 0.5, 0.05);
  px += s1[0] + s2[0]; py += s1[1] + s2[1];
  camera.position.set(px, py, pz);
  camera.fov = cut.fov; camera.aspect = 1080 / 1920; camera.updateProjectionMatrix();
  camera.lookAt(lx, ly, lz);

  // personagens
  const mp = {}; for (const k in MECH) mp[k] = kf(MECH[k], t);
  mp.squash = kf(MECH.squash, t);
  const mpose = { lean: mp.lean, yaw: mp.yaw, pitch: mp.pitch + 0.02 * Math.sin(t * 2.1), aR: mp.aR + (t >= 6.6 && t <= 9.0 ? 0.12 * Math.sin(t * 16) : 0), eR: mp.eR,
    aL: mp.aL, eL: mp.eL, abR: mp.abR, abL: mp.abL, squash: mp.squash, brow: mp.brow, browLift: mp.browLift, roll: 0 };
  mpose.lean += 0.02 * Math.sin(t * 2 * Math.PI / 2.4);
  poseStick(mech, mpose);
  const cp = {}; for (const k in CLI) cp[k] = kf(CLI[k], t);
  cp.lean += 0.015 * Math.sin(t * 2 * Math.PI / 2.6);
  cp.pitch += 0.02 * Math.sin(t * 1.7);
  poseStick(client, { lean: cp.lean, yaw: cp.yaw, pitch: cp.pitch, aR: cp.aR, eR: cp.eR, aL: cp.aL, eL: cp.eL, abR: cp.abR, abL: cp.abL, squash: 1.0, brow: cp.brow, browLift: cp.browLift, roll: 0 });

  // drone
  const gl = (t >= 10.0 && t < 10.6) ? (hash1(Math.floor(t * 30)) - 0.5) * 0.09 : 0;
  const dy = kf(DRONE_Y, t) + 0.02 * Math.sin(t * 2 * Math.PI * 1.3);
  drone.position.set(0.45 + gl, dy, 0.4);
  drone.rotation.set(0.05 * Math.sin(t * 5.1), 0.4 * Math.sin(t * 0.9), 0.06 * Math.sin(t * 2 * Math.PI / 1.6) + (t >= 10 && t < 10.6 ? gl * 3 : 0));
  rotors.forEach(r => { r.rotation.y = t * 60; });
  droneL.position.set(0.45, dy, 0.6);

  // monitor (cronômetro)
  const sec = 47 - Math.floor(Math.min(3.2, Math.max(0, t - 6.0)));
  drawMon(sec);

  // faíscas
  for (let i = 0; i < SP_MAX; i++) {
    const p = particles[i];
    const dt = t - p.t0;
    if (dt >= 0 && dt < p.life) {
      spPos[3 * i] = p.p[0] + p.v[0] * dt; spPos[3 * i + 1] = p.p[1] + p.v[1] * dt - 4.9 * dt * dt; spPos[3 * i + 2] = p.p[2] + p.v[2] * dt;
    } else { spPos[3 * i] = 0; spPos[3 * i + 1] = -50; spPos[3 * i + 2] = 0; }
  }
  spGeo.attributes.position.needsUpdate = true;

  // chuva
  for (let i = 0; i < RAIN_N; i++) {
    const r = rainData[i];
    const y = r.y0 - ((RAIN_SPEED * t) % 4.2);
    dummy.position.set(r.x, y < 0 ? y + 4.2 : y, r.z);
    dummy.rotation.set(0, 0, 0.08);
    dummy.updateMatrix(); rain.setMatrixAt(i, dummy.matrix);
  }
  rain.instanceMatrix.needsUpdate = true;

  // vapor e ventilador
  steam.forEach((o, i) => { const ph = ((t / 5) + i * 0.33) % 1; o.s.position.y = 1.9 + ph * 1.6; o.s.material.opacity = 0.14 * Math.sin(Math.PI * ph); });
  fanBlades.rotation.z = t * 9;

  // legenda
  const cap = CAPS.find(c => t >= c[0] && t < c[1]);
  const txt = cap ? cap[2] : '';
  if (txt !== lastCapText) { capEl.textContent = txt; lastCapText = txt; }
  capEl.style.opacity = cap ? String(clampN((t - cap[0]) / 0.12, 0, 1)) : '0';

  renderer.render(scene, camera);
}
function clampN(x, a, b) { return Math.max(a, Math.min(b, x)); }

await document.fonts.load('bold 58px DJ');
window.renderAt = renderAt;
window.__ready = true;
renderAt(0);
