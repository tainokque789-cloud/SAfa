#!/usr/bin/env node
/**
 * key-still.mjs — transforma o render do Sculta em PNG com ALFA real, pronto
 * para composição 2D-em-3D no Remotion.
 *
 * Problema: o renderer de estúdio do Sculta pinta fundo claro opaco e a
 * etiqueta "FRONT" no canto. Sobre o nosso fundo escuro isso viraria uma
 * moldura branca.
 *
 * Solução determinística (sem chroma key frágil): mede o rodapé neon e
 * descarta o alfa de TODO pixel fora do envelope (parede 5 m + chão 0,4 m).
 * Cor, anti-aliasing e sombreamento do interior ficam intactos.
 *
 * Uso:
 *   node scripts/key-still.mjs --all
 *   node scripts/key-still.mjs --in out/sculta/room-front.png --out public/stills/room-front.png
 *
 * Exit: 0 = ok, 1 = falha.
 */

import {readFileSync, writeFileSync, existsSync, readdirSync, mkdirSync} from 'node:fs';
import {basename, dirname, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {decodePng, encodePng} from './lib/png.mjs';
import {measureStill} from './lib/measure.mjs';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const argv = process.argv.slice(2);
const flag = (name, fallback) => {
  const i = argv.indexOf(name);
  return i > -1 && argv[i + 1] ? argv[i + 1] : fallback;
};
const ENVELOPE = JSON.parse(readFileSync(join(ROOT, 'scenes/envelope.json'), 'utf8'));

function keyOne({input, output, padPx = 2}) {
  if (!existsSync(input)) throw new Error(`still ausente: ${input}`);
  const img = decodePng(readFileSync(input));
  const m = measureStill(img, ENVELOPE);
  if (m.problems.length > 0) {
    throw new Error(`${basename(input)}: ${m.problems[0]}`);
  }
  const box = m.blankBox;
  const left = Math.max(0, box.left - padPx);
  const right = Math.min(img.width - 1, box.right + padPx);
  const top = Math.max(0, box.top - padPx);
  const bottom = Math.min(img.height - 1, box.bottom + padPx);

  const rgba = new Uint8Array(img.width * img.height * 4);
  let kept = 0;
  for (let y = 0; y < img.height; y += 1) {
    const rowIn = y >= top && y <= bottom;
    for (let x = 0; x < img.width; x += 1) {
      const src = (y * img.width + x) * img.channels;
      const dst = (y * img.width + x) * 4;
      rgba[dst] = img.data[src];
      rgba[dst + 1] = img.data[src + 1];
      rgba[dst + 2] = img.data[src + 2];
      const keep = rowIn && x >= left && x <= right;
      rgba[dst + 3] = keep ? 255 : 0;
      if (keep) kept += 1;
    }
  }
  mkdirSync(dirname(output), {recursive: true});
  writeFileSync(output, encodePng(img.width, img.height, rgba));
  return {keptPct: (kept / (img.width * img.height)) * 100, scale: m.scale, box};
}

function main() {
  if (argv.includes('--all')) {
    const dir = join(ROOT, 'out/sculta');
    if (!existsSync(dir)) throw new Error('out/sculta não existe — rode npm run sculta:scene primeiro');
    const files = readdirSync(dir).filter((f) => f.endsWith('-front.png'));
    if (files.length === 0) throw new Error('nenhum *-front.png em out/sculta');
    for (const file of files.sort()) {
      const r = keyOne({input: join(dir, file), output: join(ROOT, 'public/stills', file)});
      console.log(
        `[key] ${file} -> public/stills/${file}  (${r.keptPct.toFixed(1)}% de geometria, ` +
          `${r.scale.toFixed(2)} px/m, box ${r.box.left},${r.box.top})`,
      );
    }
    return;
  }

  const input = resolve(ROOT, flag('--in', 'out/sculta/door-closed-front.png'));
  const output = resolve(ROOT, flag('--out', `public/stills/${basename(input)}`));
  const r = keyOne({input, output});
  console.log(`[key] ${basename(input)} -> ${output.replace(ROOT + '/', '')} (${r.keptPct.toFixed(1)}% geometria)`);
}

try {
  main();
} catch (err) {
  console.error(`[key] ${err.message}`);
  process.exit(1);
}
