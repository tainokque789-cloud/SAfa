// util.js — PRNG determinístico, easings, matemática e texturas procedurais.
import * as THREE from 'three';

export const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
export const lerp = (a, b, t) => a + (b - a) * t;
export const smoothstep = (a, b, x) => {
  const t = clamp((x - a) / (b - a));
  return t * t * (3 - 2 * t);
};
export const easeInOut = (t) => (t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2);
export const easeOut = (t) => 1 - Math.pow(1 - t, 3);
export const easeIn = (t) => t * t * t;
export const easeOutBack = (t) => 1 + 2.2 * Math.pow(t - 1, 3) + 1.2 * Math.pow(t - 1, 2);
export const rad = (d) => (d * Math.PI) / 180;
/** graus → radianos (DEG(30) === 0.5236) */
export const DEG = (d) => (d * Math.PI) / 180;
export const DEG_TO_RAD = Math.PI / 180;

/** Intervalo normalizado 0..1 dentro de [a,b] */
export const ramp = (t, a, b) => clamp((t - a) / (b - a));

/** mulberry32 — PRNG com semente, para que o mesmo frame gere o mesmo pixel */
export function rng(seed) {
  let a = seed >>> 0;
  return function () {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Ruído de valor 1D suavizado (para pulso do portal, tremor de câmera, etc.) */
export function noise1(x, seed = 1) {
  const i = Math.floor(x);
  const f = x - i;
  const h = (n) => {
    let t = (n * 374761393 + seed * 668265263) >>> 0;
    t = (t ^ (t >>> 13)) >>> 0;
    t = Math.imul(t, 1274126177) >>> 0;
    return ((t ^ (t >>> 16)) >>> 0) / 4294967296;
  };
  const u = f * f * (3 - 2 * f);
  return lerp(h(i), h(i + 1), u) * 2 - 1;
}

export function makeCanvas(w, h) {
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  return c;
}

export function canvasTexture(canvas, { srgb = true, repeat = [1, 1], aniso = 4 } = {}) {
  const t = new THREE.CanvasTexture(canvas);
  t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(repeat[0], repeat[1]);
  t.anisotropy = aniso;
  t.needsUpdate = true;
  return t;
}

/** sprite radial suave (poeira, glow, faísca) */
export function radialSprite(size = 64, inner = 'rgba(255,255,255,1)', outer = 'rgba(255,255,255,0)', power = 2) {
  const c = makeCanvas(size, size);
  const ctx = c.getContext('2d');
  const g = ctx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
  for (let i = 0; i <= 10; i++) {
    const t = i / 10;
    g.addColorStop(t, i === 0 ? inner : i === 10 ? outer : mixRGBA(inner, outer, Math.pow(t, power)));
  }
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, size, size);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

function parseRGBA(s) {
  const m = s.match(/rgba?\(([^)]+)\)/);
  const p = m[1].split(',').map((v) => parseFloat(v));
  return { r: p[0], g: p[1], b: p[2], a: p[3] === undefined ? 1 : p[3] };
}
function mixRGBA(a, b, t) {
  const A = parseRGBA(a);
  const B = parseRGBA(b);
  return `rgba(${Math.round(lerp(A.r, B.r, t))},${Math.round(lerp(A.g, B.g, t))},${Math.round(
    lerp(A.b, B.b, t)
  )},${lerp(A.a, B.a, t).toFixed(3)})`;
}

/** Textura de calçada: placas de concreto com juntas em relevo, manchas e grão */
export function sidewalkTextures(size = 1024, seed = 7) {
  const R = rng(seed);
  const color = makeCanvas(size, size);
  const c = color.getContext('2d');
  c.fillStyle = '#1e2438';
  c.fillRect(0, 0, size, size);

  const slabs = 6; // 6 placas por tile
  const s = size / slabs;
  for (let y = 0; y < slabs; y++) {
    for (let x = 0; x < slabs; x++) {
      const v = 0.82 + R() * 0.36;
      const tint = 0.94 + R() * 0.12;
      c.fillStyle = `rgb(${Math.round(30 * v)},${Math.round(35 * v)},${Math.round(54 * v * tint)})`;
      c.fillRect(x * s + 2, y * s + 2, s - 4, s - 4);
      // manchas por placa
      for (let k = 0; k < 26; k++) {
        const px = x * s + R() * s;
        const py = y * s + R() * s;
        const r = 2 + R() * 18;
        const a = 0.02 + R() * 0.07;
        c.fillStyle = R() > 0.5 ? `rgba(255,255,255,${a * 0.5})` : `rgba(0,0,0,${a})`;
        c.beginPath();
        c.arc(px, py, r, 0, Math.PI * 2);
        c.fill();
      }
    }
  }
  // juntas escuras (relevo visual)
  c.strokeStyle = 'rgba(4,6,14,0.95)';
  c.lineWidth = 3;
  for (let i = 0; i <= slabs; i++) {
    c.beginPath(); c.moveTo(i * s, 0); c.lineTo(i * s, size); c.stroke();
    c.beginPath(); c.moveTo(0, i * s); c.lineTo(size, i * s); c.stroke();
  }
  // grão fino
  const img = c.getImageData(0, 0, size, size);
  for (let i = 0; i < img.data.length; i += 4) {
    const n = (R() - 0.5) * 20;
    img.data[i] = clamp(img.data[i] + n, 0, 255);
    img.data[i + 1] = clamp(img.data[i + 1] + n, 0, 255);
    img.data[i + 2] = clamp(img.data[i + 2] + n, 0, 255);
  }
  c.putImageData(img, 0, 0);

  // mapa de rugosidade: poças = valor baixo (espelho), concreto seco = alto
  const rough = makeCanvas(size, size);
  const r = rough.getContext('2d');
  r.fillStyle = '#ebebeb';
  r.fillRect(0, 0, size, size);
  for (let k = 0; k < 26; k++) {
    const px = R() * size;
    const py = R() * size;
    const rad0 = 30 + R() * 120;
    const g = r.createRadialGradient(px, py, rad0 * 0.15, px, py, rad0);
    g.addColorStop(0, 'rgba(12,12,12,0.95)');
    g.addColorStop(0.6, 'rgba(40,40,40,0.55)');
    g.addColorStop(1, 'rgba(180,180,180,0)');
    r.fillStyle = g;
    r.beginPath();
    r.ellipse(px, py, rad0, rad0 * (0.4 + R() * 0.5), R() * Math.PI, 0, Math.PI * 2);
    r.fill();
  }
  for (let i = 0; i <= slabs; i++) {
    r.strokeStyle = 'rgba(120,120,120,0.9)';
    r.lineWidth = 5;
    r.beginPath(); r.moveTo(i * s, 0); r.lineTo(i * s, size); r.stroke();
    r.beginPath(); r.moveTo(0, i * s); r.lineTo(size, i * s); r.stroke();
  }
  return { color, rough };
}

/** Fachada: janelas acesas/apagadas, beirais e moldura — devolve color + emissive */
export function facadeTextures(w = 1024, h = 1024, seed = 3, opts = {}) {
  const R = rng(seed);
  const cols = opts.cols ?? 8;
  const rows = opts.rows ?? 7;
  const color = makeCanvas(w, h);
  const c = color.getContext('2d');
  const emis = makeCanvas(w, h);
  const e = emis.getContext('2d');
  c.fillStyle = opts.base ?? '#101427';
  c.fillRect(0, 0, w, h);
  e.fillStyle = '#000';
  e.fillRect(0, 0, w, h);

  const cw = w / cols;
  const ch = h / rows;
  for (let y = 0; y < rows; y++) {
    for (let x = 0; x < cols; x++) {
      const wx = x * cw + cw * 0.22;
      const wy = y * ch + ch * 0.2;
      const ww = cw * 0.56;
      const wh = ch * 0.5;
      const lit = R() < (opts.litChance ?? 0.42);
      if (lit) {
        const warm = 0.62 + R() * 0.38;
        const gcol = 150 + R() * 60;
        const grad = c.createLinearGradient(wx, wy, wx, wy + wh);
        grad.addColorStop(0, `rgb(${Math.round(255 * warm)},${Math.round(gcol * warm)},${Math.round(30 * warm)})`);
        grad.addColorStop(0.55, `rgb(${Math.round(255 * warm)},${Math.round(gcol * warm * 0.95)},${Math.round(18 * warm)})`);
        grad.addColorStop(1, `rgb(${Math.round(210 * warm)},${Math.round(gcol * warm * 0.8)},${Math.round(10 * warm)})`);
        c.fillStyle = grad;
        c.fillRect(wx, wy, ww, wh);
        e.fillStyle = grad;
        e.fillRect(wx, wy, ww, wh);
        // silhueta de móvel/cortina no interior
        c.fillStyle = 'rgba(18,11,4,0.5)';
        const sh = 0.18 + R() * 0.3;
        c.fillRect(wx, wy + wh * (1 - sh), ww, wh * sh);
        c.fillRect(wx + ww * (0.1 + R() * 0.5), wy + wh * 0.25, ww * 0.16, wh * 0.75);
        // veneziana
        c.fillStyle = 'rgba(20,12,4,0.22)';
        for (let k = 0; k < 8; k++) c.fillRect(wx, wy + (wh / 8) * k, ww, wh / 26);
        // caixilho claro + peitoril
        c.strokeStyle = `rgba(255,215,140,${0.16 + R() * 0.14})`;
        c.lineWidth = 3;
        c.strokeRect(wx, wy, ww, wh);
        c.fillStyle = 'rgba(255,190,60,0.14)';
        c.fillRect(wx - 8, wy + wh + 2, ww + 16, 6);
        // halo suave ao redor da janela (vidro iluminado respinga na parede)
        const hg = c.createRadialGradient(wx + ww / 2, wy + wh / 2, Math.min(ww, wh) * 0.3, wx + ww / 2, wy + wh / 2, ww * 1.5);
        hg.addColorStop(0, `rgba(255,170,40,${0.10 * warm})`);
        hg.addColorStop(1, 'rgba(255,170,40,0)');
        c.fillStyle = hg;
        c.fillRect(wx - ww, wy - wh, ww * 3, wh * 3);
      } else {
        const v = 0.5 + R() * 0.25;
        c.fillStyle = `rgb(${Math.round(14 * v)},${Math.round(18 * v)},${Math.round(34 * v)})`;
        c.fillRect(wx, wy, ww, wh);
      }
      // moldura
      c.strokeStyle = 'rgba(8,11,22,0.9)';
      c.lineWidth = 6;
      c.strokeRect(wx, wy, ww, wh);
      c.strokeStyle = 'rgba(120,130,160,0.10)';
      c.lineWidth = 2;
      c.strokeRect(wx + 4, wy + 4, ww - 8, wh - 8);
      // caixa de ar-condicionado vazada em algumas janelas
      if (R() < 0.12) {
        c.fillStyle = 'rgba(90,98,115,0.55)';
        c.fillRect(wx + ww * 0.55, wy + wh * 0.62, ww * 0.3, wh * 0.22);
      }
    }
    // piso/marquise
    c.fillStyle = 'rgba(6,9,18,0.75)';
    c.fillRect(0, (y + 1) * ch - 10, w, 10);
  }
  // painéis estruturais + tubulação aparente
  c.strokeStyle = 'rgba(150,165,195,0.055)';
  c.lineWidth = 2;
  for (let y = 0; y <= rows; y++) {
    c.beginPath(); c.moveTo(0, y * ch); c.lineTo(w, y * ch); c.stroke();
  }
  for (let x = 0; x <= cols; x += 2) {
    c.beginPath(); c.moveTo(x * cw, 0); c.lineTo(x * cw, h); c.stroke();
  }
  c.strokeStyle = 'rgba(120,132,160,0.10)';
  c.lineWidth = 5;
  c.beginPath(); c.moveTo(w * 0.17, 0); c.lineTo(w * 0.17, h); c.stroke();
  c.beginPath(); c.moveTo(w * 0.73, 0); c.lineTo(w * 0.73, h); c.stroke();
  // manchas de sujeira no concreto da fachada
  for (let k = 0; k < 220; k++) {
    c.fillStyle = `rgba(0,0,0,${0.03 + R() * 0.09})`;
    c.beginPath();
    c.arc(R() * w, R() * h, 6 + R() * 60, 0, Math.PI * 2);
    c.fill();
  }
  return { color, emis };
}

/** Frente do ar-condicionado: grade metálica com lâminas */
export function grilleTexture(w = 512, h = 320, seed = 11) {
  const R = rng(seed);
  const c = makeCanvas(w, h);
  const x = c.getContext('2d');
  x.fillStyle = '#6b7280';
  x.fillRect(0, 0, w, h);
  const g = x.createLinearGradient(0, 0, 0, h);
  g.addColorStop(0, 'rgba(255,255,255,0.22)');
  g.addColorStop(0.45, 'rgba(255,255,255,0.02)');
  g.addColorStop(1, 'rgba(0,0,0,0.35)');
  x.fillStyle = g;
  x.fillRect(0, 0, w, h);
  // lâminas
  const slats = 16;
  for (let i = 0; i < slats; i++) {
    const y = (h / slats) * i + h * 0.06;
    x.fillStyle = 'rgba(18,22,32,0.55)';
    x.fillRect(w * 0.06, y, w * 0.88, h / slats * 0.42);
    x.fillStyle = 'rgba(230,238,255,0.16)';
    x.fillRect(w * 0.06, y - 2, w * 0.88, 2);
  }
  // parafusos
  for (const [px, py] of [[0.05, 0.08], [0.95, 0.08], [0.05, 0.92], [0.95, 0.92]]) {
    x.fillStyle = 'rgba(30,34,44,0.9)';
    x.beginPath();
    x.arc(px * w, py * h, 6, 0, Math.PI * 2);
    x.fill();
  }
  // sujeira/riscos
  for (let k = 0; k < 60; k++) {
    x.fillStyle = `rgba(0,0,0,${0.04 + R() * 0.08})`;
    x.fillRect(R() * w, R() * h, 2 + R() * 30, 1 + R() * 3);
  }
  return c;
}

/** Disco do portal: redemoinho radial usado no shader (máscara + ruído) */
export function portalSwirl(size = 512, seed = 21) {
  const R = rng(seed);
  const c = makeCanvas(size, size);
  const x = c.getContext('2d');
  x.fillStyle = '#000';
  x.fillRect(0, 0, size, size);
  const cx = size / 2;
  for (let k = 0; k < 90; k++) {
    const a0 = R() * Math.PI * 2;
    const r0 = size * (0.05 + R() * 0.42);
    x.strokeStyle = `rgba(255,255,255,${0.05 + R() * 0.22})`;
    x.lineWidth = 1 + R() * 9;
    x.beginPath();
    for (let s = 0; s <= 40; s++) {
      const tp = s / 40;
      const ang = a0 + tp * (1.1 + R() * 1.6);
      const rr = r0 * (0.25 + tp * 0.95);
      const px = cx + Math.cos(ang) * rr;
      const py = cx + Math.sin(ang) * rr;
      s === 0 ? x.moveTo(px, py) : x.lineTo(px, py);
    }
    x.stroke();
  }
  const g = x.createRadialGradient(cx, cx, 0, cx, cx, cx);
  g.addColorStop(0, 'rgba(255,255,255,0.85)');
  g.addColorStop(0.45, 'rgba(120,220,255,0.25)');
  g.addColorStop(1, 'rgba(0,0,0,0)');
  x.globalCompositeOperation = 'lighter';
  x.fillStyle = g;
  x.fillRect(0, 0, size, size);
  return c;
}

/** Céu noturno urbano em equirect para envMap (reflexo úmido / metal) */
export function skyEquirect(w = 1024, h = 512, seed = 5) {
  const R = rng(seed);
  const c = makeCanvas(w, h);
  const x = c.getContext('2d');
  const g = x.createLinearGradient(0, 0, 0, h);
  g.addColorStop(0, '#070a16');
  g.addColorStop(0.42, '#0b1020');
  g.addColorStop(0.56, '#161c33');
  g.addColorStop(0.72, '#1a1f36');
  g.addColorStop(1, '#080b16');
  x.fillStyle = g;
  x.fillRect(0, 0, w, h);
  // halo quente de cidade no horizonte
  for (let k = 0; k < 26; k++) {
    const px = R() * w;
    const py = h * (0.5 + R() * 0.12);
    const rad0 = 40 + R() * 180;
    const rg = x.createRadialGradient(px, py, 0, px, py, rad0);
    rg.addColorStop(0, `rgba(255,183,3,${0.05 + R() * 0.1})`);
    rg.addColorStop(1, 'rgba(255,183,3,0)');
    x.fillStyle = rg;
    x.fillRect(px - rad0, py - rad0, rad0 * 2, rad0 * 2);
  }
  // janelinhas distantes
  for (let k = 0; k < 260; k++) {
    x.fillStyle = `rgba(255,${180 + R() * 40},${40 + R() * 60},${0.15 + R() * 0.5})`;
    x.fillRect(R() * w, h * (0.48 + R() * 0.14), 2 + R() * 5, 2 + R() * 4);
  }
  return c;
}

/** textura de poeira/fumaça: nuvem suave com ruído */
export function dustSprite(size = 128, seed = 31) {
  const R = rng(seed);
  const c = makeCanvas(size, size);
  const x = c.getContext('2d');
  x.clearRect(0, 0, size, size);
  for (let k = 0; k < 26; k++) {
    const px = size / 2 + (R() - 0.5) * size * 0.5;
    const py = size / 2 + (R() - 0.5) * size * 0.5;
    const rad0 = size * (0.08 + R() * 0.22);
    const g = x.createRadialGradient(px, py, 0, px, py, rad0);
    g.addColorStop(0, `rgba(255,255,255,${0.05 + R() * 0.12})`);
    g.addColorStop(1, 'rgba(255,255,255,0)');
    x.fillStyle = g;
    x.fillRect(px - rad0, py - rad0, rad0 * 2, rad0 * 2);
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}
