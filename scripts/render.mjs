#!/usr/bin/env node
/**
 * Orquestrador de render: sobe o Chromium (WebGL2/SwiftShader), serve a cena e
 * captura frames determinísticos via window.__renderFrame(t).
 *
 *   node scripts/render.mjs --still 1.0 --out lookdev.png
 *   node scripts/render.mjs --frames 0 239 --dir out/frames
 *   node scripts/render.mjs --sheet out/frames --out contact_sheet.jpg
 */
import { writeFileSync, mkdirSync, existsSync, readFileSync } from 'node:fs';
import { join, dirname, isAbsolute } from 'node:path';
import { fileURLToPath } from 'node:url';
import { execFileSync } from 'node:child_process';
import { startServer } from './server.mjs';
import { launch } from './browser.mjs';
const FPS = 24;
const DURATION = 10.0;

const ROOT = dirname(dirname(fileURLToPath(import.meta.url)));
const FFMPEG = join(ROOT, 'node_modules/@ffmpeg-installer/linux-x64/ffmpeg');

const args = process.argv.slice(2);
const arg = (name, def = null) => {
  const i = args.indexOf(`--${name}`);
  return i >= 0 ? args[i + 1] : def;
};
const has = (name) => args.includes(`--${name}`);

const W = 1080;
const H = 1920;

async function withPage(fn) {
  const { server, port } = await startServer(ROOT);
  const browser = await launch({ width: W, height: H });
  try {
    const page = await browser.newPage();
    page.on('console', (m) => {
      const txt = m.text();
      if (txt.startsWith('INIT_FAIL') || m.type() === 'error') console.log('[page]', txt);
    });
    page.on('pageerror', (e) => console.log('[pageerror]', e.message));
    await page.goto(`http://localhost:${port}/`, { waitUntil: 'load', timeout: 240000 });
    await page.waitForFunction('window.__ready === true || window.__error', { timeout: 420000 });
    const err = await page.evaluate(() => window.__error || null);
    if (err) throw new Error('init da cena falhou: ' + err);
    return await fn(page);
  } finally {
    await browser.close();
    server.close();
  }
}

const savePNG = (file, dataUrl) => {
  const b64 = dataUrl.split(',')[1];
  writeFileSync(file, Buffer.from(b64, 'base64'));
};

async function main() {
  const t0 = Date.now();

  if (has('stills')) {
    const times = arg('stills', '1.0').split(',').map(Number);
    const dir = isAbsolute(arg('dir','')) ? arg('dir') : join(ROOT, arg('dir', 'out/diag'));
    mkdirSync(dir, { recursive: true });
    await withPage(async (page) => {
      for (const t of times) {
        const t1 = Date.now();
        const data = await page.evaluate((tt) => window.__renderFrame(tt), t);
        const file = join(dir, `t_${t.toFixed(2)}.png`);
        savePNG(file, data);
        console.log('t=' + t, '→', file, ((Date.now() - t1) / 1000).toFixed(2) + 's');
      }
    });
    console.log('tempo total:', ((Date.now() - t0) / 1000).toFixed(1) + 's');
    return;
  }

  if (has('still')) {
    const t = parseFloat(arg('still', '1.0'));
    const outFile = isAbsolute(arg('out','')) ? arg('out') : join(ROOT, arg('out', 'lookdev.png'));
    await withPage(async (page) => {
      const data = await page.evaluate((tt) => window.__renderFrame(tt), t);
      savePNG(outFile, data);
      console.log('frame', t, '→', outFile);
    });
    console.log('tempo:', ((Date.now() - t0) / 1000).toFixed(1) + 's');
    return;
  }

  if (has('frames')) {
    const start = parseInt(arg('frames', '0'), 10);
    const end = parseInt(args[args.indexOf('--frames') + 2] ?? String(Math.round(FPS * DURATION) - 1), 10);
    const dir = isAbsolute(arg('dir','')) ? arg('dir') : join(ROOT, arg('dir', 'out/frames'));
    mkdirSync(dir, { recursive: true });
    const total = end - start + 1;
    let done = 0;
    const tStart = Date.now();
    await withPage(async (page) => {
      for (let f = start; f <= end; f++) {
        const t = f / FPS;
        const file = join(dir, `f_${String(f).padStart(4, '0')}.png`);
        if (existsSync(file) && !has('force')) {
          done++;
          continue;
        }
        const data = await page.evaluate((tt) => window.__renderFrame(tt), t);
        savePNG(file, data);
        done++;
        if (done % 10 === 0 || done === total) {
          const el = (Date.now() - tStart) / 1000;
          const per = el / done;
          console.log(
            `frame ${f} (${done}/${total})  ${per.toFixed(2)}s/frame  restante ${((per * (total - done)) / 60).toFixed(1)} min`
          );
        }
      }
    });
    console.log('render concluído em', ((Date.now() - t0) / 1000).toFixed(1) + 's');
    return;
  }

  if (has('sheet')) {
    // 4 quadros, um por plano: 1,0 s / 3,4 s / 6,6 s / 9,7 s
    const dir = join(ROOT, arg('dir', 'out/frames'));
    const out = join(ROOT, arg('out', 'contact_sheet.jpg'));
    const picks = [
      { f: Math.round(1.0 * FPS), label: 'PLANO 1  0,0-2,0s  close 1,2m  dolly-in' },
      { f: Math.round(3.4 * FPS), label: 'PLANO 2  2,0-5,0s  medio 2,4m  orbit 30' },
      { f: Math.round(6.6 * FPS), label: 'PLANO 3  5,0-8,0s  aberto 4,0m  pan lateral' },
      { f: Math.round(9.7 * FPS), label: 'PLANO 4  8,0-10,0s  estatico  corte' },
    ];
    const inputs = [];
    for (const p of picks) {
      const src = join(dir, `f_${String(p.f).padStart(4, '0')}.png`);
      if (!existsSync(src)) throw new Error('frame faltando: ' + src);
      inputs.push(src);
    }
    // grade 2x2 com tarja de legenda e borda fina
    const filter = [
      `[0:v]scale=540:960,drawbox=y=896:w=540:h=64:color=0x0B1020@0.85:t=fill,drawtext=fontfile=/tmp/fonts/fonts/Open_Sans/OpenSans-Regular.ttf:text='PLANO 1 · 0,0-2,0s · close 1,2m · dolly-in':fontcolor=white:fontsize=19:x=14:y=916[v0]`,
      `[1:v]scale=540:960,drawbox=y=896:w=540:h=64:color=0x0B1020@0.85:t=fill,drawtext=fontfile=/tmp/fonts/fonts/Open_Sans/OpenSans-Regular.ttf:text='PLANO 2 · 2,0-5,0s · medio 2,4m · orbit 30':fontcolor=white:fontsize=19:x=14:y=916[v1]`,
      `[2:v]scale=540:960,drawbox=y=896:w=540:h=64:color=0x0B1020@0.85:t=fill,drawtext=fontfile=/tmp/fonts/fonts/Open_Sans/OpenSans-Regular.ttf:text='PLANO 3 · 5,0-8,0s · aberto 4,0m · pan lateral':fontcolor=white:fontsize=19:x=14:y=916[v2]`,
      `[3:v]scale=540:960,drawbox=y=896:w=540:h=64:color=0x0B1020@0.85:t=fill,drawtext=fontfile=/tmp/fonts/fonts/Open_Sans/OpenSans-Regular.ttf:text='PLANO 4 · 8,0-10,0s · estatico · corte seco':fontcolor=white:fontsize=19:x=14:y=916[v3]`,
      `[v0][v1]hstack[top]`,
      `[v2][v3]hstack[bot]`,
      `[top][bot]vstack,pad=16:16:16:16:color=0x05070f[out]`,
    ].join(';');
    execFileSync(FFMPEG, [
      '-y', '-hide_banner', '-loglevel', 'error',
      ...inputs.flatMap((f) => ['-i', f]),
      '-filter_complex', filter, '-map', '[out]', '-frames:v', '1', '-q:v', '2', out,
    ]);
    console.log('contact sheet →', out);
    return;
  }

  console.log('uso: --still t --out arquivo | --frames inicio fim --dir pasta | --sheet --dir pasta --out arquivo');
}

main().catch((e) => {
  console.error('ERRO:', e.message);
  process.exit(1);
});
