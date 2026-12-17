#!/usr/bin/env node
/**
 * action-stills.mjs — GATE 2 (roteiro ↔ cena).
 *
 * Cada frase de AÇÃO da narração ("não corra", "ele fareja a tampa", "o vidro
 * bate") tem um instante em ACTIONS (site/house/plan.js). Este script
 * renderiza exatamente esse quadro no enquadramento do vídeo (1080x1920,
 * fov 68, legenda queimada) e grava em out/stills/<id>.jpg.
 *
 * Por que existe: os gates de trajeto medem câmera; eles não sabem se a ação
 * narrada está na tela. Um still por frase é a única prova barata — 3 s cada,
 * contra 80 min de render.
 *
 * Uso: node scripts/action-stills.mjs [--only tv-sem-sinal,vidro-bate]
 */
import {openBrowser} from '@remotion/renderer';
import {readFileSync, writeFileSync, mkdirSync} from 'node:fs';
import {join} from 'node:path';
import {ACTIONS} from '../site/house/plan.js';

const env = JSON.parse(readFileSync('out/browser/env.json', 'utf8'));
process.env.LD_LIBRARY_PATH = [env.ldLibraryPath, process.env.LD_LIBRARY_PATH].filter(Boolean).join(':');

const argv = process.argv.slice(2);
const arg = (n, d) => (argv.includes(n) ? argv[argv.indexOf(n) + 1] : d);
const only = arg('--only', null);
const list = only ? ACTIONS.filter((a) => only.split(',').includes(a.id)) : ACTIONS;
const DIR = 'out/stills';
mkdirSync(DIR, {recursive: true});

const browser = await openBrowser('chrome', {
  browserExecutable: env.executable,
  chromiumOptions: {gl: 'swangle'},
});
const page = await browser.newPage({context: null, initialUrl: 'about:blank', logLevel: 'error'});
await page.evaluate(() => {
  location.href = 'http://127.0.0.1:4173/house/?aa=0';
});
for (let i = 0; i < 120; i++) {
  if (await page.evaluate(() => !!window.__captureFrame).catch(() => false)) break;
  await new Promise((r) => setTimeout(r, 400));
}
// primeiro quadro esquenta o shader; sem isso o 1º still sai preto
await page.evaluate(() => window.__captureFrame(0, {w: 1080, h: 1920, q: 0.9}));

const t0 = Date.now();
for (const a of list) {
  const dataUrl = await page.evaluate(
    (t) => window.__captureFrame(t, {w: 1080, h: 1920, q: 0.92}),
    a.t,
  );
  const file = join(DIR, `${a.id}.jpg`);
  writeFileSync(file, Buffer.from(String(dataUrl).split(',')[1] ?? '', 'base64'));
  console.log(`${String(a.t).padStart(6)} s  ${file.padEnd(34)} "${a.phrase}"`);
}
await browser.close({silent: true});
console.log(`\n${list.length} stills em ${((Date.now() - t0) / 1000).toFixed(0)} s → ${DIR}/`);
