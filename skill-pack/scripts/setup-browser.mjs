#!/usr/bin/env node
/**
 * setup-browser.mjs — prepara um Chrome utilizável pelo Remotion SEM depender
 * de download da remotion.media (bloqueado em sandbox) e SEM instalar pacote
 * do sistema (sem root).
 *
 * Por que existe: `remotion still|render` precisa de um Chrome. O caminho
 * oficial (`npx remotion browser ensure`) baixa de remotion.media. Em rede
 * restrita isso morre com ECONNRESET, e o render inteiro vira SKIP — ou seja,
 * a skill ficava sem prova de vídeo. Este script resolve com três peças:
 *
 *   1) BINÁRIO   — usa Chrome do sistema se existir; senão instala
 *                  `@sparticuz/chromium` do registry npm (permitido) e infla
 *                  o binário (~220 MB) para o diretório temporário.
 *   2) LIBS      — Chromium linka contra NSS (libnspr4/libnss3/libnssutil3).
 *                  Se essas libs não existem na máquina, o loader recusa o
 *                  binário. O script lê os símbolos NÃO RESOLVIDOS do próprio
 *                  executável (objdump -T), agrupa por versão (NSS_3.2,
 *                  NSS_3.30, ...) e compila .so "stub" em out/browser/shim
 *                  com version script — o mesmo símbolo com o mesmo nome de
 *                  versão que o loader exige. NSS só serve para validar
 *                  certificado TLS; render local nunca usa isso.
 *   3) PROVA     — sobe o Chrome headless, fala CDP de verdade
 *                  (Page.navigate + Page.captureScreenshot) e exige um PNG
 *                  com pixel de cor sólida E tinta de texto. Se não pintar,
 *                  o script diz NÃO em vez de deixar o gate passar vazio.
 *
 * Uso:
 *   node scripts/setup-browser.mjs            # prepara + verifica + imprime env
 *   node scripts/setup-browser.mjs --json     # idem, saída JSON (p/ scripts)
 *   node scripts/setup-browser.mjs --check    # só verifica (não instala nada)
 *   node scripts/setup-browser.mjs --force    # re-infla/refaz o shim
 *
 * Sempre escreve out/browser/env.json:
 *   {ok, mode, executable, ldLibraryPath, version, smoke:{...}, notes:[]}
 *
 * Exit: 0 = browser pronto (ou --check sem browser, com ok:false), 1 = erro duro.
 */

import {existsSync, mkdirSync, readFileSync, writeFileSync} from 'node:fs';
import {execFileSync, spawn} from 'node:child_process';
import {createRequire} from 'node:module';
import {dirname, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {tmpdir} from 'node:os';
import {decodePng, px} from './lib/png.mjs';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const argv = process.argv.slice(2);
const asJson = argv.includes('--json');
const checkOnly = argv.includes('--check');
const force = argv.includes('--force');

const BROWSER_DIR = join(ROOT, 'out/browser');
const SHIM_DIR = join(BROWSER_DIR, 'shim');
const PKG_DIR = join(BROWSER_DIR, 'pkg');
const ENV_FILE = join(BROWSER_DIR, 'env.json');

const notes = [];
const log = (msg) => {
  if (!asJson) process.stderr.write(`${msg}\n`);
};
const note = (msg) => {
  notes.push(msg);
  log(`· ${msg}`);
};

/** Nome de versão de símbolo que pertence à família NSS (o que dá pra stubar). */
const isNssVersion = (v) => /^(NSS|NSSUTIL|NSPR)_/.test(v);

const tryExec = (cmd, args) => {
  try {
    return execFileSync(cmd, args, {encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe']});
  } catch {
    return null;
  }
};

// ---------------------------------------------------------------------------
// 1) Achar/escolher o executável
// ---------------------------------------------------------------------------

function systemCandidates() {
  const names = [
    'google-chrome-stable',
    'google-chrome',
    'chromium',
    'chromium-browser',
    'chrome',
    'google-chrome-beta',
  ];
  const found = [];
  for (const n of names) {
    const p = tryExec('which', [n]);
    if (p && p.trim()) found.push(p.trim());
  }
  return found;
}

function envCandidate() {
  for (const k of ['REMOTION_BROWSER_EXECUTABLE', 'CHROME_PATH', 'PUPPETEER_EXECUTABLE_PATH']) {
    const v = process.env[k];
    if (v && existsSync(v)) return {path: v, mode: 'env', source: k};
  }
  return null;
}

/** Instala @sparticuz/chromium em out/browser/pkg (registry npm, sem root). */
function installSparticuz() {
  if (existsSync(join(PKG_DIR, 'node_modules/@sparticuz/chromium/package.json'))) return true;
  log('· instalando @sparticuz/chromium em out/browser/pkg (~75 MB, uma vez por checkout)');
  mkdirSync(PKG_DIR, {recursive: true});
  writeFileSync(join(PKG_DIR, 'package.json'), JSON.stringify({name: 'safa-browser', private: true}, null, 2));
  try {
    execFileSync(
      'npm',
      [
        'install',
        '--no-save',
        '--no-audit',
        '--no-fund',
        '--no-package-lock',
        '--loglevel=error',
        '@sparticuz/chromium',
      ],
      {cwd: PKG_DIR, stdio: asJson ? 'ignore' : 'inherit'},
    );
    return true;
  } catch (e) {
    note(`falha ao instalar @sparticuz/chromium: ${String(e.message || e).split('\n')[0]}`);
    return false;
  }
}

/** Infla o binário do pacote e devolve o caminho. */
async function inflateSparticuz() {
  const req = createRequire(join(PKG_DIR, 'noop.js'));
  let mod;
  try {
    const loaded = req('@sparticuz/chromium');
    mod = loaded.default ?? loaded;
  } catch (e) {
    note(`não consegui carregar @sparticuz/chromium: ${String(e.message || e).split('\n')[0]}`);
    return null;
  }
  try {
    const exe = await mod.executablePath();
    if (exe && existsSync(exe)) {
      note(`chromium inflado em ${exe}`);
      return exe;
    }
  } catch (e) {
    note(`executablePath() falhou: ${String(e.message || e).split('\n')[0]}`);
  }
  return null;
}

// ---------------------------------------------------------------------------
// 2) Libs ausentes → .so stub (NSS) com version script derivado do binário
// ---------------------------------------------------------------------------

/** Nomes de libs que o loader não encontra ("not found" no ldd). */
function missingLibs(exe) {
  const out = tryExec('ldd', [exe]);
  if (!out) return [];
  return out
    .split('\n')
    .map((l) => l.trim())
    .filter((l) => l.includes('not found'))
    .map((l) => l.split(/\s+/)[0])
    .filter(Boolean);
}

/**
 * Símbolos NSS que o binário exige, com a versão exigida:
 *   objdump -T chromium → "0000… *UND* 0000… (NSS_3.4)  CERT_CreateSubjectCertList"
 */
function nssSymbolsByVersion(exe) {
  const out = tryExec('objdump', ['-T', exe]) || '';
  /** @type {Map<string, Set<string>>} */
  const versions = new Map();
  const unversioned = new Set();
  for (const line of out.split('\n')) {
    const at = line.indexOf('*UND*');
    if (at < 0) continue;
    // depois de *UND* vem: <size> <versão|Base> <símbolo>
    const rest = line.slice(at + 6).trim().split(/\s+/);
    if (rest.length < 3) continue;
    const sym = rest[rest.length - 1];
    const rawVer = rest[rest.length - 2];
    const ver = rawVer.replace(/[()]/g, '');
    if (isNssVersion(ver)) {
      if (!versions.has(ver)) versions.set(ver, new Set());
      versions.get(ver).add(sym);
    } else if (rawVer === 'Base' && /^(PR_|PL_|NSS|NSSUTIL|CERT_|SEC|PK11_|SECMOD|SSL_|PORT_)/.test(sym)) {
      unversioned.add(sym);
    }
  }
  return {versions, unversioned};
}

/** Ordem crescente de versão: NSS_3.2 < NSS_3.3 < NSS_3.30 < NSSUTIL_3.12.3. */
function cmpVersion(a, b) {
  const pa = a.split(/[_.]/);
  const pb = b.split(/[_.]/);
  for (let i = 0; i < Math.max(pa.length, pb.length); i += 1) {
    const na = Number(pa[i]);
    const nb = Number(pb[i]);
    if (Number.isFinite(na) && Number.isFinite(nb)) {
      if (na !== nb) return na - nb;
    } else {
      const sa = pa[i] ?? '';
      const sb = pb[i] ?? '';
      if (sa !== sb) return sa < sb ? -1 : 1;
    }
  }
  return 0;
}

function buildNssShim(exe, libs) {
  const {versions, unversioned} = nssSymbolsByVersion(exe);
  if (versions.size === 0) {
    note('nenhum símbolo NSS versionado no binário — shim não é aplicável');
    return null;
  }
  mkdirSync(SHIM_DIR, {recursive: true});
  const ordered = [...versions.keys()].sort(cmpVersion);

  // Um único map serve para todas as libs: cada stub exporta TODOS os símbolos
  // NSS, cada um no nó de versão que o loader exige. (Cada lib só é consultada
  // para os símbolos dela; exportar a mais não atrapalha.)
  const nodes = [];
  let prev = null;
  if (unversioned.size > 0) {
    nodes.push(`NSS_STUB_BASE { global: ${[...unversioned].sort().join('; ')}; };`);
    prev = 'NSS_STUB_BASE';
  }
  for (const v of ordered) {
    const syms = [...versions.get(v)].sort();
    nodes.push(`${v} { global: ${syms.join('; ')}; }${prev ? ` ${prev};` : ';'}`);
    prev = v;
  }
  if (!prev) {
    nodes.unshift('NSS_STUB_BASE { global: __safa_anchor; };');
  }
  const mapFile = join(SHIM_DIR, 'nss-stub.map');
  writeFileSync(mapFile, `${nodes.join('\n')}\n`);

  const allSyms = [...unversioned, ...[...versions.values()].flatMap((s) => [...s])].sort();
  const cFile = join(SHIM_DIR, 'nss-stub.c');
  writeFileSync(
    cFile,
    [
      '/* Gerado por scripts/setup-browser.mjs — NÃO editar à mão.',
      ' * NSS real não existe nesta máquina: estes símbolos existem só para o',
      ' * loader aceitar o binário. Nenhum certificado TLS é validado (render',
      ' * local de arquivo não usa rede). */',
      'long __safa_anchor = 1;',
      ...allSyms.map((s) => `long ${s}() { return 0; }`),
      '',
    ].join('\n'),
  );

  const built = [];
  for (const lib of libs) {
    const soName = lib.replace(/\.so.*$/, '');
    const target = join(SHIM_DIR, lib);
    try {
      execFileSync(
        'cc',
        ['-shared', '-fPIC', '-O0', `-Wl,-soname,${lib}`, `-Wl,--version-script=${mapFile}`, '-o', target, cFile],
        {stdio: asJson ? 'ignore' : 'inherit'},
      );
      built.push(lib);
    } catch (e) {
      note(`cc falhou para ${lib}: ${String(e.message || e).split('\n')[0]}`);
      return null;
    }
  }
  note(
    `shim NSS: ${built.join(', ')} — ${allSyms.length} símbolos em ${ordered.length} nó(s) de versão ` +
      `(${ordered[0]}..${ordered[ordered.length - 1]})`,
  );
  return SHIM_DIR;
}

// ---------------------------------------------------------------------------
// 3) Prova de render via CDP (o CLI --screenshot trava neste sandbox)
// ---------------------------------------------------------------------------

const SMOKE_HTML =
  'data:text/html,' +
  encodeURIComponent(
    '<body style="margin:0;background:#101820;width:320px;height:200px">' +
      '<div style="position:absolute;left:20px;top:20px;width:120px;height:80px;background:#e8322a"></div>' +
      '<div style="position:absolute;left:20px;top:120px;color:#ffffff;font:700 28px sans-serif">SAFA ok</div>' +
      '</body>',
  );

async function sleep(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

async function smokeTest(exe, ldPath) {
  const userDir = join(tmpdir(), `safa-cdp-${process.pid}`);
  const args = [
    '--headless=new',
    '--no-sandbox',
    '--disable-gpu',
    '--disable-dev-shm-usage',
    '--no-first-run',
    '--no-default-browser-check',
    '--disable-extensions',
    '--disable-background-networking',
    '--remote-debugging-port=0',
    `--user-data-dir=${userDir}`,
    'about:blank',
  ];
  const env = {...process.env};
  if (ldPath) env.LD_LIBRARY_PATH = ldPath;
  const child = spawn(exe, args, {env, stdio: ['ignore', 'pipe', 'pipe']});

  let wsUrl = null;
  let stderrBuf = '';
  child.stderr.on('data', (d) => {
    stderrBuf += d.toString();
  });
  const deadline = Date.now() + 30000;
  while (Date.now() < deadline && !wsUrl) {
    const m = stderrBuf.match(/DevTools listening on (ws:\/\/\S+)/);
    if (m) wsUrl = m[1];
    else await sleep(100);
    if (child.exitCode !== null) break;
  }
  if (!wsUrl) {
    child.kill('SIGKILL');
    return {ok: false, error: `DevTools não subiu: ${stderrBuf.split('\n').slice(0, 3).join(' | ')}`};
  }
  const port = new URL(wsUrl).port;

  let list = null;
  for (let i = 0; i < 40; i += 1) {
    try {
      const r = await fetch(`http://127.0.0.1:${port}/json/list`);
      const targets = await r.json();
      list = targets.find((t) => t.type === 'page');
      if (list?.webSocketDebuggerUrl) break;
    } catch {
      /* ainda subindo */
    }
    await sleep(100);
  }
  if (!list?.webSocketDebuggerUrl) {
    child.kill('SIGKILL');
    return {ok: false, error: 'nenhum target page no CDP'};
  }

  const result = await new Promise((resolvePromise) => {
    const ws = new WebSocket(list.webSocketDebuggerUrl);
    let msgId = 0;
    const pending = new Map();
    const send = (method, params = {}) =>
      new Promise((res, rej) => {
        const id = ++msgId;
        pending.set(id, {res, rej});
        ws.send(JSON.stringify({id, method, params}));
      });
    const timer = setTimeout(() => {
      try {
        ws.close();
      } catch {
        /* noop */
      }
      resolvePromise({ok: false, error: 'timeout no CDP (10s)'});
    }, 10000);

    ws.onmessage = (ev) => {
      const msg = JSON.parse(ev.data);
      if (!msg.id || !pending.has(msg.id)) return;
      const {res, rej} = pending.get(msg.id);
      pending.delete(msg.id);
      msg.error ? rej(new Error(JSON.stringify(msg.error))) : res(msg.result);
    };
    (async () => {
      try {
        await new Promise((res, rej) => {
          ws.onopen = res;
          ws.onerror = () => rej(new Error('websocket CDP não abriu'));
        });
        await send('Page.enable');
        await send('Emulation.setDeviceMetricsOverride', {
          width: 320,
          height: 200,
          deviceScaleFactor: 1,
          mobile: false,
        });
        await send('Page.navigate', {url: SMOKE_HTML});
        await sleep(900);
        const shot = await send('Page.captureScreenshot', {format: 'png'});
        clearTimeout(timer);
        ws.close();
        resolvePromise({ok: true, png: Buffer.from(shot.data, 'base64')});
      } catch (e) {
        clearTimeout(timer);
        ws.close();
        resolvePromise({ok: false, error: String(e.message || e)});
      }
    })();
  });

  child.kill('SIGKILL');
  if (!result.ok) return result;

  // Prova de PIXEL: caixa vermelha pintada + tinta de texto presente.
  try {
    const img = decodePng(result.png);
    let red = 0;
    let ink = 0;
    let distinct = new Set();
    for (let y = 0; y < img.height; y += 1) {
      for (let x = 0; x < img.width; x += 1) {
        const [r, g, b] = px(img, x, y);
        if (r > 180 && g < 90 && b < 90) red += 1;
        else if (r > 200 && g > 200 && b > 200) ink += 1;
        if (distinct.size < 64) distinct.add(`${r},${g},${b}`);
      }
    }
    const ok = red > 500 && ink > 20 && distinct.size >= 3;
    return {
      ok,
      width: img.width,
      height: img.height,
      bytes: result.png.length,
      redPixels: red,
      lightPixels: ink,
      colors: distinct.size,
      error: ok ? null : `pixels suspeitos (red=${red} texto=${ink} cores=${distinct.size})`,
    };
  } catch (e) {
    return {ok: false, error: `PNG inválido: ${String(e.message || e)}`};
  }
}

// ---------------------------------------------------------------------------
// main
// ---------------------------------------------------------------------------

async function main() {
  mkdirSync(BROWSER_DIR, {recursive: true});
  const cached = existsSync(ENV_FILE) ? JSON.parse(readFileSync(ENV_FILE, 'utf8')) : null;

  // cache válido (mesmo binário, mesmo shim, não pediram --force)
  if (cached?.ok && !force && existsSync(cached.executable)) {
    const shimOk = !cached.ldLibraryPath || existsSync(join(cached.ldLibraryPath, 'libnss3.so'));
    if (shimOk) {
      log(`· reaproveitando browser verificado (${cached.mode}, ${cached.version || '?'})`);
      return emit(cached);
    }
  }

  const chosen = envCandidate();
  let exe = chosen?.path ?? null;
  let mode = chosen?.mode ?? null;
  let source = chosen?.source ?? null;

  if (!exe) {
    const sys = systemCandidates();
    if (sys.length > 0) {
      exe = sys[0];
      mode = 'system';
      source = exe;
    }
  }
  if (!exe && !checkOnly) {
    if (installSparticuz()) {
      exe = await inflateSparticuz();
      if (exe) {
        mode = 'npm';
        source = '@sparticuz/chromium';
      }
    }
  }
  if (!exe) {
    const dead = {
      ok: false,
      mode: 'none',
      executable: null,
      ldLibraryPath: null,
      version: null,
      smoke: null,
      notes: [...notes, 'sem Chrome do sistema e sem @sparticuz/chromium — G7/G8 ficam SKIP'],
    };
    return emit(dead);
  }

  // libs ausentes
  let ldPath = null;
  const missing = missingLibs(exe);
  if (missing.length > 0) {
    note(`libs ausentes: ${missing.join(', ')}`);
    const nonNss = missing.filter((l) => !/^lib(nspr4|nss3|nssutil3|nsssysinit)\.so/.test(l));
    if (nonNss.length > 0) {
      note(`libs fora da família NSS não têm shim: ${nonNss.join(', ')} — o binário pode não subir`);
    }
    const nssOnly = missing.filter((l) => /^lib(nspr4|nss3|nssutil3|nsssysinit)\.so/.test(l));
    if (nssOnly.length > 0) {
      if (force) {
        try {
          execFileSync('rm', ['-rf', SHIM_DIR]);
        } catch {
          /* noop */
        }
      }
      ldPath = buildNssShim(exe, nssOnly);
    }
  } else {
    note('todas as libs compartilhadas presentes (nenhum shim necessário)');
  }

  // versão: prova mínima de que o loader aceitou o binário
  const versionOut = tryExecWithLd(exe, ldPath, ['--version']);
  const versionLine = (versionOut || '').split('\n').find((l) => /Chromium|Chrome/.test(l)) || null;
  if (!versionLine) {
    const dead = {
      ok: false,
      mode,
      executable: exe,
      ldLibraryPath: ldPath,
      version: null,
      smoke: null,
      notes: [...notes, `binário não respondeu --version: ${(versionOut || '').slice(0, 200)}`],
    };
    return emit(dead);
  }
  note(`binário: ${versionLine.trim()}`);

  const smoke = checkOnly ? null : await smokeTest(exe, ldPath);
  if (smoke) {
    if (smoke.ok) {
      note(
        `smoke CDP ok: ${smoke.width}x${smoke.height}, ${smoke.redPixels} px vermelhos, ` +
          `${smoke.lightPixels} px de texto, ${smoke.colors} cores`,
      );
    } else {
      note(`smoke CDP FALHOU: ${smoke.error}`);
    }
  }

  return emit({
    ok: smoke ? smoke.ok : true,
    mode,
    executable: exe,
    ldLibraryPath: ldPath,
    version: versionLine.trim(),
    source,
    smoke,
    notes,
  });
}

function tryExecWithLd(exe, ldPath, args) {
  const env = {...process.env};
  if (ldPath) env.LD_LIBRARY_PATH = ldPath;
  try {
    return execFileSync(exe, args, {encoding: 'utf8', env, stdio: ['ignore', 'pipe', 'pipe'], timeout: 20000});
  } catch (e) {
    return `${e.stdout || ''}${e.stderr || ''}`;
  }
}

function emit(payload) {
  mkdirSync(BROWSER_DIR, {recursive: true});
  writeFileSync(ENV_FILE, `${JSON.stringify(payload, null, 2)}\n`);
  if (asJson) {
    process.stdout.write(`${JSON.stringify(payload)}\n`);
  } else {
    if (payload.ok) {
      log('');
      log('browser pronto. Exporte antes de renderizar:');
      if (payload.ldLibraryPath) log(`  export LD_LIBRARY_PATH="${payload.ldLibraryPath}"`);
      log(`  npx remotion still|render ... --browser-executable="${payload.executable}"`);
    } else {
      log('');
      log(`browser NÃO está pronto: ${payload.notes.at(-1) || 'motivo desconhecido'}`);
    }
  }
  process.exit(0);
}

main().catch((e) => {
  process.stderr.write(`setup-browser: erro fatal: ${String(e.stack || e)}\n`);
  process.exit(1);
});
