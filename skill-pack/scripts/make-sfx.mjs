/**
 * make-sfx.mjs — gera os EFEITOS do vídeo (passos, porta, sting, coração,
 * respiração, vidro) como WAV, sem depender de banco de som nenhum.
 *
 * Por que sintetizar e não baixar: o ambiente não tem acesso a biblioteca de
 * áudio, e efeito de terceiro traz licença. Aqui é DSP puro: ruído com
 * envelope, senoide com decaimento, passa-baixa de um polo. Determinístico
 * (PRNG com semente), então o mesmo comando gera o mesmo arquivo.
 *
 * Uso: node scripts/make-sfx.mjs [--out site/media/audio/sfx]
 */

import {mkdirSync, writeFileSync} from 'node:fs';
import {dirname, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const argv = process.argv.slice(2);
const outArg = argv.indexOf('--out');
const OUT = resolve(ROOT, outArg >= 0 ? argv[outArg + 1] : 'site/media/audio/sfx');
const SR = 48000;

const rng = (seed) => {
  let s = seed >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
};

/** buffer de n segundos */
const buf = (sec) => new Float32Array(Math.round(sec * SR));

/** passa-baixa de um polo */
function lowpass(x, cutoff) {
  const a = Math.exp((-2 * Math.PI * cutoff) / SR);
  let y = 0;
  for (let i = 0; i < x.length; i++) {
    y = (1 - a) * x[i] + a * y;
    x[i] = y;
  }
  return x;
}

/** normaliza para o pico pedido (dBFS) */
function normalize(x, peakDb = -3) {
  let peak = 0;
  for (const v of x) peak = Math.max(peak, Math.abs(v));
  if (peak < 1e-9) return x;
  const g = Math.pow(10, peakDb / 20) / peak;
  for (let i = 0; i < x.length; i++) x[i] *= g;
  return x;
}

/** fade curto nas pontas (evita clique) */
function fadeEnds(x, ms = 8) {
  const n = Math.round((ms / 1000) * SR);
  for (let i = 0; i < n && i < x.length; i++) {
    x[i] *= i / n;
    x[x.length - 1 - i] *= i / n;
  }
  return x;
}

function write(name, x) {
  const n = x.length;
  const data = Buffer.alloc(44 + n * 2);
  data.write('RIFF', 0);
  data.writeUInt32LE(36 + n * 2, 4);
  data.write('WAVE', 8);
  data.write('fmt ', 12);
  data.writeUInt32LE(16, 16);
  data.writeUInt16LE(1, 20); // PCM
  data.writeUInt16LE(1, 22); // mono
  data.writeUInt32LE(SR, 24);
  data.writeUInt32LE(SR * 2, 28);
  data.writeUInt16LE(2, 32);
  data.writeUInt16LE(16, 34);
  data.write('data', 36);
  data.writeUInt32LE(n * 2, 40);
  for (let i = 0; i < n; i++) {
    const v = Math.max(-1, Math.min(1, x[i]));
    data.writeInt16LE(Math.round(v * 32767), 44 + i * 2);
  }
  writeFileSync(join(OUT, `${name}.wav`), data);
  return `${name}.wav ${(n / SR).toFixed(2)}s`;
}

mkdirSync(OUT, {recursive: true});
const log = [];

// ── PASSO em piso duro: baque grave + estalo curto de cerâmica
{
  const x = buf(0.42);
  const r = rng(7);
  for (let i = 0; i < x.length; i++) {
    const t = i / SR;
    const thump = Math.sin(2 * Math.PI * 62 * t) * Math.exp(-t * 26) * 0.9;
    const click = (r() * 2 - 1) * Math.exp(-t * 90) * 0.35;
    const tail = (r() * 2 - 1) * Math.exp(-t * 12) * 0.08;
    x[i] = thump + click + tail;
  }
  lowpass(x, 2400);
  log.push(write('passo', normalize(fadeEnds(x), -6)));
}

// ── PORTA: rangido (senoide que sobe e treme) + batida final
{
  const x = buf(1.35);
  const r = rng(21);
  let ph = 0;
  for (let i = 0; i < x.length; i++) {
    const t = i / SR;
    const f = 150 + 210 * (t / 1.35) + Math.sin(2 * Math.PI * 7.5 * t) * 22;
    ph += (2 * Math.PI * f) / SR;
    const env = Math.min(1, t * 6) * Math.exp(-t * 1.1);
    const grind = (Math.sin(ph) * 0.5 + (r() * 2 - 1) * 0.22) * env;
    const thud = t > 1.18 ? Math.sin(2 * Math.PI * 70 * (t - 1.18)) * Math.exp(-(t - 1.18) * 30) * 0.8 : 0;
    x[i] = grind * 0.55 + thud;
  }
  lowpass(x, 3000);
  log.push(write('porta', normalize(fadeEnds(x), -5)));
}

// ── STING: boom grave + sopro de ar (o urso apareceu)
{
  const x = buf(1.6);
  const r = rng(33);
  for (let i = 0; i < x.length; i++) {
    const t = i / SR;
    const boom = Math.sin(2 * Math.PI * 42 * t) * Math.exp(-t * 3.2) * 0.95;
    const sub = Math.sin(2 * Math.PI * 27 * t) * Math.exp(-t * 2.4) * 0.5;
    const air = (r() * 2 - 1) * Math.exp(-t * 6) * 0.16;
    x[i] = boom + sub + air;
  }
  lowpass(x, 1800);
  log.push(write('sting', normalize(fadeEnds(x), -3)));
}

// ── CORAÇÃO: lub-dub
{
  const x = buf(1.15);
  const beat = (at, gain) =>
    Array.from({length: Math.round(0.3 * SR)}, (_, i) => {
      const t = i / SR;
      return Math.sin(2 * Math.PI * 48 * t) * Math.exp(-t * 18) * gain;
    });
  const a = beat(0, 1);
  const b = beat(0.32, 0.7);
  x.set(a, 0);
  for (let i = 0; i < b.length && 0.32 * SR + i < x.length; i++) x[Math.round(0.32 * SR) + i] += b[i];
  lowpass(x, 900);
  log.push(write('coracao', normalize(fadeEnds(x), -4)));
}

// ── RESPIRAÇÃO: ar entrando e saindo
{
  const x = buf(1.5);
  const r = rng(41);
  for (let i = 0; i < x.length; i++) {
    const t = i / SR;
    const env = Math.sin(Math.PI * Math.min(1, t / 1.5)) ** 2;
    x[i] = (r() * 2 - 1) * env * 0.6;
  }
  lowpass(x, 1500);
  // tira o grave para soar como ar
  for (let i = 0; i < x.length; i++) x[i] *= 0.9;
  log.push(write('respiro', normalize(fadeEnds(x), -10)));
}

// ── VIDRO: batidinha (a mão tremendo no pote)
{
  const x = buf(0.9);
  const r = rng(57);
  const partials = [
    [2380, 0.5, 26],
    [3610, 0.3, 34],
    [5230, 0.18, 46],
  ];
  for (let i = 0; i < x.length; i++) {
    const t = i / SR;
    let v = 0;
    for (const [f, g, d] of partials) v += Math.sin(2 * Math.PI * f * t) * Math.exp(-t * d) * g;
    v += (r() * 2 - 1) * Math.exp(-t * 200) * 0.25;
    x[i] = v;
  }
  log.push(write('vidro', normalize(fadeEnds(x), -9)));
}

// ── ARRASTO (pote deslizando na bancada)
{
  const x = buf(0.7);
  const r = rng(63);
  for (let i = 0; i < x.length; i++) {
    const t = i / SR;
    const env = Math.min(1, t * 8) * Math.exp(-t * 3);
    x[i] = (r() * 2 - 1) * env * 0.5;
  }
  lowpass(x, 900);
  log.push(write('arrasto', normalize(fadeEnds(x), -12)));
}

// ── CHIADO de TV fora do ar (some quando a imagem cai)
{
  const x = buf(0.9);
  const r = rng(71);
  for (let i = 0; i < x.length; i++) {
    const t = i / SR;
    const env = Math.min(1, t * 12) * Math.exp(-t * 2.2);
    x[i] = (r() * 2 - 1) * env;
  }
  lowpass(x, 7000);
  log.push(write('chiado', normalize(fadeEnds(x), -8)));
}

// ── ESTALO seco (o "tec" quando o sinal cai)
{
  const x = buf(0.18);
  const r = rng(79);
  for (let i = 0; i < x.length; i++) {
    const t = i / SR;
    x[i] = ((r() * 2 - 1) * 0.8 + Math.sin(2 * Math.PI * 900 * t) * 0.4) * Math.exp(-t * 60);
  }
  log.push(write('estalo', normalize(fadeEnds(x), -8)));
}

console.log(log.join('\n'));
console.log('em', OUT.replace(`${ROOT}/`, ''));
