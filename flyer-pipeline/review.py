"""Private curation interface. Local only (binds 127.0.0.1), never deployed.

    .venv/bin/python review.py            # http://127.0.0.1:8765

Reads and writes manifest.json. Aesthetic approval and rights verification are
separate fields; a record is only publishable when both are set
(common.is_publishable).
"""
from __future__ import annotations

import json
import mimetypes
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

from common import (PUBLISHABLE_RIGHTS, RIGHTS_LABELS, ROOT, WORK, is_publishable,
                    load_manifest, now, save_manifest)

PORT = 8765
LOCK = threading.Lock()
UI = ROOT / "review" / "index.html"

CURATION = {"pending", "approved", "rejected", "later"}
EDITABLE = {"title", "event_name", "designer", "year", "city", "country", "event_category",
            "credit_line", "alt_text_human", "review_notes", "rights", "permission_ref",
            "brief_core", "visual_edits"}


def summary(r: dict) -> dict:
    keep = ("id", "source", "source_url", "title", "event_name", "designer", "year", "city", "country",
            "event_category", "suggested_category", "rights", "license_name", "license_url",
            "credit_line", "rights_evidence", "download_permitted", "stage", "download_error",
            "duplicate_of", "duplicate_kind", "width", "height", "palette", "visual", "triage",
            "alt_text", "alt_text_human", "brief_core", "prompt", "curation", "rights_verified",
            "reviewed_at", "review_notes", "permission_ref", "category_hint", "description_source",
            "visual_edits", "human_edits")
    out = {k: r.get(k) for k in keep}
    out["has_image"] = r.get("stage") in ("collected", "tagged")
    out["publishable"] = is_publishable(r)
    out["rights_label"] = RIGHTS_LABELS.get(r.get("rights"), r.get("rights"))
    out["rights_publishable_class"] = r.get("rights") in PUBLISHABLE_RIGHTS
    return out


def apply_patch(r: dict, patch: dict) -> str | None:
    if "curation" in patch:
        if patch["curation"] not in CURATION:
            return "bad curation value"
        r["curation"] = patch["curation"]
    if "rights_verified" in patch:
        v = bool(patch["rights_verified"])
        rights = patch.get("rights", r.get("rights"))
        if v and rights not in PUBLISHABLE_RIGHTS:
            return f"cannot verify: rights class '{rights}' is not publishable"
        r["rights_verified"] = v
        r["rights_verified_at"] = now() if v else None
    edits = []
    for k, v in patch.items():
        if k in EDITABLE:
            if k == "year" and v not in (None, ""):
                if not re.fullmatch(r"\d{4}", str(v)):
                    return "year must be 4 digits"
                v = int(v)
            if v == "":
                v = None
            if r.get(k) != v:
                edits.append({"field": k, "from": r.get(k), "to": v, "at": now()})
                r[k] = v
    if "rights" in patch and r.get("rights_verified") and r["rights"] not in PUBLISHABLE_RIGHTS:
        r["rights_verified"] = False
    if edits:
        r.setdefault("human_edits", []).extend(edits)
    r["reviewed_at"] = now()
    return None


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json"):
        if not isinstance(body, (bytes, bytearray)):
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        p = urlparse(self.path).path
        if p in ("/", "/index.html"):
            return self._send(200, UI.read_bytes(), "text/html; charset=utf-8")
        if p == "/api/records":
            with LOCK:
                m = load_manifest()
            recs = [summary(r) for r in m["records"].values()]
            return self._send(200, {"records": recs, "publishable_rights": sorted(PUBLISHABLE_RIGHTS),
                                    "rights_labels": RIGHTS_LABELS})
        if p.startswith("/img/"):
            name = unquote(p[5:])
            if "/" in name or ".." in name:
                return self._send(400, {"error": "bad path"})
            f = WORK / "img" / name
            if not f.exists():
                return self._send(404, {"error": "missing"})
            return self._send(200, f.read_bytes(), mimetypes.guess_type(f.name)[0] or "image/webp")
        self._send(404, {"error": "not found"})

    def do_POST(self):
        p = urlparse(self.path).path
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            return self._send(400, {"error": "bad json"})
        with LOCK:
            m = load_manifest()
            recs = m["records"]
            if p == "/api/batch":
                ids, patch = body.get("ids") or [], body.get("patch") or {}
                errs = {}
                for rid in ids:
                    if rid in recs:
                        e = apply_patch(recs[rid], patch)
                        if e:
                            errs[rid] = e
                save_manifest(m)
                return self._send(200, {"ok": True, "errors": errs,
                                        "records": [summary(recs[i]) for i in ids if i in recs]})
            mm = re.fullmatch(r"/api/records/([\w-]+)", p)
            if mm and mm.group(1) in recs:
                r = recs[mm.group(1)]
                e = apply_patch(r, body)
                if e:
                    return self._send(400, {"error": e})
                save_manifest(m)
                return self._send(200, {"ok": True, "record": summary(r)})
        self._send(404, {"error": "not found"})


if __name__ == "__main__":
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    print(f"Curation UI: http://127.0.0.1:{PORT}  (local only; Ctrl-C to stop)", flush=True)
    srv.serve_forever()
