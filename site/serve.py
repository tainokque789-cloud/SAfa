import os, re, http.server, socketserver, mimetypes
ROOT = "/home/user/SAfa"
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _path(self):
        p = self.path.split("?")[0]
        if p in ("/", "/index.html"): return os.path.join(ROOT, "site/index.html")
        if p == "/video.mp4": return os.path.join(ROOT, "O_Tunel_1080x1920_30fps.mp4")
        if p.startswith("/provas/"): return os.path.join(ROOT, p.lstrip("/"))
        return None
    def do_HEAD(self): self.do_GET(head=True)
    def do_GET(self, head=False):
        fp = self._path()
        if not fp or not os.path.isfile(fp):
            self.send_error(404); return
        ctype = mimetypes.guess_type(fp)[0] or "application/octet-stream"
        size = os.path.getsize(fp)
        rng = self.headers.get("Range")
        start, end = 0, size - 1
        if rng:
            m = re.match(r"bytes=(\d*)-(\d*)", rng)
            if m:
                if m.group(1): start = int(m.group(1))
                if m.group(2): end = int(m.group(2))
                end = min(end, size - 1)
        self.send_response(206 if rng else 200)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Cache-Control", "public, max-age=600")
        if rng:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        if head: return
        with open(fp, "rb") as f:
            f.seek(start); left = end - start + 1
            while left > 0:
                chunk = f.read(min(262144, left))
                if not chunk: break
                try: self.wfile.write(chunk)
                except BrokenPipeError: return
                left -= len(chunk)
class S(socketserver.ThreadingTCPServer):
    allow_reuse_address = True; daemon_threads = True
S(("0.0.0.0", 8000), H).serve_forever()
