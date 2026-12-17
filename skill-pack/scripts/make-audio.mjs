#!/usr/bin/env node
/**
 * make-audio.mjs — gera a trilha (bed) e os SFX do beat map, OFFLINE.
 *
 * Por que sintetizar em Node e não com filtros do ffmpeg: o build de ffmpeg
 * que vem no compositor do Remotion é enxuto (tem `sine`, `volume`, `amix`,
 * `adelay` — NÃO tem `anoisesrc`, `aevalsrc`, `lowpass`, `aecho`). Sintetizar
 * em JS dá controle total, é determinístico (PRNG com semente fixa) e não
 * depende de rede nem de asset externo.
 *
 * Saída (todas 48 kHz, 16-bit PCM convertido para MP3 com libmp3lame):
 *   public/audio/bed.mp3            60 s de trilha (drone + pulso + hats)
 *   public/audio/sfx/knock-1.mp3    batida seca na porta
 *   public/audio/sfx/knock-2.mp3    segunda batida (mais grave)
 *   public/audio/sfx/heartbeat.mp3  dois batimentos
 *   public/audio/sfx/creak.mp3      dobradiça (porta abrindo)
 *   public/audio/sfx/sting.mp3      stinger do reveal
 *   public/audio/sfx/meow.mp3       miado
 *   public/audio/sfx/pop.mp3        pop do CTA
 *
 * Uso:
 *   node scripts/make-audio.mjs            # gera o que falta
 *   node scripts/make-audio.mjs --force    # regera tudo
 *   node scripts/make-audio.mjs --check    # só valida existência/duração
 *
 * A locução (VO) NÃO é gerada aqui: vem de TTS (voz humana sintetizada) e
 * mora em public/audio/vo/<historia>/<beat>.mp3. Ver scripts/check-audio.mjs.
 */

import {execFileSync} from 'node:child_process';
import {mkdirSync, writeFileSync, existsSync, statSync} from 'node:fs';
import {join, dirname, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const OUT = join(ROOT, 'public/audio');
const FFMPEG = join(ROOT, 'node_modules/@remotion/compositor-linux-x64-gnu/ffmpeg');

const SR = 48000;
const TAU = Math.PI * 2;

// ---------------------------------------------------------------------------
// PRNG determinístico (mulberry32). Semente fixa = render idêntico byte a byte.
// ---------------------------------------------------------------------------
function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** buffer de float estéreo [L, R] de `seconds` segundos. */
function buf(seconds) {
  const n = Math.round(seconds * SR);
  return {n, L: new Float32Array(n), R: new Float32Array(n)};
}

/** osciladores */
const sine = (t, f) => Math.sin(TAU * f * t);
const tri = (t, f) => {
  const p = (t * f) % 1;
  return 4 * Math.abs(p - 0.5) - 1;
};
const saw = (t, f) => 2 * ((t * f) % 1) - 1;

/** envelope ADSR simplificado (ataque linear, decaimento exponencial). */
function env(t, dur, attack = 0.005, decay = null) {
  if (t < 0 || t > dur) return 0;
  const a = attack > 0 ? Math.min(1, t / attack) : 1;
  const d = decay ?? dur;
  return a * Math.exp(-t / (d / 3));
}

function add(bufIn, i, l, r) {
  if (i < 0 || i >= bufIn.n) return;
  bufIn.L[i] += l;
  bufIn.R[i] += r;
}

/** passa-alta de 1ª ordem (para o ruído dos hats). */
function highpass(sig, alpha) {
  const out = new Float32Array(sig.length);
  let prevIn = 0;
  let prevOut = 0;
  for (let i = 0; i < sig.length; i += 1) {
    prevOut = alpha * (prevOut + sig[i] - prevIn);
    prevIn = sig[i];
    out[i] = prevOut;
  }
  return out;
}

/** normaliza para o pico dado e aplica fade in/out. */
function finish(b, peak, fadeIn = 0.05, fadeOut = 0.15) {
  let max = 0;
  for (let i = 0; i < b.n; i += 1) max = Math.max(max, Math.abs(b.L[i]), Math.abs(b.R[i]));
  const g = max > 0 ? peak / max : 1;
  const fi = Math.round(fadeIn * SR);
  const fo = Math.round(fadeOut * SR);
  for (let i = 0; i < b.n; i += 1) {
    let f = 1;
    if (i < fi) f = i / fi;
    if (i > b.n - fo) f = Math.max(0, (b.n - i) / fo);
    b.L[i] = Math.max(-1, Math.min(1, b.L[i] * g * f));
    b.R[i] = Math.max(-1, Math.min(1, b.R[i] * g * f));
  }
  return b;
}

/** WAV 16-bit PCM (intercalado estéreo). */
function wav(b) {
  const bytes = b.n * 4;
  const out = Buffer.alloc(44 + bytes);
  out.write('RIFF', 0);
  out.writeUInt32LE(36 + bytes, 4);
  out.write('WAVE', 8);
  out.write('fmt ', 12);
  out.writeUInt32LE(16, 16);
  out.writeUInt16LE(1, 20); // PCM
  out.writeUInt16LE(2, 22); // canais
  out.writeUInt32LE(SR, 24);
  out.writeUInt32LE(SR * 4, 28);
  out.writeUInt16LE(4, 32);
  out.writeUInt16LE(16, 34);
  out.write('data', 36);
  out.writeUInt32LE(bytes, 40);
  for (let i = 0; i < b.n; i += 1) {
    out.writeInt16LE(Math.round(b.L[i] * 32767), 44 + i * 4);
    out.writeInt16LE(Math.round(b.R[i] * 32767), 46 + i * 4);
  }
  return out;
}

function toMp3(name, b, bitrate = '160k') {
  const dir = join(OUT, dirname(name));
  mkdirSync(dir, {recursive: true});
  const tmp = join(dir, `.${Date.now()}-${process.pid}.wav`);
  writeFileSync(tmp, wav(b));
  const out = join(OUT, `${name}.mp3`);
  execFileSync(
    FFMPEG,
    ['-y', '-hide_banner', '-loglevel', 'error', '-i', tmp, '-c:a', 'libmp3lame', '-b:a', bitrate, out],
    {stdio: ['ignore', 'ignore', 'inherit']},
  );
  execFileSync('rm', ['-f', tmp]);
  const secs = b.n / SR;
  console.log(`[audio] ${name}.mp3  ${secs.toFixed(2)}s  ${(statSync(out).size / 1024).toFixed(0)} KB`);
  return out;
}

// ---------------------------------------------------------------------------
// BED — 60 s de trilha: sub pulsado + drone + hats + respiro nos wipes
// ---------------------------------------------------------------------------
function makeBed(seconds = 60) {
  const b = buf(seconds);
  const r = rng(0x5eed);
  const BPM = 92;
  const beat = 60 / BPM; // 0,652 s

  // 1) sub pulsado (a batida que dá "vídeo vivo" sem competir com a voz)
  for (let t = 0; t < seconds; t += beat) {
    const start = Math.round(t * SR);
    const len = Math.round(0.34 * SR);
    for (let k = 0; k < len; k += 1) {
      const tt = k / SR;
      const e = Math.exp(-tt / 0.09);
      const f = 52 - 12 * tt; // leve queda de pitch = peso
      const s = sine(tt, f) * e * 0.5;
      add(b, start + k, s, s);
    }
  }

  // 2) drone (A2 + E3 + A3), LFOs lentos e desafinados por canal
  for (let i = 0; i < b.n; i += 1) {
    const t = i / SR;
    const lfo = 0.55 + 0.45 * Math.sin(TAU * 0.035 * t);
    const d =
      sine(t, 110) * 0.16 +
      sine(t, 164.81) * 0.10 +
      sine(t, 220) * 0.045 +
      sine(t, 329.63) * 0.02 * Math.sin(TAU * 0.02 * t);
    b.L[i] += d * lfo * 0.9;
    b.R[i] += d * lfo * 0.9 * (1 + 0.06 * Math.sin(TAU * 0.013 * t + 1.7));
  }

  // 3) hats de 8º (ruído passa-alta, bem baixo: só textura)
  {
    const n = Math.round(0.05 * SR);
    const raw = new Float32Array(n);
    for (let k = 0; k < n; k += 1) raw[k] = r() * 2 - 1;
    const hp = highpass(raw, 0.55);
    for (let t = 0; t < seconds; t += beat / 2) {
      const start = Math.round(t * SR);
      const pan = 0.5 + 0.35 * Math.sin(TAU * 0.07 * t);
      for (let k = 0; k < n; k += 1) {
        const s = hp[k] * Math.exp(-k / SR / 0.012) * 0.05;
        add(b, start + k, s * (1 - pan) * 2 * 0.5, s * pan * 2 * 0.5);
      }
    }
  }

  // 4) "respiro" a cada 6 s (swell de ruído filtrado) — marca os blocos
  for (let t = 0; t < seconds; t += 6) {
    const start = Math.round(t * SR);
    const len = Math.round(1.2 * SR);
    let lp = 0;
    for (let k = 0; k < len; k += 1) {
      const tt = k / SR;
      lp = lp * 0.985 + (r() * 2 - 1) * 0.015;
      const e = Math.sin(Math.PI * Math.min(1, tt / 1.2)) ** 2;
      const s = lp * e * 0.16;
      add(b, start + k, s, s * 0.92);
    }
  }

  return finish(b, 0.34, 0.4, 2.2);
}

// ---------------------------------------------------------------------------
// SFX
// ---------------------------------------------------------------------------

function makeKnock(pitch = 1, dur = 0.5) {
  const b = buf(dur);
  const r = rng(pitch > 1 ? 11 : 22);
  // corpo: dois sines graves com decaimento curto
  for (let i = 0; i < b.n; i += 1) {
    const t = i / SR;
    const e = Math.exp(-t / 0.045);
    const s = (sine(t, 96 * pitch) * 0.7 + sine(t, 148 * pitch) * 0.3) * e;
    add(b, i, s, s);
  }
  // transiente: 6 ms de ruído
  const nn = Math.round(0.006 * SR);
  for (let k = 0; k < nn; k += 1) {
    const s = (r() * 2 - 1) * 0.5 * (1 - k / nn);
    add(b, k, s, s * 0.8);
  }
  return finish(b, 0.75, 0.001, 0.05);
}

function makeHeartbeat(dur = 1.3) {
  const b = buf(dur);
  const thump = (at, amp, f) => {
    const start = Math.round(at * SR);
    const len = Math.round(0.3 * SR);
    for (let k = 0; k < len; k += 1) {
      const t = k / SR;
      const s = sine(t, f - 18 * t) * Math.exp(-t / 0.06) * amp;
      add(b, start + k, s, s);
    }
  };
  thump(0.02, 0.9, 62);
  thump(0.26, 0.62, 55);
  return finish(b, 0.8, 0.002, 0.12);
}

function makeCreak(dur = 1.6) {
  const b = buf(dur);
  const r = rng(0xc0de);
  for (let i = 0; i < b.n; i += 1) {
    const t = i / SR;
    const p = t / dur;
    // varredura 180 -> 90 Hz, serrada, com "stick-slip" (wobble de amplitude)
    const f = 180 * (1 - 0.5 * p);
    const wobble = 0.55 + 0.45 * Math.sin(TAU * (7 + 9 * p) * t);
    const s = (saw(t, f) * 0.25 + saw(t, f * 2.02) * 0.1) * wobble;
    const grain = (r() * 2 - 1) * 0.05 * wobble;
    const e = Math.min(1, t / 0.06) * (1 - p) ** 0.6;
    add(b, i, (s + grain) * e, (s + grain) * e * 0.85);
  }
  return finish(b, 0.55, 0.02, 0.2);
}

function makeSting(dur = 1.9) {
  const b = buf(dur);
  const r = rng(0xbeef);
  for (let i = 0; i < b.n; i += 1) {
    const t = i / SR;
    const e = Math.exp(-t / 0.55);
    // cluster dissonante descendo (tensão de reveal)
    const s =
      sine(t, 523.25 * (1 - 0.25 * (t / dur))) * 0.22 +
      sine(t, 554.37 * (1 - 0.25 * (t / dur))) * 0.18 +
      sine(t, 233.08) * 0.22 +
      (r() * 2 - 1) * 0.12 * Math.exp(-t / 0.12);
    add(b, i, s * e, s * e * 0.9);
  }
  // cauda grave
  for (let i = 0; i < b.n; i += 1) {
    const t = i / SR;
    const s = sine(t, 58) * Math.exp(-t / 0.7) * 0.45;
    add(b, i, s, s);
  }
  return finish(b, 0.85, 0.004, 0.5);
}

function makeMeow(dur = 0.95) {
  const b = buf(dur);
  for (let i = 0; i < b.n; i += 1) {
    const t = i / SR;
    const p = t / dur;
    // glide 720 -> 480 -> 620 Hz, com vibrato: o "miau"
    const base = 720 - 240 * Math.sin(Math.PI * Math.min(1, p * 1.15)) + 90 * p;
    const vib = 1 + 0.02 * Math.sin(TAU * 7.5 * t);
    let phase = 0;
    // aproximação de formantes com 3 harmônicos
    const f = base * vib;
    phase = TAU * f * t;
    const s =
      Math.sin(phase) * 0.5 +
      Math.sin(phase * 2) * 0.22 +
      Math.sin(phase * 3) * 0.12 +
      Math.sin(phase * 4) * 0.06;
    const e = Math.min(1, t / 0.05) * Math.min(1, (dur - t) / 0.22);
    add(b, i, s * e * 0.5, s * e * 0.5);
  }
  return finish(b, 0.7, 0.01, 0.2);
}

function makePop(dur = 0.28) {
  const b = buf(dur);
  for (let i = 0; i < b.n; i += 1) {
    const t = i / SR;
    const f = 880 * Math.exp(-t / 0.05) + 180;
    const s = sine(t, f) * Math.exp(-t / 0.06);
    add(b, i, s, s);
  }
  return finish(b, 0.7, 0.001, 0.06);
}

// ---------------------------------------------------------------------------
// HORROR — trilha e cues do "urso na cozinha"
// ---------------------------------------------------------------------------

/** Trilha de terror: drone grave + batidas de coração + swells de ruído. */
function makeBedHorror(seconds = 70) {
  const b = buf(seconds);
  const r = rng(0x40f0);
  // drone (D1 + A1 + D2) com batimento lento entre parciais
  for (let i = 0; i < b.n; i += 1) {
    const t = i / SR;
    const swell = 0.45 + 0.55 * (0.5 + 0.5 * Math.sin(TAU * 0.021 * t - 1.2));
    const d =
      sine(t, 36.7) * 0.34 +
      sine(t, 55.0) * 0.14 +
      sine(t, 73.4) * 0.09 +
      sine(t, 110.0) * 0.03 * Math.sin(TAU * 0.007 * t);
    b.L[i] += d * swell * 0.9;
    b.R[i] += d * swell * 0.9 * (1 + 0.04 * Math.sin(TAU * 0.011 * t + 2.1));
  }
  // coração: dois thumps a cada 3,4 s (≈ 18 bpm: errado de propósito)
  for (let t = 1.2; t < seconds - 1; t += 3.4) {
    const thump = (at, amp, f) => {
      const start = Math.round(at * SR);
      const len = Math.round(0.32 * SR);
      for (let k = 0; k < len; k += 1) {
        const tt = k / SR;
        const e = Math.exp(-tt / 0.07);
        const s = sine(tt, f - 14 * tt) * e * amp;
        add(b, start + k, s, s);
      }
    };
    thump(t, 0.5, 48);
    thump(t + 0.22, 0.34, 42);
  }
  // swells de ar (ruído filtrado) a cada 7 s
  for (let t = 3; t < seconds - 2; t += 7) {
    const start = Math.round(t * SR);
    const len = Math.round(1.8 * SR);
    let lp = 0;
    for (let k = 0; k < len; k += 1) {
      const tt = k / SR;
      lp = lp * 0.994 + (r() * 2 - 1) * 0.006;
      const e = Math.sin(Math.PI * Math.min(1, tt / 1.8)) ** 2;
      add(b, start + k, lp * e * 0.22, lp * e * 0.18);
    }
  }
  return finish(b, 0.36, 1.0, 2.5);
}

/** Respiração pesada: dois tempos, ruído com formante grave. */
function makeBreath(dur = 2.6) {
  const b = buf(dur);
  const r = rng(0x9a11);
  let lp = 0;
  for (let i = 0; i < b.n; i += 1) {
    const t = i / SR;
    const cycle = (t % 1.3) / 1.3; // 2 respirações no clipe
    const e = Math.sin(Math.PI * Math.min(1, cycle)) ** 1.6;
    lp = lp * 0.965 + (r() * 2 - 1) * 0.035;
    const growl = sine(t, 82 + 6 * Math.sin(TAU * 3.1 * t)) * 0.18;
    const s = (lp * 0.55 + growl) * e;
    add(b, i, s, s * 0.94);
  }
  return finish(b, 0.5, 0.05, 0.3);
}

/** Gota caindo na pia: blip com cauda curta e ressonância metálica. */
function makeDrop(dur = 0.9) {
  const b = buf(dur);
  for (let i = 0; i < b.n; i += 1) {
    const t = i / SR;
    const f = 1400 * Math.exp(-t / 0.02) + 380;
    const s = (sine(t, f) * 0.5 + sine(t, f * 2.02) * 0.18) * Math.exp(-t / 0.07);
    add(b, i, s, s);
  }
  return finish(b, 0.62, 0.001, 0.15);
}

/** Riser: sub-grave que sobe (tensão antes do corte). */
function makeRiser(dur = 3.4) {
  const b = buf(dur);
  const r = rng(0x71ce);
  for (let i = 0; i < b.n; i += 1) {
    const t = i / SR;
    const p = t / dur;
    const f = 40 + 150 * p ** 2.2;
    const e = p ** 1.4;
    const s = (sine(t, f) * 0.5 + sine(t, f * 1.5) * 0.2 + (r() * 2 - 1) * 0.05 * p) * e;
    add(b, i, s, s * 0.92);
  }
  return finish(b, 0.55, 0.02, 0.12);
}

/** Farejar: 3 inspirações curtas e úmidas. */
function makeSniff(dur = 1.4) {
  const b = buf(dur);
  const r = rng(0x33dd);
  let lp = 0;
  for (let i = 0; i < b.n; i += 1) {
    const t = i / SR;
    const cycle = (t % 0.42) / 0.42;
    const e = Math.sin(Math.PI * Math.min(1, cycle)) ** 2;
    lp = lp * 0.9 + (r() * 2 - 1) * 0.1;
    const s = lp * e * 0.7;
    add(b, i, s, s * 0.9);
  }
  return finish(b, 0.5, 0.02, 0.2);
}

/** Vidro batendo: dois cliques com ressonância alta. */
function makeClink(dur = 0.7) {
  const b = buf(dur);
  const hit = (at, amp) => {
    const start = Math.round(at * SR);
    const len = Math.round(0.5 * SR);
    for (let k = 0; k < len; k += 1) {
      const tt = k / SR;
      const e = Math.exp(-tt / 0.05);
      const s = (sine(tt, 2380) * 0.4 + sine(tt, 3160) * 0.25 + sine(tt, 1180) * 0.2) * e * amp;
      add(b, start + k, s, s * 0.85);
    }
  };
  hit(0.01, 0.9);
  hit(0.16, 0.45);
  return finish(b, 0.6, 0.001, 0.15);
}

/** Porta batendo: thump grave + cauda curta. */
function makeSlam(dur = 1.3) {
  const b = buf(dur);
  const r = rng(0x5a1a);
  for (let i = 0; i < b.n; i += 1) {
    const t = i / SR;
    const s =
      sine(t, 62 - 10 * t) * Math.exp(-t / 0.22) * 0.7 +
      (r() * 2 - 1) * Math.exp(-t / 0.05) * 0.35 +
      sine(t, 31) * Math.exp(-t / 0.4) * 0.4;
    add(b, i, s, s);
  }
  return finish(b, 0.85, 0.002, 0.35);
}

// ---------------------------------------------------------------------------
// main
// ---------------------------------------------------------------------------
const args = process.argv.slice(2);
const force = args.includes('--force');
const checkOnly = args.includes('--check');

const JOBS = [
  ['bed', () => makeBed(60), '160k'],
  ['sfx/knock-1', () => makeKnock(1.0, 0.5), '128k'],
  ['sfx/knock-2', () => makeKnock(0.86, 0.5), '128k'],
  ['sfx/heartbeat', () => makeHeartbeat(1.3), '128k'],
  ['sfx/creak', () => makeCreak(1.6), '128k'],
  ['sfx/sting', () => makeSting(1.9), '128k'],
  ['sfx/meow', () => makeMeow(0.95), '128k'],
  ['sfx/pop', () => makePop(0.28), '128k'],
  // horror "o urso na cozinha"
  ['bed-horror', () => makeBedHorror(70), '160k'],
  ['sfx/breath', () => makeBreath(2.6), '128k'],
  ['sfx/drop', () => makeDrop(0.9), '128k'],
  ['sfx/riser', () => makeRiser(3.4), '128k'],
  ['sfx/sniff', () => makeSniff(1.4), '128k'],
  ['sfx/clink', () => makeClink(0.7), '128k'],
  ['sfx/slam', () => makeSlam(1.3), '128k'],
];

mkdirSync(join(OUT, 'sfx'), {recursive: true});
let missing = 0;
for (const [name, make, br] of JOBS) {
  const file = join(OUT, `${name}.mp3`);
  const exists = existsSync(file);
  if (checkOnly) {
    if (!exists) {
      console.error(`[audio] FALTA ${name}.mp3`);
      missing += 1;
    } else {
      console.log(`[audio] ok ${name}.mp3 (${(statSync(file).size / 1024).toFixed(0)} KB)`);
    }
    continue;
  }
  if (exists && !force) {
    console.log(`[audio] pulando ${name}.mp3 (existe; use --force)`);
    continue;
  }
  toMp3(name, make(), br);
}
if (checkOnly && missing > 0) process.exit(1);
