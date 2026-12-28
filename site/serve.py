"""Servidor estático mínimo com suporte a Range (necessário para buscar no vídeo).

Serve site/ como raiz e expõe deliverables/ em /media/, sem duplicar arquivos.
  python3 site/serve.py [porta]
"""
import os
import re
import posixpath
import urllib.parse
import http.server
import socketserver

ROOT = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(ROOT)
DELIV = os.path.join(REPO, "deliverables")
MIME = {
    ".html": "text/html; charset=utf-8",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".mp4": "video/mp4",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
}
CHUNK = 256 * 1024


class Handler(http.server.SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    # ---- resolve /media/<x> para deliverables/ (ou site/media/) --------------
    def translate_path(self, path):
        p = urllib.parse.urlparse(path).path
        if p.startswith("/media/"):
            rel = posixpath.normpath(urllib.parse.unquote(p[len("/media/"):]))
            for base in (DELIV, os.path.join(ROOT, "media")):
                cand = os.path.join(base, rel)
                if os.path.isfile(cand):
                    return cand
        return super().translate_path(path)

    def end_headers(self):
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, fmt, *args):
        print("%s  %s" % (self.address_string(), fmt % args), flush=True)

    # ---- GET com Range -----------------------------------------------------
    def do_GET(self):
        p = urllib.parse.urlparse(self.path).path
        if p == "/":
            p = "/index.html"
        fs = self.translate_path(p)
        if os.path.isdir(fs):
            fs = os.path.join(fs, "index.html")
        if not os.path.isfile(fs):
            self.send_error(404, "not found")
            return
        size = os.path.getsize(fs)
        ext = os.path.splitext(fs)[1].lower()
        ctype = MIME.get(ext, "application/octet-stream")
        rng = self.headers.get("Range")
        m = re.match(r"bytes=(\d*)-(\d*)$", (rng or "").strip())
        start, end = 0, size - 1
        partial = False
        if m and size:
            a, b = m.group(1), m.group(2)
            if a == "" and b:
                start = max(0, size - int(b))
                end = size - 1
            elif a != "":
                start = int(a)
                end = int(b) if b else size - 1
            end = min(end, size - 1)
            if start > end or start >= size:
                self.send_response(416)
                self.send_header("Content-Range", "bytes */%d" % size)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            partial = True
        length = end - start + 1
        self.send_response(206 if partial else 200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(length))
        if partial:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        self.end_headers()
        if self.command == "HEAD":
            return
        with open(fs, "rb") as f:
            f.seek(start)
            left = length
            while left > 0:
                buf = f.read(min(CHUNK, left))
                if not buf:
                    break
                try:
                    self.wfile.write(buf)
                except (BrokenPipeError, ConnectionResetError):
                    return
                left -= len(buf)

    def do_HEAD(self):
        self.do_GET()


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


if __name__ == "__main__":
    import sys
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    with Server(("0.0.0.0", port), Handler) as httpd:
        print("servindo %s em 0.0.0.0:%d" % (ROOT, port), flush=True)
        httpd.serve_forever()
