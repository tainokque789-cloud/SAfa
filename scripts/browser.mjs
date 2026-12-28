import puppeteer from 'puppeteer-core';
import chromium from '@sparticuz/chromium';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { buildStubs } from './nss-stubs.mjs';

const ROOT = dirname(dirname(fileURLToPath(import.meta.url)));

/**
 * Chromium headless com WebGL2 (ANGLE/SwiftShader). Sem GPU neste ambiente, então
 * usamos o rasterizador de software do próprio Chromium — lento, mas real.
 */
export async function launch({ width = 1080, height = 1920 } = {}) {
  const exe = await chromium.executablePath();
  const stubDir = buildStubs(exe);
  process.env.LD_LIBRARY_PATH = [stubDir, join(ROOT, 'build'), process.env.LD_LIBRARY_PATH || '']
    .filter(Boolean)
    .join(':');

  const browser = await puppeteer.launch({
    executablePath: exe,
    headless: 'shell',
    protocolTimeout: 900000,
    args: [
      ...chromium.args,
      '--use-gl=angle',
      '--use-angle=swiftshader',
      '--enable-unsafe-swiftshader',
      '--disable-gpu-vsync',
      '--force-color-profile=srgb',
      '--hide-scrollbars',
      '--deterministic-mode',
      '--run-all-compositor-stages-before-draw',
      '--disable-lcd-text',
      `--window-size=${width},${height}`,
    ],
    defaultViewport: { width, height, deviceScaleFactor: 1 },
  });
  return browser;
}
