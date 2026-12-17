/**
 * tokens.ts — Design tokens do pipeline TikTok Stickman + Sculta.
 *
 * REGRA DE DETERMINISMO: nenhum valor aqui pode depender de Math.random,
 * Date.now ou rede. Tudo é constante ou derivado de constantes.
 *
 * CONTRATO DE PALCO (o coração da integração 2D-em-3D):
 *   1. Toda cena Sculta usa o MESMO envelope (STAGE_ENVELOPE): chão, parede
 *      e um rodapé neon no z=0. O envelope fixa o auto-enquadramento do
 *      renderer, então px/m é idêntico em todas as cenas.
 *   2. `scripts/calibrate.mjs` mede o rodapé no still `front` e escreve
 *      `src/scene-calibration.json` (px/m + origem do mundo).
 *   3. Aqui convertemos mundo (metros, Z-up) -> frame (px, 1080x1920) com
 *      `worldToFrame`. O mesmo fator posiciona o still: 3D e 2D nunca
 *      desalinham, em nenhum zoom de câmera.
 */

// ---------------------------------------------------------------------------
// Formato TikTok (9:16)
// ---------------------------------------------------------------------------

export const FPS = 30;
export const WIDTH = 1080;
export const HEIGHT = 1920;

/**
 * Safe zones da UI do TikTok (px, 1080x1920):
 * - direita: coluna de botões (curtir/comentar/compartilhar) ~150px
 * - baixo: legenda do vídeo + username + descrição ~330px
 * - topo: status bar + busca ~180px
 * NENHUM elemento narrativo (legenda, CTA, rosto) pode entrar nestas áreas.
 */
export const SAFE = {
  left: 64,
  right: 176,
  top: 200,
  bottom: 340,
} as const;

/** Faixa vertical segura para legendas (y inicial e final, px). */
export const CAPTION_BAND = {
  // 156px = duas linhas de legenda (58px, line-height ~1,25) + respiro.
  // Era 190: a sobra empurrava a legenda para cima e abria banda morta.
  top: HEIGHT - SAFE.bottom - 156,
  bottom: HEIGHT - SAFE.bottom - 24,
} as const;

/** Faixa segura para título/gancho (y inicial, px). */
export const TITLE_BAND = {
  top: SAFE.top + 24,
  bottom: 760,
} as const;

// ---------------------------------------------------------------------------
// Paleta global (fundo, texto, acentos)
// ---------------------------------------------------------------------------

export const COLORS = {
  bgTop: '#0b1026',
  bgMid: '#131a3a',
  bgBottom: '#1d1140',
  grid: 'rgba(120,140,255,0.10)',
  gridStrong: 'rgba(120,140,255,0.20)',
  text: '#f4f6ff',
  textDim: '#aab3d6',
  accent: '#ffd23f', // amarelo TikTok-ish p/ palavra ativa / CTA
  accent2: '#2ee6a8', // verde neon
  danger: '#ff4d6d',
  captionBg: 'rgba(5,8,20,0.72)',
  captionActive: '#ffd23f',
  captionIdle: '#f4f6ff',
  shadow: 'rgba(0,0,0,0.45)',
  glow: 'rgba(46,230,168,0.55)',
} as const;

// ---------------------------------------------------------------------------
// Tipografia (stack de sistema — NUNCA fonte web: render offline/determinístico)
// ---------------------------------------------------------------------------

export const FONT = [
  'system-ui',
  '-apple-system',
  "'Segoe UI'",
  'Roboto',
  "'Helvetica Neue'",
  'Arial',
  'sans-serif',
].join(', ');

export const FONT_SIZE = {
  title: 92,
  caption: 58,
  captionSmall: 46,
  cta: 110,
  label: 34,
} as const;

// ---------------------------------------------------------------------------
// Envelope 3D (metros, Z-up) — idêntico em TODAS as cenas .sculta
// ---------------------------------------------------------------------------

import envelopeJson from '../../scenes/envelope.json';

const ENV = envelopeJson as unknown as {
  min: [number, number, number];
  max: [number, number, number];
  reference: {part: string; widthM: number};
};

/** Envelope lido do JSON compartilhado com os scripts (fonte única). */
export const STAGE_ENVELOPE = {
  minX: ENV.min[0],
  maxX: ENV.max[0],
  minY: ENV.min[1], // perto da câmera
  maxY: ENV.max[1], // parede de fundo
  minZ: ENV.min[2], // fundo do chão
  maxZ: ENV.max[2], // topo da parede
} as const;

/** Parte de referência (régua) e sua largura em metros. */
export const STAGE_REFERENCE = {
  part: ENV.reference.part,
  widthM: ENV.reference.widthM,
} as const;

/** Dimensões nominais do envelope, usadas na verificação. */
export const ENVELOPE_WIDTH_M = STAGE_ENVELOPE.maxX - STAGE_ENVELOPE.minX; // 10
export const ENVELOPE_HEIGHT_M = STAGE_ENVELOPE.maxZ; // 5 (a partir do chão)
export const WALL_Z = STAGE_ENVELOPE.maxZ;

// ---------------------------------------------------------------------------
// Layout do palco no frame (o "zoom" da composição, não da cena)
// ---------------------------------------------------------------------------

/**
 * ppm = px por metro no frame final. 300 px/m => stickman de 1,75 m ocupa
 * 525 px (27% do frame: plano médio com o cenário legível). 380 => close.
 * O CameraRig multiplica este valor em push/pull/punch.
 *
 * floorY = y no frame onde fica o chão (z=0). 1378 deixa ~525 px de corpo
 * acima e só ~70 px até a legenda: personagem grande, sem banda morta.
 *
 * floorDrop = espessura do piso desenhada na frente do chão. Precisa ser
 * PEQUENO (0,18 m): com 0,4 m a laje empurrava a legenda para cima e sobrava
 * ~35% de rodapé vazio abaixo dela (defeito real de entrega).
 */
export const STAGE = {
  ppm: 300,
  centerX: 0, // x do mundo no centro horizontal do frame
  floorY: 1378,
  floorDrop: 0.14, // espessura do piso (m) na frente do chão
} as const;

/** Altura padrão de um stickman em metros (mundo Sculta). */
export const STICKMAN_HEIGHT_M = 1.75;

/**
 * Calibração medida do still front do Sculta (scripts/calibrate.mjs).
 * scale  = px por metro NA IMAGEM do still
 * originX/originY = origem do mundo (x=0, z=0) em px da imagem
 * blankBox = retângulo (px da imagem) fora do qual nada é geometria
 *            (corta etiqueta "FRONT" do renderer)
 */
export interface SceneCalibration {
  scene: string;
  imgW: number;
  imgH: number;
  scale: number;
  originX: number;
  originY: number;
  blankBox: {left: number; top: number; right: number; bottom: number};
  still: string; // caminho em public/ (ex.: "stills/door-closed-front.png")
}

export const DEFAULT_CALIBRATION: SceneCalibration = {
  scene: 'door-closed',
  imgW: 2048,
  imgH: 2048,
  scale: 176,
  originX: 1024,
  originY: 1439,
  blankBox: {left: 144, top: 559, right: 1904, bottom: 1510},
  still: 'stills/door-closed-front.png',
};

/** Converte mundo (metros) -> frame (px). Fonte única da verdade do palco. */
export function worldToFrame(
  x: number,
  z: number,
  ppm: number = STAGE.ppm,
): {x: number; y: number} {
  return {
    x: WIDTH / 2 + (x - STAGE.centerX) * ppm,
    y: STAGE.floorY - (z - 0) * ppm,
  };
}

/** Posição/tamanho do still dentro do frame para uma calibração. */
export function stageImageRect(cal: SceneCalibration, ppm: number = STAGE.ppm): {
  k: number;
  left: number;
  top: number;
  width: number;
  height: number;
} {
  const k = ppm / cal.scale; // quantos px de frame por px de imagem
  return {
    k,
    left: worldToFrame(0, 0, ppm).x - cal.originX * k,
    top: worldToFrame(0, 0, ppm).y - cal.originY * k,
    width: cal.imgW * k,
    height: cal.imgH * k,
  };
}

/** Escala (px) de altura de um personagem de `heightM` metros. */
export function heightToPx(heightM: number, ppm: number = STAGE.ppm): number {
  return heightM * ppm;
}

// ---------------------------------------------------------------------------
// Easing / movimento (funções puras de frame — sem estado)
// ---------------------------------------------------------------------------

export const clamp01 = (v: number): number => Math.min(1, Math.max(0, v));

export const lerp = (a: number, b: number, t: number): number => a + (b - a) * t;

export const easeOutCubic = (t: number): number => 1 - Math.pow(1 - t, 3);
export const easeInOutCubic = (t: number): number =>
  t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
export const easeOutBack = (t: number): number => {
  const c1 = 1.70158;
  const c3 = c1 + 1;
  return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
};
/** Pulso de impacto: sobe rápido, cai exponencial (usado em punch/wipes). */
export const pulse = (dt: number, attack = 3, decay = 6): number =>
  dt < 0 ? 0 : easeOutCubic(clamp01(dt / attack)) * Math.exp(-dt / decay);

/** PRNG determinístico (mulberry32) — ÚNICA fonte de "aleatoriedade" permitida. */
export function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Hash determinístico 0..1 (sem PRNG de estado) — para tremores/variações. */
export function hash01(n: number): number {
  const x = Math.sin(n * 127.1 + 311.7) * 43758.5453;
  return x - Math.floor(x);
}
