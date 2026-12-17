#!/usr/bin/env node
/**
 * serve-video.mjs — serve SÓ o vídeo de entrega, numa página com player.
 *
 * Por que existe: o preview 3D (scripts/serve-site.mjs) mostra a casa
 * navegável — quem só quer ASSISTIR abre isso e acha que é um jogo. Esta é uma
 * página única: um <video> em tela cheia e mais nada.
 *
 * Uso: node scripts/serve-video.mjs [--port 4174] [--file deliverables/casa-93s.mp4]
 */

import {createServer} from 'node:http';
import {createReadStream, statSync, existsSync} from 'node:fs';
import {dirname, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const argv = process.argv.slice(2);
const arg = (name, fallback) => {
  const i = argv.indexOf(name);
  return i >= 0 ? argv[i + 1] : fallback;
};
const PORT = Number(arg('--port', process.env.PORT || 4174));
const HOST = '0.0.0.0';
const FILE = resolve(ROOT, arg('--file', 'deliverables/casa-93s.mp4'));

const PAGE = `<!doctype html>
<html lang="pt-BR">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
    <title>A casa do urso — 93 s</title>
    <style>
      html, body { margin: 0; height: 100%; background: #000; }
      body { display: grid; place-items: center; overflow: hidden; }
      video { width: 100vw; height: 100vh; max-height: 100vh; object-fit: contain; background: #000; }
      a.dl {
        position: fixed; right: 12px; bottom: 12px; z-index: 2;
        font: 12px system-ui, sans-serif; color: #ffb347; text-decoration: none;
        border: 1px solid rgba(255, 179, 71, 0.5); border-radius: 10px;
        padding: 7px 11px; background: rgba(0, 0, 0, 0.55);
      }
    </style>
  </head>
  <body>
    <video id="v" controls autoplay playsinline preload="auto" src="/video.mp4"></video>
    <a class="dl" href="/video.mp4" download="casa-do-urso-93s.mp4">baixar mp4</a>
    <script>
      // iOS pede muted para o autoplay; se o navegador barrar, o usuário dá play
      const v = document.getElementById('v');
      v.play().catch(() => {});
    </script>
  </body>
</html>`;

const server = createServer((req, res) => {
  const url = new URL(req.url ?? '/', `http://${req.headers.host ?? 'localhost'}`);

  if (url.pathname === '/' || url.pathname === '/index.html') {
    res.writeHead(200, {'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store'});
    res.end(PAGE);
    return;
  }

  if (url.pathname === '/video.mp4') {
    if (!existsSync(FILE)) {
      res.writeHead(404, {'content-type': 'text/plain; charset=utf-8'}).end('vídeo não encontrado');
      return;
    }
    const size = statSync(FILE).size;
    const range = req.headers.range;
    if (range) {
      const m = /bytes=(\d*)-(\d*)/.exec(range);
      const start = m && m[1] ? Number(m[1]) : 0;
      const end = m && m[2] ? Number(m[2]) : size - 1;
      if (start >= size || end >= size || start > end) {
        res.writeHead(416, {'content-range': `bytes */${size}`}).end();
        return;
      }
      res.writeHead(206, {
        'content-type': 'video/mp4',
        'content-length': end - start + 1,
        'content-range': `bytes ${start}-${end}/${size}`,
        'accept-ranges': 'bytes',
        'cache-control': 'no-store',
      });
      createReadStream(FILE, {start, end}).pipe(res);
      return;
    }
    res.writeHead(200, {
      'content-type': 'video/mp4',
      'content-length': size,
      'accept-ranges': 'bytes',
      'cache-control': 'no-store',
    });
    createReadStream(FILE).pipe(res);
    return;
  }

  res.writeHead(404, {'content-type': 'text/plain; charset=utf-8'}).end('nada aqui');
});

server.listen(PORT, HOST, () => {
  console.log(`[video] player em http://${HOST}:${PORT} · ${FILE}`);
});
