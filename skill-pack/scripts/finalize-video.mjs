#!/usr/bin/env node
/**
 * finalize-video.mjs — transforma o render do Remotion em arquivo de ENTREGA
 * que toca em qualquer player, e prova que ele não perdeu cor.
 *
 * Por que existe: o compositor do Remotion entrega `yuvj420p` com
 * `color_range=pc` (full range). É legal em H.264, mas player/decoder que
 * ignora a tag `pc` mostra preto lavado — ou seja, o vídeo "não abre" para
 * quem recebe. O padrão seguro para web/TikTok é `yuv420p` + `color_range=tv`.
 *
 * A conversão tem uma armadilha: espremer full→tv sem arredondamento
 * complica os tons escuros (banding em cenário noturno). Daí os flags
 * `accurate_rnd+full_chroma_int+full_chroma_inp` na escala — e daí também a
 * prova de PSNR no fim: se a entrega não for praticamente idêntica ao master,
 * o script FALHA em vez de entregar um vídeo mais escuro.
 *
 * Uso:
 *   node scripts/finalize-video.mjs out/video/cidade.mp4
 *   node scripts/finalize-video.mjs out/video/cidade.mp4 --out deliverables/cidade.mp4
 *   node scripts/finalize-video.mjs <master> --crf 17 --preset medium --min-psnr 42
 *
 * Saída: <master sem extensão>-entrega.mp4 (ou --out) + uma linha de resumo.
 * Exit: 0 = entrega ok (specs + PSNR), 1 = reprovado.
 */

import {existsSync, mkdirSync, readFileSync, rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {execFileSync, spawnSync} from 'node:child_process';
import {dirname, join, resolve, basename} from 'node:path';
import {fileURLToPath} from 'node:url';
import {decodePng, px} from './lib/png.mjs';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const argv = process.argv.slice(2);
const arg = (name, fallback) => {
  const i = argv.indexOf(name);
  return i >= 0 ? argv[i + 1] : fallback;
};

// primeiro argumento que não é flag nem valor de flag
const FLAGS_WITH_VALUE = new Set(['--out', '--crf', '--preset', '--min-psnr']);
let master = null;
for (let i = 0; i < argv.length; i += 1) {
  const a = argv[i];
  if (FLAGS_WITH_VALUE.has(a)) {
    i += 1;
    continue;
  }
  if (!a.startsWith('--')) {
    master = a;
    break;
  }
}
const MASTER = master ? resolve(ROOT, master) : null;
if (!MASTER || !existsSync(MASTER)) {
  process.stderr.write('uso: node scripts/finalize-video.mjs <master.mp4> [--out f] [--crf 15]\n');
  process.exit(2);
}
const OUT = resolve(
  ROOT,
  arg('--out', join(dirname(MASTER), `${basename(MASTER, '.mp4')}-entrega.mp4`)),
);
const CRF = arg('--crf', '15');
const PRESET = arg('--preset', 'medium');
const MIN_PSNR = Number(arg('--min-psnr', '40'));

/** ffmpeg/ffprobe: sistema se existir, senão o do compositor do Remotion. */
function tool(name) {
  const which = (() => {
    try {
      return execFileSync('which', [name], {encoding: 'utf8'}).trim();
    } catch {
      return null;
    }
  })();
  if (which) return which;
  const bundled = join(ROOT, 'node_modules/@remotion/compositor-linux-x64-gnu', name);
  if (existsSync(bundled)) return bundled;
  throw new Error(`nem ${name} do sistema nem o do compositor foram encontrados`);
}
const FFMPEG = tool('ffmpeg');
const FFPROBE = tool('ffprobe');

const run = (cmd, args) => execFileSync(cmd, args, {encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe']});

function probe(file) {
  const out = run(FFPROBE, [
    '-v', 'error',
    '-select_streams', 'v:0',
    '-show_entries', 'stream=codec_name,pix_fmt,color_range,width,height,r_frame_rate,nb_frames',
    '-show_entries', 'format=duration,size',
    '-of', 'json',
    file,
  ]);
  const j = JSON.parse(out);
  const s = j.streams?.[0] ?? {};
  return {
    codec: s.codec_name,
    pixFmt: s.pix_fmt,
    colorRange: s.color_range ?? 'desconhecido',
    width: s.width,
    height: s.height,
    fps: s.r_frame_rate,
    frames: Number(s.nb_frames),
    duration: Number(j.format?.duration),
    size: Number(j.format?.size),
  };
}

const m = probe(MASTER);
const problems = [];

// 1) encode de entrega
const scale =
  'scale=out_range=limited:flags=accurate_rnd+full_chroma_int+full_chroma_inp,format=yuv420p';
mkdirSync(dirname(OUT), {recursive: true});
try {
  execFileSync(
    FFMPEG,
    [
      '-v', 'error', '-y',
      '-i', MASTER,
      '-vf', scale,
      '-c:v', 'libx264',
      '-preset', PRESET,
      '-tune', 'animation',
      '-crf', CRF,
      '-pix_fmt', 'yuv420p',
      '-color_range', 'tv',
      '-colorspace', 'bt709',
      '-color_primaries', 'bt709',
      '-color_trc', 'bt709',
      '-movflags', '+faststart',
      // ÁUDIO É OBRIGATÓRIO NA ENTREGA: sem trilha e sem voz o TikTok é mudo.
      // Reencoda só o áudio para AAC (o vídeo continua sendo o mesmo master).
      '-c:a', 'aac',
      '-b:a', '192k',
      '-ar', '48000',
      '-ac', '2',
      OUT,
    ],
    {stdio: ['ignore', 'inherit', 'inherit']},
  );
} catch (e) {
  process.stderr.write(`ffmpeg falhou: ${String(e.message || e)}\n`);
  process.exit(1);
}

const d = probe(OUT);
let audioInfo = '';

// 2) specs de entrega
if (d.codec !== 'h264') problems.push(`codec ${d.codec} (esperado h264)`);
if (d.pixFmt !== 'yuv420p') problems.push(`pix_fmt ${d.pixFmt} (esperado yuv420p)`);
if (d.colorRange !== 'tv') problems.push(`color_range ${d.colorRange} (esperado tv)`);
if (d.width !== m.width || d.height !== m.height) {
  problems.push(`frame ${d.width}x${d.height} != master ${m.width}x${m.height}`);
}
if (Math.abs(d.duration - m.duration) > 0.05) {
  problems.push(`duração ${d.duration}s != master ${m.duration}s`);
}
if (d.frames !== m.frames) problems.push(`frames ${d.frames} != master ${m.frames}`);
const faststart = (() => {
  // 'moov' antes de 'mdat' = toca antes de baixar tudo
  const buf = readFileSync(OUT);
  const moov = buf.indexOf('moov');
  const mdat = buf.indexOf('mdat');
  return moov > 0 && (mdat < 0 || moov < mdat);
})();
if (!faststart) problems.push('sem moov antes de mdat (faststart) — não começa a tocar enquanto baixa');

// 2b) áudio: a entrega TEM que ter faixa de som (defeito "vídeo mudo")
{
  const hasAudio = (file) => {
    const r = spawnSync(FFPROBE, ['-v', 'error', '-select_streams', 'a', '-show_entries', 'stream=codec_name,channels,sample_rate', '-of', 'default=nw=1', file], {
      encoding: 'utf8',
    });
    return (r.stdout || '').trim();
  };
  const audioOut = hasAudio(OUT);
  const audioMaster = hasAudio(MASTER);
  if (!audioMaster) problems.push('master sem áudio — o render não mixou a trilha/voz (veja AudioTimeline)');
  if (!audioOut) problems.push('entrega sem faixa de áudio (vídeo mudo)');
  else audioInfo = audioOut.split('\n').join(' ');
}

// 3) PSNR: a entrega tem que ser o master (numa escala legível)
let psnrValue = null;
{
  // O ffmpeg do compositor NÃO traz o filtro `psnr` (build enxuto). Então a
  // prova é feita do jeito que a skill confia: extrai amostras de frame dos
  // dois arquivos e compara pixel a pixel no Node.
  const SAMPLES = 6;
  const tmp = join(tmpdir(), `safa-psnr-${process.pid}`);
  mkdirSync(tmp, {recursive: true});
  let mseSum = 0;
  let count = 0;
  let okSamples = 0;
  try {
    for (let i = 0; i < SAMPLES; i += 1) {
      const t = (m.duration * (i + 0.5)) / SAMPLES;
      const a = join(tmp, `a-${i}.png`);
      const b = join(tmp, `b-${i}.png`);
      const grab = (src, dst) =>
        execFileSync(FFMPEG, ['-v', 'error', '-y', '-ss', t.toFixed(3), '-i', src, '-frames:v', '1', dst]);
      try {
        grab(MASTER, a);
        grab(OUT, b);
      } catch {
        continue;
      }
      const A = decodePng(readFileSync(a));
      const B = decodePng(readFileSync(b));
      if (A.width !== B.width || A.height !== B.height) continue;
      for (let y = 0; y < A.height; y += 2) {
        for (let x = 0; x < A.width; x += 2) {
          const pa = px(A, x, y);
          const pb = px(B, x, y);
          for (let c = 0; c < 3; c += 1) {
            const d = pa[c] - pb[c];
            mseSum += d * d;
            count += 1;
          }
        }
      }
      okSamples += 1;
    }
  } finally {
    try {
      rmSync(tmp, {recursive: true, force: true});
    } catch {
      /* noop */
    }
  }
  if (count > 0 && okSamples > 0) {
    const mse = mseSum / count;
    psnrValue = mse === 0 ? 99 : 10 * Math.log10((255 * 255) / mse);
  }
}
if (psnrValue === null) problems.push('não consegui medir PSNR master x entrega');
else if (psnrValue < MIN_PSNR) {
  problems.push(`PSNR ${psnrValue.toFixed(1)} dB < ${MIN_PSNR} dB — a entrega perdeu cor/detalhe`);
}

const rel = OUT.replace(`${ROOT}/`, '');
const summary =
  `${rel} ${d.width}x${d.height} ${d.fps}fps ${d.duration.toFixed(3)}s ${d.codec}/${d.pixFmt}/${d.colorRange}` +
  ` ${(d.size / 1048576).toFixed(1)}MB` +
  ` audio[${audioInfo}]` +
  (psnrValue !== null ? ` PSNR ${psnrValue.toFixed(1)}dB` : '') +
  ` (master ${(m.size / 1048576).toFixed(1)}MB)`;

if (problems.length > 0) {
  for (const p of problems) process.stderr.write(`ERRO entrega: ${p}\n`);
  process.stderr.write(`[finalize] REPROVADO — ${basename(OUT)}\n`);
  process.exit(1);
}
process.stdout.write(`[finalize] OK ${summary}\n`);
