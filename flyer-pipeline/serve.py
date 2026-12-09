"""Local static server for the site (no Vercel needed).

    .venv/bin/python serve.py             # serves the repo; /flyers/ = the PUBLISH build
    .venv/bin/python serve.py --preview   # /flyers/ = work/preview/flyers (candidates, not deployed)

http://127.0.0.1:8766/flyers/   (folder URLs resolve to index.html, like Vercel)
Formspree is mocked automatically on localhost (see site/flyers.js).
"""
from __future__ import annotations

import argparse
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from common import REPO, WORK

PORT = 8766


class H(SimpleHTTPRequestHandler):
    preview = False

    def translate_path(self, path):
        p = path.split("?", 1)[0].split("#", 1)[0]
        if self.preview and (p == "/flyers" or p.startswith("/flyers/")):
            rel = p[len("/flyers"):].lstrip("/")
            return str((WORK / "preview" / "flyers" / rel))
        return super().translate_path(path)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--port", type=int, default=PORT)
    a = ap.parse_args()
    H.preview = a.preview
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), functools.partial(H, directory=str(REPO)))
    print(f"Site: http://127.0.0.1:{a.port}/flyers/  ({'PREVIEW candidates' if a.preview else 'publish build'})", flush=True)
    srv.serve_forever()
