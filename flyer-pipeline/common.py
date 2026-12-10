"""Shared helpers for the Kanpai flyer pipeline.

- Polite HTTP: per-host throttle, retry with backoff on 429/5xx, robots.txt check,
  and an on-disk response cache so interrupted runs resume without re-fetching.
- Manifest: one JSON file (manifest.json) keyed by record id. Every stage reads and
  writes it, so it is the single source of truth and is safe to re-run.
- Rights: license normalisation and the publishable allow-list.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
MANIFEST = ROOT / "manifest.json"
CACHE = ROOT / ".cache"
ORIGINALS = ROOT / "originals"      # git-ignored, never deployed
WORK = ROOT / "work"                # git-ignored review derivatives
LOG = ROOT / "logs"
TAGS = ROOT / "tags"                # vision metadata, one JSON per record (committed)

UA = "flyer-archive-research/0.1 (non-commercial cultural archive research; python-urllib)"

# Seconds between requests per host. Wikimedia rate-limits aggressively.
HOST_DELAY = {
    "commons.wikimedia.org": 3.0,
    "upload.wikimedia.org": 1.5,
    "www.loc.gov": 3.0,
    "tile.loc.gov": 1.5,
    "api.europeana.eu": 1.0,
    "archive.org": 1.5,
    "api.artic.edu": 1.0,
    "www.artic.edu": 1.0,
    "api.are.na": 1.0,
    "images.are.na": 0.3,
}
DEFAULT_DELAY = 2.0
_last: dict[str, float] = {}
_robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}

# ---------------------------------------------------------------- rights
# Rights classes that may be published once a human verifies the evidence.
PUBLISHABLE_RIGHTS = {"public_domain", "cc0", "cc-by", "cc-by-sa",
                      "owned", "creator_permission", "licensed"}
RIGHTS_LABELS = {
    "public_domain": "Public domain", "cc0": "CC0", "cc-by": "CC BY", "cc-by-sa": "CC BY-SA",
    "owned": "Owned by Kanpai", "creator_permission": "Creator permission", "licensed": "Licensed",
    "cc-by-nc": "CC BY-NC (not publishable)", "cc-by-nd": "CC BY-ND (not publishable)",
    "in_copyright": "In copyright", "unknown": "Unknown",
}


def is_publishable(r: dict) -> bool:
    """Both gates: curator approval AND verified publishable rights."""
    return (r.get("curation") == "approved" and r.get("rights_verified") is True
            and r.get("rights") in PUBLISHABLE_RIGHTS and r.get("stage") in ("collected", "tagged")
            and not r.get("duplicate_of"))


def publication_basis(r: dict) -> str | None:
    """Why a record may be shown publicly. Kept separate from the factual rights metadata.
    "licence":   curator-approved AND rights verified as PD / open licence / permission / owned.
    "editorial": curator-approved AND a founder editorial-publication decision is on record.
                 Rights stay as recorded (usually "unknown"); this is NOT a licence or permission claim.
    None:        not displayable."""
    if r.get("curation") != "approved" or r.get("stage") not in ("collected", "tagged") or r.get("duplicate_of"):
        return None
    if r.get("rights_verified") is True and r.get("rights") in PUBLISHABLE_RIGHTS:
        return "licence"
    p = r.get("publication") or {}
    if p.get("basis") == "editorial" and p.get("decided_by") == "founder" and p.get("decided_at"):
        return "editorial"
    return None


def normalise_license(text: str | None, url: str | None = None) -> str:
    s = f"{text or ''} {url or ''}".lower()
    if not s.strip():
        return "unknown"
    if "cc0" in s or "publicdomain/zero" in s:
        return "cc0"
    if "public domain" in s or s.strip().startswith("pd") or "publicdomain/mark" in s or "pd-" in s:
        return "public_domain"
    if "no known restrictions" in s or "no known copyright" in s:
        return "public_domain"
    if re.search(r"by-nc|by nc|noncommercial|non-commercial", s):
        return "cc-by-nc"
    if re.search(r"by-nd|by nd|noderiv", s):
        return "cc-by-nd"
    if "by-sa" in s or "by sa" in s or "sharealike" in s or "share alike" in s:
        return "cc-by-sa"
    if "cc by" in s or "cc-by" in s or "licenses/by/" in s or "attribution" in s:
        return "cc-by"
    if "in copyright" in s or "rightsstatements.org/vocab/inc" in s or "all rights reserved" in s:
        return "in_copyright"
    return "unknown"


# ---------------------------------------------------------------- http
def _host(url: str) -> str:
    return urllib.parse.urlparse(url).netloc


def robots_ok(url: str) -> bool:
    p = urllib.parse.urlparse(url)
    base = f"{p.scheme}://{p.netloc}"
    if base not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        rp.set_url(base + "/robots.txt")
        try:
            req = urllib.request.Request(base + "/robots.txt", headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=20) as f:
                rp.parse(f.read().decode("utf-8", "replace").splitlines())
            _robots[base] = rp
        except urllib.error.HTTPError as e:
            # 4xx robots => no rules; 5xx => be conservative but allow APIs
            _robots[base] = None if e.code >= 400 else rp
        except Exception:
            _robots[base] = None
    rp = _robots[base]
    return True if rp is None else rp.can_fetch(UA, url)


_host_locks: dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()


def _throttle(url: str) -> None:
    """Per-host spacing; safe across threads (one request at a time per host)."""
    h = _host(url)
    with _locks_guard:
        lk = _host_locks.setdefault(h, threading.Lock())
    with lk:
        wait = HOST_DELAY.get(h, DEFAULT_DELAY) - (time.time() - _last.get(h, 0))
        if wait > 0:
            time.sleep(wait)
        _last[h] = time.time()


def fetch(url: str, *, binary: bool = False, cache: bool = True, retries: int = 5,
          timeout: int = 60, check_robots: bool = True) -> bytes:
    """GET with throttle, retries and disk cache. Raises on final failure."""
    key = hashlib.sha1(url.encode()).hexdigest()
    cpath = CACHE / ("bin" if binary else "txt") / key[:2] / key
    if cache and cpath.exists():
        return cpath.read_bytes()
    if check_robots and not robots_ok(url):
        raise PermissionError(f"robots.txt disallows {url}")
    err: Exception | None = None
    for attempt in range(retries):
        _throttle(url)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=timeout) as f:
                data = f.read()
            if cache:
                cpath.parent.mkdir(parents=True, exist_ok=True)
                cpath.write_bytes(data)
            return data
        except urllib.error.HTTPError as e:
            err = e
            if e.code in (429, 500, 502, 503, 504):
                ra = e.headers.get("Retry-After")
                delay = int(ra) if ra and ra.isdigit() else 5 * 2 ** attempt
                time.sleep(min(delay, 90))
                continue
            raise
        except PermissionError:
            raise
        except Exception as e:  # timeouts, resets, TLS errors
            err = e
            if "SSL" in str(e) or "certificate" in str(e).lower():
                break  # TLS failures do not fix themselves on retry
            time.sleep(3 * 2 ** attempt)
    raise RuntimeError(f"fetch failed after {retries} tries: {url}: {err}")


def fetch_json(url: str, **kw):
    return json.loads(fetch(url, **kw).decode("utf-8"))


# ---------------------------------------------------------------- manifest
def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_manifest() -> dict:
    if MANIFEST.exists():
        return json.loads(MANIFEST.read_text())
    return {"version": 1, "records": {}}


def save_manifest(m: dict) -> None:
    tmp = MANIFEST.with_suffix(".tmp")
    tmp.write_text(json.dumps(m, indent=1, ensure_ascii=False, sort_keys=True))
    os.replace(tmp, MANIFEST)


def record_id(source: str, source_key: str) -> str:
    return f"{source}-{hashlib.sha1(source_key.encode()).hexdigest()[:10]}"


def slugify(s: str, n: int = 60) -> str:
    s = re.sub(r"[^\w\s-]", "", (s or "").lower(), flags=re.UNICODE)
    s = re.sub(r"[\s_-]+", "-", s).strip("-")
    s = s.encode("ascii", "ignore").decode() or "flyer"
    return s[:n].strip("-")


def strip_html(s: str | None) -> str | None:
    if s is None:
        return None
    t = re.sub(r"<[^>]+>", " ", s)
    t = re.sub(r"\s+", " ", t).strip()
    return t or None


def new_record(**kw) -> dict:
    """Skeleton record. Unknown factual fields stay None, never guessed."""
    r = {
        "id": None, "source": None, "source_url": None, "image_url": None,
        "title": None, "event_name": None, "designer": None, "year": None,
        "city": None, "country": None, "event_category": None,
        "description_source": None,
        "rights": "unknown", "license_name": None, "license_url": None,
        "credit_line": None, "rights_evidence": None,
        "download_permitted": False,
        "discovery_query": None, "discovered_at": now(),
        # pipeline state
        "stage": "discovered",          # discovered -> collected -> tagged
        "download_error": None, "sha256": None, "phash": None,
        "duplicate_of": None, "width": None, "height": None,
        "palette": None, "visual": None, "prompt": None,
        # human review state (never set automatically)
        "curation": "pending",          # pending | approved | rejected | later
        "rights_verified": False,
        "reviewed_at": None, "review_notes": None,
    }
    r.update(kw)
    return r


def upsert(m: dict, rec: dict) -> bool:
    """Insert a discovered record; never clobber review or pipeline state."""
    recs = m["records"]
    if rec["id"] in recs:
        old = recs[rec["id"]]
        for k in ("title", "designer", "year", "source_url", "image_url", "license_name",
                  "license_url", "credit_line", "rights_evidence", "description_source"):
            if rec.get(k) and not old.get(k):
                old[k] = rec[k]
        return False
    recs[rec["id"]] = rec
    return True


def log(msg: str, name: str = "pipeline") -> None:
    LOG.mkdir(exist_ok=True)
    line = f"{now()} {msg}"
    print(line, flush=True)
    with open(LOG / f"{name}.log", "a") as f:
        f.write(line + "\n")
