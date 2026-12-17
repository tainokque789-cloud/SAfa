#!/usr/bin/env node
/**
 * serve-site.mjs — servidor estático do site de entrega (o "player").
 *
 * Por que um servidor e não abrir o arquivo direto: o preview roda atrás de um
 * proxy HTTPS, e `file://` não toca MP4 com seek. Aqui:
 *   · bind em 0.0.0.0 (o preview acessa de fora do sandbox);
 *   · suporte a Range (sem isso o <video> não busca/retoma);
 *   · cache curto nos estáticos e sem cache no HTML (para ver o vídeo novo).
 *
 * Uso:
 *   node scripts/serve-site.mjs            # http://0.0.0.0:4173
 *   node scripts/serve-site.mjs --port 8080
 */

import {createServer} from 'node:http';
import {createReadStream, statSync, existsSync, mkdirSync, copyFileSync} from 'node:fs';
import {extname, join, normalize, resolve, dirname} from 'node:path';
import {fileURLToPath} from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const SITE = join(ROOT, 'site');

const argv = process.argv.slice(2);
const portArg = argv.indexOf('--port');
const PORT = Number(portArg >= 0 ? argv[portArg + 1] : process.env.PORT || 4173);
const HOST = '0.0.0.0';

// carimbo de build: aparece na tela e no header de resposta
const BUILD = process.env.BUILD_STAMP || new Date().toISOString().slice(0, 16).replace('T', ' ');

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mp4': 'video/mp4',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.png': 'image/png',
  '.json': 'application/json; charset=utf-8',
  '.webp': 'image/webp',
};

// three.js é dependência: o navegador precisa de um arquivo servível.
// Copiamos do node_modules no boot (idempotente) — o vendor não é versionado.
const VENDOR = join(SITE, 'vendor');
const three = join(ROOT, 'node_modules/three/build/three.module.js');
if (existsSync(three)) {
  mkdirSync(VENDOR, {recursive: true});
  const dest = join(VENDOR, 'three.module.js');
  if (!existsSync(dest) || statSync(dest).size !== statSync(three).size) {
    copyFileSync(three, dest);
    console.log('[site] three.module.js copiado do node_modules');
  }
} else {
  console.warn('[site] aviso: three não instalado (npm i three) — o preview 3D não abre');
}

const server = createServer((req, res) => {
  const url = new URL(req.url ?? '/', `http://${req.headers.host ?? 'localhost'}`);
  let pathname = decodeURIComponent(url.pathname);
  // endereços antigos: a casa agora é a raiz
  if (pathname === '/house' || pathname === '/house/' || pathname === '/house/index.html') {
    res.writeHead(302, {location: '/'}).end();
    return;
  }
  if (pathname === '/' || pathname === '') pathname = '/index.html';

  // /video.mp4: o arquivo de entrega, servido direto de deliverables/ — sem
  // cópia dentro de site/ (53 MB duplicados só para o celular baixar)
  if (pathname === '/video.mp4') {
    const mp4 = join(ROOT, 'deliverables/casa-93s.mp4');
    if (!existsSync(mp4)) {
      res.writeHead(404, {'content-type': 'text/plain; charset=utf-8'}).end('vídeo ainda não renderizado');
      return;
    }
    const size = statSync(mp4).size;
    const range = req.headers.range;
    const m = range ? /bytes=(\d*)-(\d*)/.exec(range) : null;
    if (m) {
      const start = m[1] ? Number(m[1]) : 0;
      const end = m[2] ? Number(m[2]) : size - 1;
      res.writeHead(206, {
        'content-type': 'video/mp4',
        'content-length': end - start + 1,
        'content-range': `bytes ${start}-${end}/${size}`,
        'accept-ranges': 'bytes',
        'cache-control': 'no-store',
      });
      createReadStream(mp4, {start, end}).pipe(res);
      return;
    }
    res.writeHead(200, {
      'content-type': 'video/mp4',
      'content-length': size,
      'accept-ranges': 'bytes',
      'content-disposition': 'inline; filename="casa-do-urso-93s.mp4"',
      'cache-control': 'no-store',
    });
    createReadStream(mp4).pipe(res);
    return;
  }

  // nada fora de site/
  const file = normalize(join(SITE, pathname));
  if (!file.startsWith(SITE)) {
    res.writeHead(403).end('fora do site');
    return;
  }
  // diretório → index.html (o player da casa é /house/)
  const target = existsSync(file) && statSync(file).isDirectory() ? join(file, 'index.html') : file;
  if (!existsSync(target) || !statSync(target).isFile()) {
    res.writeHead(404, {'content-type': 'text/plain; charset=utf-8'}).end(`não achei ${pathname}`);
    return;
  }

  const size = statSync(target).size;
  const ext = extname(target).toLowerCase();
  const type = MIME[ext] ?? 'application/octet-stream';
  const range = req.headers.range;

  // Range: obrigatório para o player conseguir buscar o vídeo
  if (range) {
    const m = /bytes=(\d*)-(\d*)/.exec(range);
    const start = m && m[1] ? Number(m[1]) : 0;
    const end = m && m[2] ? Number(m[2]) : size - 1;
    if (start >= size || end >= size || start > end) {
      res.writeHead(416, {'content-range': `bytes */${size}`}).end();
      return;
    }
    res.writeHead(206, {
      'content-type': type,
      'content-length': end - start + 1,
      'content-range': `bytes ${start}-${end}/${size}`,
      'accept-ranges': 'bytes',
      'cache-control': 'no-store',
    });
    createReadStream(target, {start, end}).pipe(res);
    return;
  }

  res.writeHead(200, {
    'content-type': type,
    'content-length': size,
    'accept-ranges': 'bytes',
    'cache-control': 'no-store',
    'x-build': BUILD,
  });
  createReadStream(target).pipe(res);
});

server.listen(PORT, HOST, () => {
  console.log(`[site] player em http://${HOST}:${PORT} (servindo ${SITE}) · build ${BUILD}`);
});
