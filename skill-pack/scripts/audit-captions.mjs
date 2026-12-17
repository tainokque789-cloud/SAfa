#!/usr/bin/env node
/**
 * audit-captions.mjs — PORTÃO 1 (legenda e títulos) do vídeo vertical.
 *
 * O que valida, no MESMO código que desenha a legenda do vídeo:
 *   · 3 a 6 palavras por troca ................ (o TikTok corta texto longo)
 *   · no máximo 2 linhas
 *   · o texto cabe na largura segura (84% do quadro)
 *   · a legenda fica ACIMA da UI do TikTok (pé do quadro livre)
 *   · não existe buraco: todo instante com voz tem legenda
 *   · nenhum TÍTULO de capítulo queimado no quadro
 *
 * Exit 1 se qualquer regra falhar. Uso: node scripts/audit-captions.mjs
 */
import {openBrowser} from '@remotion/renderer';
import {readFileSync} from 'node:fs';

const env = JSON.parse(readFileSync('out/browser/env.json', 'utf8'));
process.env.LD_LIBRARY_PATH = [env.ldLibraryPath, process.env.LD_LIBRARY_PATH].filter(Boolean).join(':');

const browser = await openBrowser('chrome', {
  browserExecutable: env.executable,
  chromiumOptions: {gl: 'swangle'},
});
const page = await browser.newPage({context: null, initialUrl: 'about:blank', logLevel: 'error'});
await page.evaluate(() => {
  location.href = 'http://127.0.0.1:4173/house/?aa=0';
});
for (let i = 0; i < 120; i++) {
  if (await page.evaluate(() => !!window.__captionAudit).catch(() => false)) break;
  await new Promise((r) => setTimeout(r, 400));
}
const rows = await page.evaluate(() => window.__captionAudit(1080, 1920));
await browser.close({silent: true});

const W = 1080;
const H = 1920;
let fails = 0;
const ok = (m) => console.log(`  ✓ ${m}`);
const bad = (m) => {
  fails += 1;
  console.log(`  ✗ ${m}`);
};

console.log(`legenda: ${rows.length} trocas em ${rows[rows.length - 1].t1.toFixed(1)} s\n`);

const tooFew = rows.filter((r) => r.words < 3);
const tooMany = rows.filter((r) => r.words > 6);
if (tooFew.length) bad(`${tooFew.length} troca(s) com menos de 3 palavras: ` + tooFew.map((r) => `${r.t0}s "${r.text}"`).join(' · '));
if (tooMany.length) bad(`${tooMany.length} troca(s) com mais de 6 palavras: ` + tooMany.map((r) => `${r.t0}s "${r.text}"`).join(' · '));
if (!tooFew.length && !tooMany.length) {
  const sizes = rows.map((r) => r.words);
  ok(`3 a 6 palavras por troca (mín ${Math.min(...sizes)}, máx ${Math.max(...sizes)})`);
}

const tall = rows.filter((r) => r.lines > 2);
if (tall.length) bad(`${tall.length} troca(s) em mais de 2 linhas: ` + tall.map((r) => `${r.t0}s (${r.lines} linhas) "${r.text}"`).join(' · '));
else ok('nenhuma troca passa de 2 linhas');

const wide = rows.filter((r) => r.widest > r.maxW);
if (wide.length) bad(`${wide.length} troca(s) estourando a largura segura`);
else ok(`texto dentro de 84% da largura (pior caso ${Math.max(...rows.map((r) => r.widest))}px de ${rows[0].maxW}px)`);

// pé do quadro: a rodinha de botões do TikTok vive nos últimos ~12%
const lowBottom = rows.filter((r) => r.bottomPct > 88);
if (lowBottom.length) bad(`legenda entrando na UI do TikTok (${lowBottom.length} trocas com base abaixo de 88%)`);
else ok(`legenda acima da UI (base a ${rows[0].bottomPct}% da altura, topo a ${Math.min(...rows.map((r) => r.topPct))}%)`);

// buracos: nenhum instante sem legenda entre a primeira e a última troca
const gaps = [];
for (let i = 1; i < rows.length; i++) {
  const d = rows[i].t0 - rows[i - 1].t1;
  if (d > 0.12) gaps.push(`${rows[i - 1].t1.toFixed(2)}→${rows[i].t0.toFixed(2)} (${d.toFixed(2)} s)`);
}
if (gaps.length) bad(`buraco(s) sem legenda: ${gaps.join(' · ')}`);
else ok('legenda contínua (sem buraco entre trocas)');

const durs = rows.map((r) => r.dur);
console.log(`\n  ritmo: troca a cada ${(durs.reduce((a, b) => a + b, 0) / durs.length).toFixed(2)} s (mín ${Math.min(...durs).toFixed(2)} · máx ${Math.max(...durs).toFixed(2)})`);

// título: o desenho não existe mais no caminho do vídeo
const hasTitle = readFileSync('site/house/preview.js', 'utf8').includes('beat.title.toUpperCase()');
if (hasTitle) bad('ainda existe título de capítulo sendo desenhado no quadro');
else ok('nenhum título de capítulo queimado no quadro');

console.log(fails ? `\n${fails} PROBLEMA(S)` : '\nPORTÃO OK');
process.exit(fails ? 1 : 0);
