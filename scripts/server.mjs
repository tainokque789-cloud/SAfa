import http from 'node:http';
import { readFile } from 'node:fs/promises';
import { extname, join, normalize } from 'node:path';

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
};

/** Servidor estático mínimo: /  →  scene/index.html , /vendor/three/... → node_modules/three/... */
export function startServer(root, port = 0) {
  const server = http.createServer(async (req, res) => {
    try {
      const url = new URL(req.url, 'http://localhost');
      let p = decodeURIComponent(url.pathname);
      let file;
      if (p.startsWith('/vendor/three/')) file = join(root, 'node_modules/three', p.slice('/vendor/three/'.length));
      else if (p === '/' || p === '') file = join(root, 'scene', 'index.html');
      else file = join(root, normalize(p).replace(/^([/\\])+/, ''));
      const data = await readFile(file);
      res.writeHead(200, {
        'Content-Type': MIME[extname(file)] || 'application/octet-stream',
        'Cache-Control': 'no-store',
        'Cross-Origin-Opener-Policy': 'same-origin',
        'Cross-Origin-Embedder-Policy': 'require-corp',
      });
      res.end(data);
    } catch {
      res.writeHead(404).end('not found');
    }
  });
  return new Promise((resolve) => {
    server.listen(port, '0.0.0.0', () => resolve({ server, port: server.address().port }));
  });
}
