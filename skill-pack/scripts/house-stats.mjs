import {openBrowser} from '@remotion/renderer';
import {readFileSync, writeFileSync} from 'node:fs';
const env = JSON.parse(readFileSync('out/browser/env.json', 'utf8'));
process.env.LD_LIBRARY_PATH = [env.ldLibraryPath, process.env.LD_LIBRARY_PATH].filter(Boolean).join(':');
const b = await openBrowser('chrome', {browserExecutable: env.executable, chromiumOptions: {gl: 'swangle'}});
const p = await b.newPage({context: null, initialUrl: 'about:blank', logLevel: 'error'});
const errs = [];
p.on('console', (m) => { const t = m.text?.() ?? ''; if (/error|Error/.test(t)) errs.push(t); });
await p.evaluate(() => { location.href = 'http://127.0.0.1:4173/'; });
await new Promise((r) => setTimeout(r, 8000));
const boot = await p.evaluate(() => !!window.__house);
console.log('boot', boot, errs.slice(0, 3));
if (boot) {
  await p.evaluate(() => { const s = window.__house.state; s.mode = 'tour'; document.getElementById('m-tour').click(); s.t = 30; s.playing = false; window.__tick(0); });
  await new Promise((r) => setTimeout(r, 600));
  console.log('stats', await p.evaluate(() => JSON.stringify(window.__stats())));
  const data = await p.evaluate(() => document.getElementById('c').toDataURL('image/png').slice(0, 30));
  console.log('canvas', data);
}
await b.close({silent: true});
