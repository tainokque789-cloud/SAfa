// Teste Método A: Chromium (@sparticuz/chromium via npm) + SwiftShader + Three.js
// Mede ms/frame (render + screenshot PNG) a 540x960 e 1 frame a 1080x1920.
import puppeteer from 'puppeteer-core';
import chromiumPkg from '@sparticuz/chromium';
const chromium = chromiumPkg.default ?? chromiumPkg;

const exe = await chromium.executablePath();
console.log('chromium exe:', exe);
const browser = await puppeteer.launch({
  executablePath: exe,
  args: [...chromium.args, '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'],
  headless: true,
});
const page = await browser.newPage();
page.on('console', m => console.log('[page]', m.type(), m.text()));
page.on('pageerror', e => console.log('[pageerror]', e.message));

async function measure(w, h, frames, label) {
  await page.setViewport({ width: w, height: h });
  await page.goto(`file:///home/user/SAfa/test3d/test_scene.html?w=${w}&h=${h}`, { waitUntil: 'load', timeout: 60000 });
  await page.waitForFunction('window.__ready === true', { timeout: 30000 });
  const gl = await page.evaluate('window.__glinfo');
  console.log(`${label} renderer:`, gl);
  // warm-up
  await page.evaluate('window.__step(0.0)');
  const times = [];
  for (let i = 0; i < frames; i++) {
    const t0 = Date.now();
    await page.evaluate(`window.__step(${i * 0.25})`);
    await page.screenshot({ type: 'png' });
    times.push(Date.now() - t0);
  }
  const avg = times.reduce((a, b) => a + b, 0) / times.length;
  console.log(`${label}: frames=${frames} avg_ms=${avg.toFixed(1)} min=${Math.min(...times)} max=${Math.max(...times)} -> projecao 480 frames = ${(avg*480/1000).toFixed(1)}s`);
  return avg;
}
await measure(540, 960, 12, '[540x960]');
await measure(1080, 1920, 3, '[1080x1920]');
await browser.close();
console.log('TEST_A_DONE');
