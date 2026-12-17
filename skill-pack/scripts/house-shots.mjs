/**
 * _shots.mjs — tira uma bateria de quadros do preview 3D no Chromium headless
 * (swangle = WebGL por software). Serve para EU conferir o que o usuário vê,
 * sem depender de "deve estar funcionando".
 */
import {openBrowser} from '@remotion/renderer';
import {readFileSync, writeFileSync} from 'node:fs';
const env = JSON.parse(readFileSync('out/browser/env.json', 'utf8'));
process.env.LD_LIBRARY_PATH = [env.ldLibraryPath, process.env.LD_LIBRARY_PATH].filter(Boolean).join(':');
const URL = process.argv[2] ?? 'http://127.0.0.1:4173/house/';
const shots = JSON.parse(process.argv[3] ?? '[]');

const browser = await openBrowser('chrome', {browserExecutable: env.executable, chromiumOptions: {gl: 'swangle'}});
const page = await browser.newPage({context: null, initialUrl: 'about:blank', logLevel: 'error'});
await page.evaluate((u) => { location.href = u; }, URL);
await new Promise((r) => setTimeout(r, 6000));
const ok = await page.evaluate(() => !!window.__house);
console.log('boot ok:', ok);
if (!ok) {
  console.log(await page.evaluate(() => document.body.innerText.slice(0, 500)));
  await browser.close({silent: true});
  process.exit(1);
}
for (const s of shots) {
  await page.evaluate((cfg) => {
    const {state, world} = window.__house;
    const modes = ['walk', 'tour', 'bear'];
    document.getElementById(`m-${cfg.mode}`).click();
    if (cfg.mode === 'tour') {
      state.t = cfg.t;
      state.playing = false;
    }
    if (cfg.mode === 'bear') {
      if (cfg.yaw !== undefined) state.orbit.yaw = cfg.yaw;
      if (cfg.pitch !== undefined) state.orbit.pitch = cfg.pitch;
      if (cfg.dist !== undefined) state.orbit.dist = cfg.dist;
      if (cfg.hidePaws) world.paws.visible = false;
    }
    if (cfg.hidePaws) world.paws.visible = false;
    if (cfg.mode === 'walk') {
      if (cfg.pos) state.pos.set(cfg.pos[0], cfg.pos[1], cfg.pos[2]);
      if (cfg.yaw !== undefined) state.yaw = cfg.yaw;
      if (cfg.pitch !== undefined) state.pitch = cfg.pitch;
    }
    void modes;
  }, s);
  await page.evaluate(() => { for (let i = 0; i < 3; i++) window.__tick(0); });
  await new Promise((r) => setTimeout(r, s.wait ?? 250));
  const dataUrl = await page.evaluate(() => document.getElementById('c').toDataURL('image/png'));
  const buf = Buffer.from(String(dataUrl).split(',')[1] ?? '', 'base64');
  writeFileSync(s.out, buf);
  console.log('shot', s.out, (buf.length / 1024).toFixed(0) + 'kb');
}
await browser.close({silent: true});
