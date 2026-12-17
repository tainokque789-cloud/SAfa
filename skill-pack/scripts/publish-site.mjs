#!/usr/bin/env node
/**
 * publish-site.mjs — publica o vídeo de ENTREGA no site do player.
 *
 * Copia (não move) o arquivo aprovado pelo G8 para `site/media/`, junto com o
 * poster. `site/media/` é gitignored: o que se versiona é o HTML + o servidor;
 * o MP4 é artefato de entrega (grande, gerado).
 *
 * Uso:
 *   node scripts/publish-site.mjs                      # out/video/cozinha-entrega.mp4
 *   node scripts/publish-site.mjs --src out/video/x-entrega.mp4 --name x
 */

import {copyFileSync, mkdirSync, existsSync, statSync} from 'node:fs';
import {dirname, join, resolve, basename} from 'node:path';
import {fileURLToPath} from 'node:url';
import {execFileSync} from 'node:child_process';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const argv = process.argv.slice(2);
const flag = (name, def) => {
  const i = argv.indexOf(name);
  return i >= 0 && argv[i + 1] ? argv[i + 1] : def;
};

const SRC = resolve(ROOT, flag('--src', 'out/video/cozinha-entrega.mp4'));
const NAME = flag('--name', 'cozinha');
const POSTER_AT = flag('--poster-at', '1.2');
const MEDIA = join(ROOT, 'site/media');

if (!existsSync(SRC)) {
  console.error(`[site] não achei ${SRC} — rode a prova (npm run proof:cozinha) primeiro`);
  process.exit(1);
}

mkdirSync(MEDIA, {recursive: true});
const mp4 = join(MEDIA, `${NAME}.mp4`);
copyFileSync(SRC, mp4);

// poster: um frame do próprio vídeo (nada de imagem inventada)
const poster = join(MEDIA, `${NAME}-poster.jpg`);
const ffmpeg = existsSync(join(ROOT, 'node_modules/@remotion/compositor-linux-x64-gnu/ffmpeg'))
  ? join(ROOT, 'node_modules/@remotion/compositor-linux-x64-gnu/ffmpeg')
  : 'ffmpeg';
try {
  execFileSync(ffmpeg, ['-y', '-v', 'error', '-ss', POSTER_AT, '-i', mp4, '-frames:v', '1', '-q:v', '3', poster], {
    stdio: ['ignore', 'ignore', 'inherit'],
  });
} catch {
  console.error('[site] não consegui gerar o poster (o player cai no frame 0)');
}

const mb = (f) => (statSync(f).size / 1048576).toFixed(1);
console.log(`[site] ${basename(mp4)} (${mb(mp4)} MB) + ${basename(poster)} em site/media/`);
console.log('[site] agora: npm run site  →  http://0.0.0.0:4173');
