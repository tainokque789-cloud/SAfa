/**
 * render-house.mjs — grava o tour de 93 s da CASA em vídeo de entrega.
 *
 * Por que existe: o preview no navegador depende do celular de quem assiste
 * (peso da cena, resolução, travadas). O vídeo é o mesmo conteúdo, mas
 * determinístico: cada quadro é `__captureFrame(t)` com t = frame/30, então não
 * existe queda de fps, não existe degradação de resolução e a legenda está
 * queimada dentro do quadro (o ffmpeg daqui não tem fontconfig para drawtext).
 *
 * Uso:
 *   node scripts/render-house.mjs                       # tudo, 1080x1920, 30 fps
 *   node scripts/render-house.mjs --from 84 --to 93     # só um trecho
 *   node scripts/render-house.mjs --no-encode           # só os quadros
 *
 * Saída: /tmp/casa-frames/*.jpg + out/video/casa-3d.mp4 (com áudio mixado).
 */
import {openBrowser} from '@remotion/renderer';
import {existsSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import {dirname, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const argv = process.argv.slice(2);
const arg = (name, fallback) => {
  const i = argv.indexOf(name);
  return i >= 0 ? argv[i + 1] : fallback;
};
const flag = (name) => argv.includes(name);

const URL_ = arg('--url', 'http://127.0.0.1:4173/');
const W = Number(arg('--w', '1080'));
const H = Number(arg('--h', '1920'));
const FPS = Number(arg('--fps', '30'));
const TOTAL = Number(arg('--total', '93'));
const FROM = Number(arg('--from', '0'));
const TO = Number(arg('--to', String(TOTAL)));
const FRAMES = resolve(ROOT, arg('--frames', '/tmp/casa-frames'));
const OUT = resolve(ROOT, arg('--out', 'out/video/casa-3d.mp4'));
const Q = arg('--quality', '0.95');

const env = JSON.parse(readFileSync(join(ROOT, 'out/browser/env.json'), 'utf8'));
process.env.LD_LIBRARY_PATH = [env.ldLibraryPath, process.env.LD_LIBRARY_PATH].filter(Boolean).join(':');
const FFMPEG = join(ROOT, 'node_modules/@remotion/compositor-linux-x64-gnu/ffmpeg');

/* ─────────────────────────────────────────────────────────────── 1. quadros */
if (!flag('--no-render')) {
  if (existsSync(FRAMES) && flag('--fresh')) rmSync(FRAMES, {recursive: true, force: true});
  mkdirSync(FRAMES, {recursive: true});
  const n0 = Math.round(FROM * FPS);
  const n1 = Math.round(TO * FPS);
  const browser = await openBrowser('chrome', {
    browserExecutable: env.executable,
    chromiumOptions: {gl: 'swangle'},
  });
  const page = await browser.newPage({context: null, initialUrl: 'about:blank', logLevel: 'error'});
  await page.evaluate((u) => { location.href = u; }, URL_);
  // boot da cena (módulos + geometria + merge): ~6 s no swangle
  for (let i = 0; i < 40; i++) {
    const ok = await page.evaluate(() => !!window.__captureFrame).catch(() => false);
    if (ok) break;
    await new Promise((r) => setTimeout(r, 500));
  }
  const ok = await page.evaluate(() => !!window.__captureFrame);
  if (!ok) {
    console.error('a cena não subiu:', await page.evaluate(() => document.body.innerText.slice(0, 400)));
    await browser.close({silent: true});
    process.exit(1);
  }
  // aquece: o primeiro quadro compila shaders e não deve contar no tempo
  await page.evaluate(([w, h, q]) => window.__captureFrame(0, {w, h, q}), [W, H, Number(Q)]);

  // --stills t1,t2,... : só quadros soltos, no enquadramento EXATO do vídeo
  const stills = arg('--stills', null);
  if (stills) {
    for (const tt of stills.split(',').map(Number)) {
      const t1 = Date.now();
      const dataUrl = await page.evaluate(
        ([t, w, h, q]) => window.__captureFrame(t, {w, h, q}),
        [tt, W, H, Number(Q)],
      );
      const out = `/tmp/still-${String(tt).replace('.', '_')}.jpg`;
      writeFileSync(out, Buffer.from(String(dataUrl).split(',')[1] ?? '', 'base64'));
      console.log(out, `${Date.now() - t1} ms`);
    }
    console.log('stats', JSON.stringify(await page.evaluate(() => window.__stats())));
    await browser.close({silent: true});
    process.exit(0);
  }

  const t0 = Date.now();
  let lastLog = 0;
  for (let n = n0; n < n1; n++) {
    const t = n / FPS;
    const dataUrl = await page.evaluate(
      ([tt, w, h, q]) => window.__captureFrame(tt, {w, h, q}),
      [t, W, H, Number(Q)],
    );
    const b64 = String(dataUrl).split(',')[1] ?? '';
    writeFileSync(join(FRAMES, `f${String(n).padStart(5, '0')}.jpg`), Buffer.from(b64, 'base64'));
    if (n - n0 >= lastLog) {
      const done = n - n0 + 1;
      const per = (Date.now() - t0) / done / 1000;
      const left = (n1 - n0 - done) * per;
      console.log(
        `quadro ${n + 1}/${n1} t=${t.toFixed(2)}s · ${per.toFixed(2)}s/quadro · ` +
        `faltam ${(left / 60).toFixed(1)} min`,
      );
      lastLog += Math.max(1, Math.round(FPS * 2));
    }
  }
  await browser.close({silent: true});
  console.log(`quadros prontos em ${FRAMES} (${readdirSync(FRAMES).length} arquivos)`);
}

/* ─────────────────────────────────────────────────────────── 1.5 efeitos */
// Os SFX são sintetizados por scripts/make-sfx.mjs. Aqui eles são somados numa
// ÚNICA faixa de 93 s (em vez de ~70 inputs no ffmpeg): passo alternado nas
// caminhadas, porta, sting nos três aparecimentos do urso, coração no fim,
// respiração, vidro e o pote arrastando na bancada.
const SFX = join(FRAMES, 'sfx.wav');
{
  const SR = 48000;
  const readWav = (file) => {
    const b = readFileSync(file);
    let off = 12;
    let dataOff = 0;
    let n = 0;
    while (off < b.length - 8) {
      const id = b.toString('ascii', off, off + 4);
      const size = b.readUInt32LE(off + 4);
      if (id === 'data') {
        dataOff = off + 8;
        n = Math.floor(size / 2);
        break;
      }
      off += 8 + size + (size % 2);
    }
    const out = new Float32Array(n);
    for (let i = 0; i < n; i++) out[i] = b.readInt16LE(dataOff + i * 2) / 32768;
    return out;
  };
  const track = new Float32Array(Math.round(TOTAL * SR));
  const put = (name, at, gain) => {
    const file = join(ROOT, `site/media/audio/sfx/${name}.wav`);
    if (!existsSync(file)) return;
    const src = readWav(file);
    const start = Math.round(at * SR);
    for (let i = 0; i < src.length; i++) {
      const j = start + i;
      if (j >= 0 && j < track.length) track[j] += src[i] * gain;
    }
  };
  // passos nas caminhadas (alternando o pé)
  const walks = [[9.2, 22.6], [43.0, 51.8], [63.9, 71.2], [83.6, 87.2]];
  let foot = 0;
  for (const [a, b] of walks) {
    for (let t = a; t < b; t += 0.56) {
      put('passo', t, foot % 2 ? 0.5 : 0.62);
      foot += 1;
    }
  }
  put('estalo', 4.18, 0.9);    // a TV perde o sinal
  put('chiado', 4.2, 1.0);
  // o corredor PISCA em 12,1/12,46/14,75 e a cozinha em 45,5/46/47,3: o som
  // tem de bater junto, senão a queda de luz parece falha de render
  put('porta', 12.06, 0.34);
  put('porta', 45.48, 0.3);
  put('porta', 16.35, 0.55);   // porta da cozinha abrindo
  put('porta', 84.6, 0.6);     // porta do quarto
  put('sting', 23.05, 0.75);   // o urso na cozinha
  put('sting', 50.1, 0.7);     // o urso na garagem
  put('sting', 86.1, 0.9);     // o urso no quarto (último plano)
  put('respiro', 4.6, 0.5);
  put('respiro', 7.9, 0.42);
  put('respiro', 20.4, 0.34);
  put('arrasto', 59.8, 0.9);
  put('vidro', 79.3, 1.6);    // a mão treme no pote (beat "ele fareja")
  for (const t of [87.7, 88.85, 90.0, 91.15]) put('coracao', t, 0.85);
  // clipe de segurança e grava
  let peak = 0;
  for (const v of track) peak = Math.max(peak, Math.abs(v));
  const g = peak > 0.98 ? 0.98 / peak : 1;
  const n = track.length;
  const data = Buffer.alloc(44 + n * 2);
  data.write('RIFF', 0, 'ascii');
  data.writeUInt32LE(36 + n * 2, 4);
  data.write('WAVE', 8, 'ascii');
  data.write('fmt ', 12, 'ascii');
  data.writeUInt32LE(16, 16);
  data.writeUInt16LE(1, 20);
  data.writeUInt16LE(1, 22);
  data.writeUInt32LE(SR, 24);
  data.writeUInt32LE(SR * 2, 28);
  data.writeUInt16LE(2, 32);
  data.writeUInt16LE(16, 34);
  data.write('data', 36, 'ascii');
  data.writeUInt32LE(n * 2, 40);
  for (let i = 0; i < n; i++) {
    data.writeInt16LE(Math.round(Math.max(-1, Math.min(1, track[i] * g)) * 32767), 44 + i * 2);
  }
  writeFileSync(SFX, data);
  console.log(`sfx: ${foot} passos + eventos, pico ${(20 * Math.log10(peak * g)).toFixed(1)} dBFS`);
}

/* ───────────────────────────────────────────────────────────────── 2. áudio */
// Voz: cada beat no seu instante. Trilha: laço em 0,32 e fade no fim.
const beats = [
  ['int-sala', 0], ['int-corredor', 9], ['int-cozinha', 16.8], ['aviso', 23],
  ['regra', 33], ['passos', 42.667], ['pote-vazio', 52.667], ['nao-olhe', 63.667],
  ['fareja', 73.333], ['fim', 82.667],
];
const AUDIO = join(FRAMES, 'audio.wav');
{
  const inputs = [];
  const filters = [];
  beats.forEach(([id, start], i) => {
    inputs.push('-i', join(ROOT, `site/media/audio/vo/${id}.mp3`));
    const ms = Math.round(start * 1000);
    filters.push(`[${i}:a]aresample=48000,adelay=${ms}|${ms}[v${i}]`);
  });
  inputs.push('-stream_loop', '-1', '-i', join(ROOT, 'site/media/audio/bed-horror.mp3'));
  const bedIdx = beats.length;
  const fade = `volume='if(gt(t,${TOTAL - 6}),max(0,(${TOTAL}-t)/6),0.32)':eval=frame`;
  filters.push(`[${bedIdx}:a]aresample=48000,${fade}[bed]`);
  inputs.push('-i', SFX);
  const sfxIdx = beats.length + 1;
  filters.push(`[${sfxIdx}:a]aresample=48000,volume=1[sx]`);
  const mixIn = beats.map((_, i) => `[v${i}]`).join('') + '[bed][sx]';
  filters.push(
    `${mixIn}amix=inputs=${beats.length + 2}:normalize=0:duration=longest,` +
    // +2 dB de ganho final: o mix somava em RMS -23 dBFS, baixo para celular.
    // O pico do material fica em -4,5 dBFS, então 4 dB não estoura.
    `atrim=0:${TOTAL},apad=whole_dur=${TOTAL},aformat=channel_layouts=stereo,volume=2dB[s]`,
  );
  execFileSync(FFMPEG, [
    '-y', '-hide_banner', '-loglevel', 'error', ...inputs,
    '-filter_complex', filters.join(';'),
    '-map', '[s]', '-c:a', 'pcm_s16le', '-ar', '48000', AUDIO,
  ], {stdio: ['ignore', 'inherit', 'inherit']});
  console.log('áudio mixado:', AUDIO);
}

/* ─────────────────────────────────────────────────────────────── 3. encode */
if (!flag('--no-encode')) {
  mkdirSync(dirname(OUT), {recursive: true});
  const startN = Math.round(FROM * FPS);
  const dur = TO - FROM;
  execFileSync(FFMPEG, [
    '-y', '-hide_banner', '-loglevel', 'error',
    '-framerate', String(FPS), '-start_number', String(startN),
    '-i', join(FRAMES, 'f%05d.jpg'),
    '-ss', String(FROM), '-t', String(dur), '-i', AUDIO,
    '-map', '0:v', '-map', '1:a',
    '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
    // faixa de cor: full→tv na escala (mesma armadilha documentada em
    // finalize-video.mjs: yuvj420p abre lavado em player que ignora a tag)
    '-vf', 'scale=out_range=limited:flags=accurate_rnd+full_chroma_int+full_chroma_inp,format=yuv420p',
    '-pix_fmt', 'yuv420p', '-color_range', 'tv',
    '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
    '-profile:v', 'high', '-level', '4.2',
    '-r', String(FPS), '-g', String(FPS * 2),
    '-c:a', 'aac', '-b:a', '192k', '-shortest',
    '-movflags', '+faststart',
    OUT,
  ], {stdio: ['ignore', 'inherit', 'inherit']});
  writeFileSync(join(FRAMES, 'render.json'), JSON.stringify({W, H, FPS, FROM, TO, at: new Date().toISOString()}, null, 2));
  console.log('vídeo:', OUT.replace(`${ROOT}/`, ''));
}
