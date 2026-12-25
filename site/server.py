#!/usr/bin/env python3
"""Servidor estático mínimo com suporte a Range (streaming de MP4 com seek).
Serve esta pasta (site/) em 0.0.0.0:PORT (padrão 8000)."""
import http.server
import os
import re

ROOT = os.path.dirname(os.path.abspath(__file__))


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT, **kwargs)

    def send_head(self):
        rng = self.headers.get("Range")
        if rng:
            path = self.translate_path(self.path)
            if os.path.isfile(path):
                m = re.match(r"bytes=(\d+)-(\d*)$", rng)
                if m:
                    size = os.path.getsize(path)
                    start = int(m.group(1))
                    end = int(m.group(2)) if m.group(2) else size - 1
                    end = min(end, size - 1)
                    if start > end or start >= size:
                        self.send_error(416, "Range Not Satisfiable")
                        return None
                    f = open(path, "rb")
                    f.seek(start)
                    self._remaining = end - start + 1
                    self.send_response(206)
                    self.send_header("Content-Type", self.guess_type(path))
                    self.send_header("Accept-Ranges", "bytes")
                    self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                    self.send_header("Content-Length", str(self._remaining))
                    self.end_headers()
                    return f
        return super().send_head()

    def copyfile(self, source, outputfile):
        remaining = getattr(self, "_remaining", None)
        if remaining is None:
            return super().copyfile(source, outputfile)
        while remaining > 0:
            chunk = source.read(min(65536, remaining))
            if not chunk:
                break
            outputfile.write(chunk)
            remaining -= len(chunk)

    def log_message(self, fmt, *args):
        pass  # silencioso


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    httpd = http.server.ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print(f"Site servindo {ROOT} em 0.0.0.0:{port}", flush=True)
    httpd.serve_forever()
