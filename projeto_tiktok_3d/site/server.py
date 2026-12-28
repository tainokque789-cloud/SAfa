#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
server.py — servidor estático mínimo para o site do mini-filme.
Serve a raiz do projeto (site/, entrega/, contact_sheet.jpg, audit_report.txt ...)
com suporte a HTTP Range (206) — necessário para o <video> fazer seek e loop.
Bind em 0.0.0.0 para funcionar atrás do proxy de preview. Sem X-Frame-Options,
então é incorporável em iframe.
"""
import os, re, sys, mimetypes, posixpath, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # projeto_tiktok_3d
PORT = int(os.environ.get("PORT", "8000"))


class Handler(BaseHTTPRequestHandler):
    server_version = "CapaceteFilm/1.0"
    protocol_version = "HTTP/1.1"

    # espelhos adicionais: /v2/* -> projeto_v2/* (entrega nova) e /raiz/* -> repo
    MOUNTS = (("/v2/", os.path.join(os.path.dirname(ROOT), "projeto_v2")),)

    def translate(self, path):
        p = urllib.parse.unquote(urllib.parse.urlparse(path).path)
        if p in ("/", "/index.html", ""):
            return os.path.join(ROOT, "site", "index.html")
        for pre, base in self.MOUNTS:
            if p.startswith(pre):
                rel = posixpath.normpath(p[len(pre):]).lstrip("/")
                if ".." in rel.split("/"):
                    return None
                return os.path.join(base, rel)
        p = posixpath.normpath(p).lstrip("/")
        if ".." in p.split("/"):
            return None
        full = os.path.join(ROOT, p)
        if os.path.isdir(full):
            full = os.path.join(full, "index.html")
        return full

    def do_HEAD(self):
        self._serve(True)

    def do_GET(self):
        self._serve(False)

    def _serve(self, head_only):
        path = self.translate(self.path)
        if not path or not os.path.isfile(path):
            self.send_error(404, "not found")
            return
        size = os.path.getsize(path)
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            ctype += "; charset=utf-8"

        start, end, code = 0, size - 1, 200
        rng = self.headers.get("Range")
        if rng:
            m = re.match(r"bytes=(\d*)-(\d*)", rng.strip())
            if m and (m.group(1) or m.group(2)):
                if m.group(1):
                    start = int(m.group(1))
                    if m.group(2):
                        end = min(int(m.group(2)), size - 1)
                else:                      # sufixo: bytes=-N
                    start = max(0, size - int(m.group(2)))
                    end = size - 1
                if start > end or start >= size:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                code = 206

        length = end - start + 1
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(length))
        self.send_header("Accept-Ranges", "bytes")
        if code == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Cache-Control", "public, max-age=0, must-revalidate")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        if head_only:
            return
        with open(path, "rb") as f:
            f.seek(start)
            remaining = length
            while remaining > 0:
                chunk = f.read(min(262144, remaining))
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    return
                remaining -= len(chunk)

    def log_message(self, fmt, *args):
        pass


def main():
    srv = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    srv.daemon_threads = True
    print(f"servindo {ROOT} em http://0.0.0.0:{PORT}/", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
