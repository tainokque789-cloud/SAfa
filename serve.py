"""serve.py — servidor estático mínimo COM suporte a Range (bytes=).

O `python3 -m http.server` ignora o header Range e sempre devolve o arquivo
inteiro (HTTP 200), o que quebra seek/streaming do <video> em vários
navegadores. Este servidor serve web/ na porta 8080 (0.0.0.0) respondendo
206 Partial Content quando o navegador pede um trecho do MP4.

Uso: python3 serve.py [porta]   (padrão 8080; diretório web/ ao lado do script)
"""
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8080

TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".mp4": "video/mp4",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".gif": "image/gif",
    ".svg": "image/svg+xml",
    ".json": "application/json",
}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def do_GET(self):
        self._serve(head_only=False)

    def do_HEAD(self):
        self._serve(head_only=True)

    def _serve(self, head_only):
        path = unquote(urlparse(self.path).path)
        if path in ("/", ""):
            path = "/index.html"
        fpath = os.path.normpath(os.path.join(ROOT, path.lstrip("/")))
        if not fpath.startswith(os.path.abspath(ROOT)) or not os.path.isfile(fpath):
            self.send_response(404)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            if not head_only:
                self.wfile.write(b"404 nao encontrado")
            return
        size = os.path.getsize(fpath)
        ctype = TYPES.get(os.path.splitext(fpath)[1].lower(), "application/octet-stream")
        start, end, status = 0, size - 1, 200
        range_hdr = self.headers.get("Range", "")
        if range_hdr.startswith("bytes=") and "-" in range_hdr[6:]:
            a, b = range_hdr[6:].split("-", 1)
            try:
                if a:
                    start = int(a)
                    end = int(b) if b else size - 1
                else:  # sufixo: últimos N bytes
                    start = max(0, size - int(b))
                    end = size - 1
            except ValueError:
                start, end, status = 0, size - 1, 200
            else:
                start = max(0, min(start, size - 1))
                end = max(start, min(end, size - 1))
                status = 206
        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(length))
        self.send_header("Accept-Ranges", "bytes")
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        if head_only:
            return
        with open(fpath, "rb") as f:
            f.seek(start)
            remaining = length
            while remaining > 0:
                chunk = f.read(min(1024 * 256, remaining))
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    break
                remaining -= len(chunk)


if __name__ == "__main__":
    httpd = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"servindo web/ em 0.0.0.0:{PORT} (com Range)", flush=True)
    httpd.serve_forever()
