"""Shared fixtures: a local server, one browser, and a network stub that blocks every real request."""
import functools
import http.server
import json
import os
import socketserver
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
FORMSPREE = "formspree.io"


# ---------------------------------------------------------------- fixtures

@pytest.fixture(scope="session")
def base_url():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    handler = functools.partial(Quiet, directory=str(ROOT))
    socketserver.TCPServer.allow_reuse_address = True
    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


@pytest.fixture(scope="session")
def browser():
    kind = os.environ.get("KANPAI_BROWSER", "chromium")
    with sync_playwright() as p:
        bt = getattr(p, kind)
        kwargs = {}
        exe = os.environ.get("KANPAI_CHROME")
        if kind == "chromium" and not exe and Path("/usr/bin/google-chrome").exists():
            try:
                b = bt.launch()
            except Exception:
                b = bt.launch(executable_path="/usr/bin/google-chrome")
        else:
            if exe:
                kwargs["executable_path"] = exe
            b = bt.launch(**kwargs)
        yield b
        b.close()


class Net:
    """Routes every request. Local files pass, Formspree gets a stub, anything else is an escape."""

    def __init__(self):
        self.sent = []          # Formspree payloads
        self.escaped = []       # any other external request
        self.mode = "ok"        # ok | fail | slow
        self.delay = 0

    def handle(self, route):
        url = route.request.url
        host = urlparse(url).hostname or ""
        if host in ("127.0.0.1", "localhost"):
            return route.continue_()
        if FORMSPREE in host:
            self.sent.append(json.loads(route.request.post_data or "{}"))
            if self.delay:
                time.sleep(self.delay)
            if self.mode == "fail":
                return route.fulfill(status=500, content_type="application/json", body='{"error":"stub failure"}')
            return route.fulfill(status=200, content_type="application/json", body='{"ok":true}')
        self.escaped.append(url)
        return route.abort()


@pytest.fixture
def ctx(browser):
    net = Net()
    c = browser.new_context(viewport={"width": 1280, "height": 900}, reduced_motion="reduce")
    c.route("**/*", net.handle)
    c.net = net
    yield c
    c.close()
    assert net.escaped == [], f"External requests escaped the stub: {net.escaped}"
