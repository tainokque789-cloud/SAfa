"use strict";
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
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
exports.pulse = exports.easeOutBack = exports.easeInOutCubic = exports.easeOutCubic = exports.lerp = exports.clamp01 = exports.DEFAULT_CALIBRATION = exports.STICKMAN_HEIGHT_M = exports.STAGE = exports.WALL_Z = exports.ENVELOPE_HEIGHT_M = exports.ENVELOPE_WIDTH_M = exports.STAGE_REFERENCE = exports.STAGE_ENVELOPE = exports.FONT_SIZE = exports.FONT = exports.COLORS = exports.TITLE_BAND = exports.CAPTION_BAND = exports.SAFE = exports.HEIGHT = exports.WIDTH = exports.FPS = void 0;
exports.worldToFrame = worldToFrame;
exports.stageImageRect = stageImageRect;
exports.heightToPx = heightToPx;
exports.mulberry32 = mulberry32;
exports.hash01 = hash01;
// ---------------------------------------------------------------------------
// Formato TikTok (9:16)
// ---------------------------------------------------------------------------
exports.FPS = 30;
exports.WIDTH = 1080;
exports.HEIGHT = 1920;
/**
 * Safe zones da UI do TikTok (px, 1080x1920):
 * - direita: coluna de botões (curtir/comentar/compartilhar) ~150px
 * - baixo: legenda do vídeo + username + descrição ~330px
 * - topo: status bar + busca ~180px
 * NENHUM elemento narrativo (legenda, CTA, rosto) pode entrar nestas áreas.
 */
exports.SAFE = {
    left: 64,
    right: 176,
    top: 200,
    bottom: 340,
};
/** Faixa vertical segura para legendas (y inicial e final, px). */
exports.CAPTION_BAND = {
    top: exports.HEIGHT - exports.SAFE.bottom - 190,
    bottom: exports.HEIGHT - exports.SAFE.bottom - 24,
};
/** Faixa segura para título/gancho (y inicial, px). */
exports.TITLE_BAND = {
    top: exports.SAFE.top + 24,
    bottom: 760,
};
// ---------------------------------------------------------------------------
// Paleta global (fundo, texto, acentos)
// ---------------------------------------------------------------------------
exports.COLORS = {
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
};
// ---------------------------------------------------------------------------
// Tipografia (stack de sistema — NUNCA fonte web: render offline/determinístico)
// ---------------------------------------------------------------------------
exports.FONT = [
    'system-ui',
    '-apple-system',
    "'Segoe UI'",
    'Roboto',
    "'Helvetica Neue'",
    'Arial',
    'sans-serif',
].join(', ');
exports.FONT_SIZE = {
    title: 92,
    caption: 58,
    captionSmall: 46,
    cta: 110,
    label: 34,
};
// ---------------------------------------------------------------------------
// Envelope 3D (metros, Z-up) — idêntico em TODAS as cenas .sculta
// ---------------------------------------------------------------------------
const envelope_json_1 = __importDefault(require("../../scenes/envelope.json"));
const ENV = envelope_json_1.default;
/** Envelope lido do JSON compartilhado com os scripts (fonte única). */
exports.STAGE_ENVELOPE = {
    minX: ENV.min[0],
    maxX: ENV.max[0],
    minY: ENV.min[1], // perto da câmera
    maxY: ENV.max[1], // parede de fundo
    minZ: ENV.min[2], // fundo do chão
    maxZ: ENV.max[2], // topo da parede
};
/** Parte de referência (régua) e sua largura em metros. */
exports.STAGE_REFERENCE = {
    part: ENV.reference.part,
    widthM: ENV.reference.widthM,
};
/** Dimensões nominais do envelope, usadas na verificação. */
exports.ENVELOPE_WIDTH_M = exports.STAGE_ENVELOPE.maxX - exports.STAGE_ENVELOPE.minX; // 10
exports.ENVELOPE_HEIGHT_M = exports.STAGE_ENVELOPE.maxZ; // 5 (a partir do chão)
exports.WALL_Z = exports.STAGE_ENVELOPE.maxZ;
// ---------------------------------------------------------------------------
// Layout do palco no frame (o "zoom" da composição, não da cena)
// ---------------------------------------------------------------------------
/**
 * ppm = px por metro no frame final. 280 px/m => stickman de 1,75 m ocupa
 * 490 px (25% do frame: plano médio com o cenário legível). 380 => close.
 * O CameraRig multiplica este valor em push/pull/punch.
 *
 * floorY = y no frame onde fica o chão (z=0). 1300 deixa ~620 px acima para
 * a parede e título, e ~620 px abaixo para legenda/CTA fora da UI.
 */
exports.STAGE = {
    ppm: 280,
    centerX: 0, // x do mundo no centro horizontal do frame
    floorY: 1250,
    floorDrop: 0.4, // espessura do chão (m) — desenha a "faixa" de piso
};
/** Altura padrão de um stickman em metros (mundo Sculta). */
exports.STICKMAN_HEIGHT_M = 1.75;
exports.DEFAULT_CALIBRATION = {
    scene: 'door-closed',
    imgW: 2048,
    imgH: 2048,
    scale: 176,
    originX: 1024,
    originY: 1439,
    blankBox: { left: 144, top: 559, right: 1904, bottom: 1510 },
    still: 'stills/door-closed-front.png',
};
/** Converte mundo (metros) -> frame (px). Fonte única da verdade do palco. */
function worldToFrame(x, z, ppm = exports.STAGE.ppm) {
    return {
        x: exports.WIDTH / 2 + (x - exports.STAGE.centerX) * ppm,
        y: exports.STAGE.floorY - (z - 0) * ppm,
    };
}
/** Posição/tamanho do still dentro do frame para uma calibração. */
function stageImageRect(cal, ppm = exports.STAGE.ppm) {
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
function heightToPx(heightM, ppm = exports.STAGE.ppm) {
    return heightM * ppm;
}
// ---------------------------------------------------------------------------
// Easing / movimento (funções puras de frame — sem estado)
// ---------------------------------------------------------------------------
const clamp01 = (v) => Math.min(1, Math.max(0, v));
exports.clamp01 = clamp01;
const lerp = (a, b, t) => a + (b - a) * t;
exports.lerp = lerp;
const easeOutCubic = (t) => 1 - Math.pow(1 - t, 3);
exports.easeOutCubic = easeOutCubic;
const easeInOutCubic = (t) => t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
exports.easeInOutCubic = easeInOutCubic;
const easeOutBack = (t) => {
    const c1 = 1.70158;
    const c3 = c1 + 1;
    return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
};
exports.easeOutBack = easeOutBack;
/** Pulso de impacto: sobe rápido, cai exponencial (usado em punch/wipes). */
const pulse = (dt, attack = 3, decay = 6) => dt < 0 ? 0 : (0, exports.easeOutCubic)((0, exports.clamp01)(dt / attack)) * Math.exp(-dt / decay);
exports.pulse = pulse;
/** PRNG determinístico (mulberry32) — ÚNICA fonte de "aleatoriedade" permitida. */
function mulberry32(seed) {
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
function hash01(n) {
    const x = Math.sin(n * 127.1 + 311.7) * 43758.5453;
    return x - Math.floor(x);
}
