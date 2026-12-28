#!/usr/bin/env node
/**
 * Trilha instrumental 128 BPM + SFX nos timecodes — síntese por código, 48 kHz estéreo.
 * Sem samples, sem locução. Master: -14 LUFS, true peak -1,0 dB (ffmpeg loudnorm).
 *
 * Saída: out/audio.wav (PCM 16 bits) e out/audio_raw.wav (pré-normalização)
 */
import { writeFileSync, mkdirSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { execFileSync } from 'node:child_process';

const ROOT = dirname(dirname(fileURLToPath(import.meta.url)));
const OUT = join(ROOT, 'out');
const FFMPEG = join(ROOT, 'node_modules/@ffmpeg-installer/linux-x64/ffmpeg');

const SR = 48000;
const DUR = 10.0;
const N = Math.round(SR * DUR);
const BEAT = 60 / 128;          // 0,46875 s
const BAR = BEAT * 4;           // 1,875 s
const CUT = 9.25;               // corte seco (igual ao vídeo)

const L = new Float32Array(N);
const R = new Float32Array(N);

// PRNG determinístico
let seed = 20251228;
const rnd = () => {
  seed = (seed * 1664525 + 1013904223) >>> 0;
  return seed / 4294967296;
};
const noise = () => rnd() * 2 - 1;

const idx = (t) => Math.floor(t * SR);
const clamp01 = (x) => (x < 0 ? 0 : x > 1 ? 1 : x);
const midi = (n) => 440 * Math.pow(2, (n - 69) / 12);

/** adiciona amostra (com pan -1..1) */
function add(i, v, pan = 0) {
  if (i < 0 || i >= N) return;
  const gl = Math.cos(((pan + 1) * Math.PI) / 4);
  const gr = Math.sin(((pan + 1) * Math.PI) / 4);
  L[i] += v * gl;
  R[i] += v * gr;
}

/* ---------------- instrumentos ---------------- */

function pad(t0, dur, freq, gain = 0.12, pan = 0, cutoff = 900) {
  const start = idx(t0);
  const len = Math.floor(dur * SR);
  let lp1 = 0, lp2 = 0;
  const a = 1 - Math.exp((-2 * Math.PI * cutoff) / SR);
  for (let k = 0; k < len; k++) {
    const t = k / SR;
    const env = Math.min(1, t / 0.55) * Math.min(1, Math.max(0, (dur - t) / 0.5));
    if (env <= 0) continue;
    const det = 1 + 0.0025 * Math.sin(t * 1.7);
    let s = 0;
    s += Math.sin(2 * Math.PI * freq * t);
    s += 0.6 * Math.sin(2 * Math.PI * freq * 1.005 * det * t + 1.1);
    s += 0.35 * Math.sin(2 * Math.PI * freq * 2 * t + 0.4);
    s += 0.15 * Math.sin(2 * Math.PI * freq * 3.01 * t);
    lp1 += a * (s - lp1);
    lp2 += a * (lp1 - lp2);
    add(start + k, lp2 * env * gain, pan);
  }
}

function subBass(t0, dur, freq, gain = 0.22) {
  const start = idx(t0);
  const len = Math.floor(dur * SR);
  for (let k = 0; k < len; k++) {
    const t = k / SR;
    const env = Math.exp(-t * 3.2) * Math.min(1, t / 0.008);
    const s = Math.sin(2 * Math.PI * freq * t) + 0.25 * Math.sin(2 * Math.PI * freq * 2 * t);
    add(start + k, s * env * gain);
  }
}

function kick(t0, gain = 0.5) {
  const start = idx(t0);
  const len = Math.floor(0.42 * SR);
  for (let k = 0; k < len; k++) {
    const t = k / SR;
    const f = 108 * Math.exp(-t * 26) + 44;
    const env = Math.exp(-t * 7.5);
    const click = Math.exp(-t * 120) * 0.35 * noise();
    add(start + k, (Math.sin(2 * Math.PI * f * t) * env + click) * gain);
  }
}

function snare(t0, gain = 0.22) {
  const start = idx(t0);
  const len = Math.floor(0.28 * SR);
  let hp = 0, prev = 0;
  for (let k = 0; k < len; k++) {
    const t = k / SR;
    const env = Math.exp(-t * 16);
    const n = noise();
    hp = 0.72 * (hp + n - prev); // high-pass simples
    prev = n;
    const body = Math.sin(2 * Math.PI * 185 * t) * Math.exp(-t * 26) * 0.5;
    add(start + k, (hp * 0.8 + body) * env * gain, 0.12);
  }
}

function hat(t0, gain = 0.07, pan = -0.25) {
  const start = idx(t0);
  const len = Math.floor(0.07 * SR);
  let hp = 0, prev = 0;
  for (let k = 0; k < len; k++) {
    const t = k / SR;
    const env = Math.exp(-t * 65);
    const n = noise();
    hp = 0.9 * (hp + n - prev);
    prev = n;
    add(start + k, hp * env * gain, pan);
  }
}

function pluck(t0, freq, gain = 0.11, pan = 0, decay = 9) {
  const start = idx(t0);
  const len = Math.floor(0.5 * SR);
  for (let k = 0; k < len; k++) {
    const t = k / SR;
    const env = Math.exp(-t * decay) * Math.min(1, t / 0.004);
    const s = Math.sin(2 * Math.PI * freq * t) * 0.7 + Math.sin(2 * Math.PI * freq * 2 * t) * 0.22 * Math.exp(-t * 14);
    add(start + k, s * env * gain, pan);
  }
}

/* ---------------- SFX ---------------- */

function whoosh(t0, dur = 0.55, gain = 0.34, f0 = 300, f1 = 2600, panFrom = -0.6, panTo = 0.6) {
  const start = idx(t0);
  const len = Math.floor(dur * SR);
  let lp = 0, bp = 0;
  for (let k = 0; k < len; k++) {
    const u = k / len;
    const t = k / SR;
    const env = Math.sin(Math.PI * Math.pow(u, 0.75)) ** 1.6;
    const cutoff = f0 + (f1 - f0) * Math.sin(Math.PI * u);
    const a = 1 - Math.exp((-2 * Math.PI * cutoff) / SR);
    lp += a * (noise() - lp);
    bp += a * (lp - bp);
    add(start + k, bp * env * gain * 2.2, panFrom + (panTo - panFrom) * u);
  }
}

function boom(t0, gain = 0.55) {
  const start = idx(t0);
  const len = Math.floor(1.1 * SR);
  for (let k = 0; k < len; k++) {
    const t = k / SR;
    const f = 58 * Math.exp(-t * 2.2) + 30;
    const env = Math.exp(-t * 3.4);
    const thump = Math.exp(-t * 30) * noise() * 0.35;
    add(start + k, (Math.sin(2 * Math.PI * f * t) * env + thump) * gain);
  }
}

function metalClang(t0, gain = 0.4) {
  const start = idx(t0);
  const base = 220;
  const partials = [1, 2.31, 3.77, 5.43, 7.11, 9.24];
  const len = Math.floor(1.5 * SR);
  for (let k = 0; k < len; k++) {
    const t = k / SR;
    let s = 0;
    partials.forEach((p, i) => {
      const env = Math.exp(-t * (2.2 + i * 1.6));
      s += Math.sin(2 * Math.PI * base * p * t + i * 0.7) * env / (1 + i * 0.5);
    });
    const hit = Math.exp(-t * 40) * noise() * 0.7;
    add(start + k, (s * 0.5 + hit) * gain, -0.1);
  }
}

function fizz(t0, dur = 0.6, gain = 0.13) {
  const start = idx(t0);
  const len = Math.floor(dur * SR);
  let hp = 0, prev = 0;
  for (let k = 0; k < len; k++) {
    const t = k / SR;
    const env = Math.exp(-t * 4.5) * (0.6 + 0.4 * Math.sin(t * 90));
    const n = noise();
    hp = 0.93 * (hp + n - prev);
    prev = n;
    add(start + k, hp * env * gain, 0.35);
  }
}

function fallWhistle(t0, dur = 1.3, gain = 0.2) {
  const start = idx(t0);
  const len = Math.floor(dur * SR);
  let ph = 0;
  for (let k = 0; k < len; k++) {
    const u = k / len;
    const t = k / SR;
    const f = 1750 * Math.pow(0.14, u) * (1 + 0.02 * Math.sin(t * 33));
    ph += (2 * Math.PI * f) / SR;
    const env = Math.min(1, u * 6) * (1 - u * 0.25);
    add(start + k, (Math.sin(ph) * 0.7 + Math.sin(ph * 2.01) * 0.2) * env * gain, -0.25 + u * 0.3);
  }
}

function riser(t0, dur = 1.25, gain = 0.3) {
  const start = idx(t0);
  const len = Math.floor(dur * SR);
  let lp = 0, ph = 0;
  for (let k = 0; k < len; k++) {
    const u = k / len;
    const env = Math.pow(u, 2.2);
    const f = 90 * Math.pow(9, u);
    ph += (2 * Math.PI * f) / SR;
    const a = 1 - Math.exp((-2 * Math.PI * (300 + 5200 * u)) / SR);
    lp += a * (noise() - lp);
    const tone = Math.sin(ph) * 0.45;
    add(start + k, (lp * 1.1 + tone) * env * gain);
  }
}

function pulseHit(t0, gain = 0.5) {
  const start = idx(t0);
  const len = Math.floor(0.9 * SR);
  for (let k = 0; k < len; k++) {
    const t = k / SR;
    const env = Math.exp(-t * 5);
    add(start + k, Math.sin(2 * Math.PI * 46 * t) * env * gain);
  }
}

/* ---------------- arranjo ---------------- */

// Am - F - C - G (roots em midi)
const chordBars = [
  { root: 45, notes: [57, 60, 64] }, // Am
  { root: 41, notes: [53, 57, 60] }, // F
  { root: 48, notes: [55, 60, 64] }, // C
  { root: 43, notes: [55, 59, 62] }, // G
  { root: 45, notes: [57, 60, 64] }, // Am
];

const musicEnd = CUT;

// pad + baixo + bateria por compasso
for (let b = 0; b < 6; b++) {
  const t0 = b * BAR;
  if (t0 >= musicEnd) break;
  const ch = chordBars[b % chordBars.length];
  const dur = Math.min(BAR + 0.15, musicEnd - t0);
  if (dur <= 0.05) break;
  const cutoff = 520 + 1500 * (t0 / musicEnd); // filtro abrindo devagar
  ch.notes.forEach((n, i) => pad(t0, dur, midi(n), 0.085, (i - 1) * 0.35, cutoff));

  // baixo
  for (let k = 0; k < 4; k++) {
    const tt = t0 + k * BEAT;
    if (tt >= musicEnd) break;
    subBass(tt, 0.4, midi(ch.root - 12), k % 2 === 0 ? 0.2 : 0.14);
  }
  // bateria
  for (let k = 0; k < 4; k++) {
    const tt = t0 + k * BEAT;
    if (tt >= musicEnd) break;
    if (k === 0 || k === 2) kick(tt, 0.42);
    if (k === 1 || k === 3) snare(tt, 0.18);
  }
  // hats e arpejo (entram suave a partir de 1,9 s)
  if (t0 + BAR > 1.9) {
    for (let k = 0; k < 8; k++) {
      const tt = t0 + k * (BEAT / 2);
      if (tt >= musicEnd || tt < 1.9) continue;
      hat(tt, k % 2 === 0 ? 0.055 : 0.03, k % 2 ? 0.25 : -0.25);
    }
    for (let k = 0; k < 16; k++) {
      const tt = t0 + k * (BEAT / 4);
      if (tt >= musicEnd || tt < 2.2) continue;
      const n = ch.notes[(k * 3) % ch.notes.length] + 12;
      pluck(tt, midi(n), 0.075, k % 2 ? 0.4 : -0.4, 12);
    }
  }
}

/* SFX nos timecodes */
whoosh(0.02, 0.6, 0.3, 220, 2400, -0.7, 0.5);   // abertura
boom(0.02, 0.5);                                 // impacto do portal
whoosh(2.03, 0.5, 0.2, 700, 1800, 0.4, -0.3);    // "sem aviso"
fallWhistle(4.55, 1.65, 0.16);                   // aparelho caindo
whoosh(5.14, 0.42, 0.22, 400, 3000, -0.5, 0.7);  // desvio
metalClang(6.2, 0.34);                           // metal batendo
boom(6.2, 0.42);                                 // impacto
fizz(6.22, 0.75, 0.12);                          // faíscas
riser(7.95, 1.28, 0.26);                         // subida do pulso
pulseHit(9.25, 0.55);                            // corte seco
// cauda de sala depois do corte
for (let k = 0; k < Math.floor(0.7 * SR); k++) {
  const t = k / SR;
  add(idx(9.26) + k, Math.sin(2 * Math.PI * 38 * t) * Math.exp(-t * 6) * 0.16);
}

/* ---------------- master ---------------- */
// fade-in suave (entrada), fade-out curto no fim
for (let i = 0; i < N; i++) {
  const t = i / SR;
  const fin = t < 1.2 ? Math.pow(t / 1.2, 1.5) : 1;
  const fout = t > 9.7 ? Math.max(0, (DUR - t) / 0.3) : 1;
  L[i] *= fin * fout;
  R[i] *= fin * fout;
}
// soft clip + normalização de pico
let peak = 0;
for (let i = 0; i < N; i++) peak = Math.max(peak, Math.abs(L[i]), Math.abs(R[i]));
const drive = 0.9 / Math.max(peak, 1e-6);
for (let i = 0; i < N; i++) {
  L[i] = Math.tanh(L[i] * drive * 1.15) * 0.92;
  R[i] = Math.tanh(R[i] * drive * 1.15) * 0.92;
}

function writeWav(path, l, r) {
  const n = l.length;
  const buf = Buffer.alloc(44 + n * 4);
  buf.write('RIFF', 0);
  buf.writeUInt32LE(36 + n * 4, 4);
  buf.write('WAVE', 8);
  buf.write('fmt ', 12);
  buf.writeUInt32LE(16, 16);
  buf.writeUInt16LE(1, 20);
  buf.writeUInt16LE(2, 22);
  buf.writeUInt32LE(SR, 24);
  buf.writeUInt32LE(SR * 4, 28);
  buf.writeUInt16LE(4, 32);
  buf.writeUInt16LE(16, 34);
  buf.write('data', 36);
  buf.writeUInt32LE(n * 4, 40);
  for (let i = 0; i < n; i++) {
    const a = Math.max(-1, Math.min(1, l[i]));
    const b = Math.max(-1, Math.min(1, r[i]));
    buf.writeInt16LE((a * 32767) | 0, 44 + i * 4);
    buf.writeInt16LE((b * 32767) | 0, 46 + i * 4);
  }
  writeFileSync(path, buf);
}

mkdirSync(OUT, { recursive: true });
const raw = join(OUT, 'audio_raw.wav');
const finalWav = join(OUT, 'audio.wav');
writeWav(raw, L, R);

// normalização EBU R128: alvo -14 LUFS, true peak -1,0 dB
execFileSync(FFMPEG, [
  '-y', '-hide_banner', '-loglevel', 'error',
  '-i', raw,
  // ffmpeg estático deste ambiente não aceita aresample depois do loudnorm sem
  // layout de canais; -ac 2 + -ar 48k fazem o mesmo trabalho.
  '-af', 'loudnorm=I=-14:TP=-1.0:LRA=11',
  '-ac', '2', '-ar', '48000', '-c:a', 'pcm_s16le', finalWav,
]);

const stats = execFileSync(FFMPEG, [
  '-hide_banner', '-i', finalWav, '-af', 'astats=metadata=1:reset=0', '-f', 'null', '-',
], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] });
const peaks = [...stats.matchAll(/Peak level dB: (-?[\d.]+)/g)].map((m) => parseFloat(m[1]));
const rms = [...stats.matchAll(/RMS level dB: (-?[\d.]+)/g)].map((m) => parseFloat(m[1]));
console.log('áudio →', finalWav);
console.log('pico (dBFS):', Math.max(...peaks).toFixed(2), '| RMS (dB):', rms[rms.length - 1].toFixed(2));
