#!/usr/bin/env node
/**
 * check-audio.mjs — gate G9: **o vídeo não pode sair mudo**.
 *
 * O defeito que este gate existe para impedir: render APROVADO, imagem
 * impecável, e o arquivo entregue sem NENHUMA faixa de áudio. Um TikTok mudo
 * não retém ninguém, então "tem som" passou a ser critério de entrega.
 *
 * O que ele prova (sem browser, sem render):
 *   A1 BED            public/audio/bed.mp3 existe e cobre a duração da história
 *   A2 VO_POR_BEAT    todo beat tem public/audio/vo/<story>/<beat>.mp3 e o
 *                     clipe CABE no beat (não invade o próximo)
 *   A3 SFX_DECLARADO  todo nome em `beat.sfx` existe em public/audio/sfx/
 *   A4 NADA_SEM_CUE   beat com `narration` não vazio tem locução (pega beat
 *                     novo esquecido na hora de gravar a voz)
 *   A5 SILENCIO_MORTO nenhum trecho longo da história sem voz nem SFX
 *                     (> 6 s = buraco de retenção)
 *
 * Uso:
 *   node scripts/check-audio.mjs                # todas as histórias
 *   node scripts/check-audio.mjs --story cidade
 *   node scripts/check-audio.mjs --json
 *
 * Exit: 0 = aprovado, 1 = reprovado.
 */

import {existsSync, statSync} from 'node:fs';
import {dirname, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createRequire} from 'node:module';
import {execFileSync, spawnSync} from 'node:child_process';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const argv = process.argv.slice(2);
const flag = (name, def = null) => {
  const i = argv.indexOf(name);
  return i >= 0 && argv[i + 1] && !argv[i + 1].startsWith('--') ? argv[i + 1] : def;
};
const onlyStory = flag('--story');
const jsonOut = argv.includes('--json');

const FFPROBE = join(ROOT, 'node_modules/@remotion/compositor-linux-x64-gnu/ffprobe');
const TSC_OUT = join(ROOT, 'out/tsc');
const AUDIO = join(ROOT, 'public/audio');

/** Duração real do arquivo (s), lida por ffprobe. -1 se não decodifica. */
function duration(file) {
  if (!existsSync(file)) return -1;
  const r = spawnSync(FFPROBE, ['-v', 'error', '-show_entries', 'format=duration', '-of', 'default=nw=1:nk=1', file], {
    encoding: 'utf8',
  });
  const v = parseFloat((r.stdout || '').trim());
  return Number.isFinite(v) ? v : -1;
}

// --- código compartilhado (mesmo que o Remotion usa) ------------------------
execFileSync(
  'npx',
  ['tsc', '-p', 'tsconfig.json', '--module', 'commonjs', '--moduleResolution', 'node10', '--outDir', 'out/tsc', '--noEmit', 'false'],
  {cwd: ROOT, stdio: 'ignore'},
);
const require = createRequire(import.meta.url);
const timing = require(join(TSC_OUT, 'src/timing.js'));
const cidade = require(join(TSC_OUT, 'src/stories/cidade.js'));
const cozinha = require(join(TSC_OUT, 'src/stories/cozinha.js'));
const {FPS} = require(join(TSC_OUT, 'src/styles/tokens.js'));

const MAPS = [
  {name: 'porta', beats: timing.BEATS, duration: timing.DURATION_FRAMES, bed: 'bed.mp3'},
  {name: 'cidade', beats: cidade.CIDADE_BEATS, duration: cidade.CIDADE_DURATION_FRAMES, bed: 'bed.mp3'},
  {name: 'cozinha', beats: cozinha.COZINHA_BEATS, duration: cozinha.COZINHA_DURATION_FRAMES, bed: 'bed-horror.mp3'},
].filter((m) => !onlyStory || m.name === onlyStory);

const errors = [];
const notes = [];
const rows = [];
const err = (id, msg) => errors.push(`${id} ${msg}`);
const note = (msg) => notes.push(msg);

for (const map of MAPS) {
  const storySec = map.duration / FPS;
  // A1 — trilha DA HISTÓRIA (cada uma pode ter a sua cama sonora)
  const bedFile = map.bed ?? 'bed.mp3';
  const bed = join(AUDIO, bedFile);
  const bedDur = duration(bed);
  if (bedDur < 0) {
    err('A1', `public/audio/${bedFile} ausente ou ilegível (rode: node scripts/make-audio.mjs)`);
  } else if (bedDur + 0.05 < storySec) {
    err('A1', `${bedFile} tem ${bedDur.toFixed(2)}s e a história "${map.name}" tem ${storySec.toFixed(2)}s`);
  }

  for (const beat of map.beats) {
    const beatSec = (beat.end - beat.start) / FPS;
    const voFile = join(AUDIO, 'vo', map.name, `${beat.id}.mp3`);
    const voDur = duration(voFile);

    // A2 — locução por beat
    if (voDur < 0) {
      err('A2', `beat "${beat.id}": falta public/audio/vo/${map.name}/${beat.id}.mp3`);
    } else if (voDur > beatSec + 0.15) {
      err(
        'A2',
        `beat "${beat.id}": voz de ${voDur.toFixed(2)}s não cabe no beat de ${beatSec.toFixed(2)}s ` +
          `(vai invadir o próximo — encurte a fala ou aumente o beat)`,
      );
    } else if (voDur < Math.min(0.8, beatSec * 0.25)) {
      err('A2', `beat "${beat.id}": voz de ${voDur.toFixed(2)}s é curta demais para ${beatSec.toFixed(2)}s de beat`);
    }

    // A4 — beat com narração mas sem voz
    if (beat.narration && beat.narration.trim() && voDur < 0) {
      err('A4', `beat "${beat.id}" tem narração e está sem voz`);
    }

    // A3 — SFX declarados
    for (const sfx of beat.sfx ?? []) {
      const f = join(AUDIO, 'sfx', sfx);
      if (!existsSync(f) || statSync(f).size < 1000) {
        err('A3', `beat "${beat.id}": SFX "${sfx}" não existe em public/audio/sfx/`);
      }
    }

    rows.push({
      story: map.name,
      beat: beat.id,
      start: beat.start,
      beatSec: Number(beatSec.toFixed(2)),
      voSec: voDur < 0 ? null : Number(voDur.toFixed(2)),
      sfx: (beat.sfx ?? []).join(','),
    });
  }

  // A5 — buracos de silêncio
  const cues = [];
  for (const beat of map.beats) {
    const t0 = beat.start / FPS;
    const voDur = duration(join(AUDIO, 'vo', map.name, `${beat.id}.mp3`));
    cues.push({t0, t1: t0 + Math.max(0.2, voDur)});
    for (const sfx of beat.sfx ?? []) {
      const d = duration(join(AUDIO, 'sfx', sfx));
      if (d > 0) cues.push({t0, t1: t0 + d});
    }
  }
  cues.sort((a, b) => a.t0 - b.t0);
  let cursor = 0;
  for (const c of cues) {
    if (c.t0 - cursor > 6) {
      err('A5', `"${map.name}": ${(c.t0 - cursor).toFixed(1)}s sem voz nem SFX entre ${cursor.toFixed(1)}s e ${c.t0.toFixed(1)}s`);
    }
    cursor = Math.max(cursor, c.t1);
  }
  if (storySec - cursor > 6) {
    err('A5', `"${map.name}": ${(storySec - cursor).toFixed(1)}s finais sem voz nem SFX`);
  }
}

// --- saída ------------------------------------------------------------------
if (jsonOut) {
  console.log(JSON.stringify({ok: errors.length === 0, rows, errors, notes}, null, 2));
} else {
  console.log('Gate de áudio (G9) — o vídeo não pode sair mudo');
  console.log(`  trilhas: ${MAPS.map((m) => `${m.bed ?? 'bed.mp3'}=${(duration(join(AUDIO, m.bed ?? 'bed.mp3')) || 0).toFixed(1)}s`).join(' ')}`);
  for (const r of rows) {
    const vo = r.voSec === null ? 'SEM VOZ' : `${r.voSec.toFixed(2)}s`;
    const fit = r.voSec !== null && r.voSec <= r.beatSec ? ' ' : '!';
    console.log(
      `  ${fit} ${r.story.padEnd(6)} ${r.beat.padEnd(10)} ${r.start.toString().padStart(4)}f  ` +
        `beat ${r.beatSec.toFixed(2)}s  voz ${vo.padStart(7)}  sfx ${r.sfx || '-'}`,
    );
  }
  for (const n of notes) console.log(`  · ${n}`);
  for (const e of errors) console.log(`  ERRO ${e}`);
  console.log(errors.length === 0 ? '\n[audio] APROVADO' : `\n[audio] REPROVADO (${errors.length} erro(s))`);
}

process.exit(errors.length === 0 ? 0 : 1);
