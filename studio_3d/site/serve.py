#!/usr/bin/env python3
"""Servidor estatico minimo com suporte a Range (206) para o player de video."""
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

ROOT = os.path.dirname(os.path.abspath(__file__))
PORT = 8080
TYPES = {
    ".html": "text/html; charset=utf-8",
    ".mp4": "video/mp4",
    ".css": "text/css",
    ".js": "text/javascript",
    ".txt": "text/plain; charset=utf-8",
}


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def _filepath(self):
        u = urlparse(self.path).path
        if u == "/":
            u = "/index.html"
        p = os.path.normpath(os.path.join(ROOT, unquote(u).lstrip("/")))
        if not p.startswith(ROOT):
            return None
        return p

    def _handle(self, body=True):
        p = self._filepath()
        if not p or not os.path.isfile(p):
            self.send_response(404)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", "9")
            self.end_headers()
            if body:
                self.wfile.write(b"not found")
            return
        size = os.path.getsize(p)
        ctype = TYPES.get(os.path.splitext(p)[1].lower(), "application/octet-stream")
        start, end, partial = 0, size - 1, False
        rng = self.headers.get("Range", "")
        if rng.startswith("bytes="):
            spec = rng[6:].split(",")[0].strip()
            if "-" in spec:
                a, b = spec.split("-", 1)
                if a == "":
                    start = max(size - int(b), 0)
                else:
                    start = int(a)
                    if b:
                        end = int(b)
                partial = True
        end = min(end, size - 1)
        length = end - start + 1
        self.send_response(206 if partial else 200)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if partial:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        if not body:
            return
        with open(p, "rb") as f:
            f.seek(start)
            remaining = length
            while remaining > 0:
                chunk = f.read(min(262144, remaining))
                if not chunk:
                    break
                self.wfile.write(chunk)
                remaining -= len(chunk)

    def do_GET(self):
        self._handle(True)

    def do_HEAD(self):
        self._handle(False)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()
