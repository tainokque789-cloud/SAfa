#!/usr/bin/env node
/**
 * run-remotion.mjs — roda o Remotion com o browser deste checkout.
 *
 * `npm run still` / `npm run render` / `npm run studio` passam por aqui: o
 * script chama scripts/setup-browser.mjs (idempotente), pega o executável e o
 * LD_LIBRARY_PATH do shim NSS e injeta `--browser-executable=...` na linha do
 * Remotion. Sem isso, todo mundo precisaria lembrar de exportar duas variáveis
 * na mão — e o render falharia com "Could not find Chrome".
 *
 * Uso (o pacote já faz isso):
 *   node scripts/run-remotion.mjs render src/index.ts ProofTest15s out/video/proof.mp4
 *   node scripts/run-remotion.mjs still  src/index.ts ProofTest15s out/stills/x.png --frame=190
 *   node scripts/run-remotion.mjs studio src/index.ts
 */

import {spawn} from 'node:child_process';
import {existsSync, readFileSync} from 'node:fs';
import {dirname, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const args = process.argv.slice(2);
if (args.length === 0) {
  process.stderr.write('uso: run-remotion.mjs <still|render|studio|bundle|ffmpeg|ffprobe> [args...]\n');
  process.exit(2);
}

const envFile = join(ROOT, 'out/browser/env.json');
let browser = existsSync(envFile) ? JSON.parse(readFileSync(envFile, 'utf8')) : null;
if (!browser?.ok) {
  // prepara (ou explica por que não dá) antes de tentar o Remotion
  const setup = spawn(process.execPath, [join(ROOT, 'scripts/setup-browser.mjs')], {stdio: 'inherit'});
  const code = await new Promise((r) => setup.on('exit', r));
  browser = existsSync(envFile) ? JSON.parse(readFileSync(envFile, 'utf8')) : null;
  if (code !== 0 || !browser) process.exit(code || 1);
  if (!browser.ok) {
    process.stderr.write(`\nnão há browser utilizável: ${browser.notes?.at(-1) ?? 'motivo desconhecido'}\n`);
    process.exit(1);
  }
}

const needsBrowser = ['still', 'render', 'studio'].includes(args[0]);
const extra = [];
if (needsBrowser) {
  if (!args.some((a) => a.startsWith('--browser-executable'))) {
    extra.push(`--browser-executable=${browser.executable}`);
  }
}

const env = {...process.env};
if (browser.ldLibraryPath) {
  env.LD_LIBRARY_PATH = [browser.ldLibraryPath, process.env.LD_LIBRARY_PATH].filter(Boolean).join(':');
}

const child = spawn('npx', ['remotion', ...args, ...extra], {cwd: ROOT, stdio: 'inherit', env});
child.on('exit', (code) => process.exit(code ?? 1));
