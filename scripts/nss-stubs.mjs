#!/usr/bin/env node
/**
 * Gera stubs de NSPR/NSS para o Chromium headless do npm.
 *
 * Por que: o binário de @sparticuz/chromium declara NEEDED libnspr4.so, libnss3.so e
 * libnssutil3.so, que não existem neste ambiente (sem apt). O binário usa BIND_NOW e
 * referências de símbolo *versionadas* (NSS_3.2, NSS_3.3, ...), então um stub comum não
 * resolve: é preciso emitir as versões com .symver + version-script.
 *
 * Seguro aqui porque o render é 100% offline (file://, sem TLS). Qualquer uso real de
 * NSS falharia — não é o caso.
 */
import { execFileSync } from 'node:child_process';
import { mkdirSync, writeFileSync, existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = dirname(dirname(fileURLToPath(import.meta.url)));
const OUT = join(ROOT, 'build', 'nssstub');

function readelf(args) {
  return execFileSync('readelf', args, { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 });
}

export function buildStubs(chromiumPath) {
  mkdirSync(OUT, { recursive: true });
  const libs = ['libnspr4.so', 'libnss3.so', 'libnssutil3.so'];
  if (libs.every((l) => existsSync(join(OUT, l)))) return OUT;

  // 1. Quais versões pertencem aos arquivos NSS?
  const vOut = readelf(['-V', '-W', chromiumPath]);
  const nssVersions = new Set();
  let cur = null;
  for (const line of vOut.split('\n')) {
    const f = line.match(/File: (lib\w+\.so\S*)/);
    if (f) { cur = f[1]; continue; }
    const n = line.match(/Name: (\S+)/);
    if (n && (cur === 'libnss3.so' || cur === 'libnssutil3.so')) nssVersions.add(n[1]);
  }
  if (nssVersions.size === 0) throw new Error('nss-stubs: nenhuma versão NSS encontrada');

  // 2. Símbolos indefinidos dessas versões (e NSPR, que vem sem versão)
  const dOut = readelf(['--dyn-syms', '-W', chromiumPath]);
  const targets = { 'libnss3.so': {}, 'libnssutil3.so': {}, 'libnspr4.so': {} };
  for (const line of dOut.split('\n')) {
    const p = line.trim().split(/\s+/);
    if (p.length < 8 || !p.includes('UND')) continue;
    const i = p.indexOf('UND');
    if (i + 1 >= p.length) continue;
    const type = p[2];
    let name = p[i + 1];
    let ver = null;
    if (name.includes('@')) [name, ver] = name.split('@');
    if (nssVersions.has(ver)) {
      targets[ver.startsWith('NSSUTIL') ? 'libnssutil3.so' : 'libnss3.so'][name] = { ver, type };
    } else if (ver === null && /^(PR_|PL_|PORT_)/.test(name)) {
      targets['libnspr4.so'][name] = { ver: null, type };
    }
  }

  // 3. Compila: cada símbolo devolve 0 (NULL/0/SECSuccess) em rax.
  for (const [lib, syms] of Object.entries(targets)) {
    const src = [];
    for (const [name, { type }] of Object.entries(syms)) {
      const body = type === 'OBJECT'
        ? `.globl ${name}\\n${name}:\\n\\t.quad 0\\n`
        : `.globl ${name}\\n${name}:\\n\\txor %eax,%eax\\n\\tret\\n`;
      src.push(`__asm__("${body}");`);
    }
    for (const [name, { ver }] of Object.entries(syms)) {
      if (ver) src.push(`__asm__(".symver ${name},${name}@${ver}");`);
    }
    writeFileSync(join(OUT, `${lib}.c`), src.join('\n') + '\n');
    const vers = [...new Set(Object.values(syms).map((s) => s.ver).filter(Boolean))];
    const verFile = join(OUT, `${lib}.ver`);
    writeFileSync(verFile, vers.map((v) => `${v} { };`).join('\n') + '\n');
    const args = ['-shared', '-fPIC', '-O1', '-o', join(OUT, lib), join(OUT, `${lib}.c`)];
    if (vers.length) args.push(`-Wl,--version-script=${verFile}`);
    execFileSync('gcc', args, { stdio: 'pipe' });
  }
  return OUT;
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const chromium = await import('@sparticuz/chromium').then((m) => m.default.executablePath());
  console.log('stubs em:', buildStubs(await chromium));
}
