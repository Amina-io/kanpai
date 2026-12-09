"""Stage 2: collect permitted images, dedupe, make derivatives, extract palettes.

    .venv/bin/python ingest.py                      # collect every permitted, not-yet-collected record
    .venv/bin/python ingest.py --retry-failed       # also retry records whose download failed
    .venv/bin/python ingest.py --dir ~/flyers --source-name "Amina's events" [--sidecar sidecar.csv]

Only records with download_permitted=True are fetched. Each image is:
  sha256 (exact dedupe) -> auto-orient -> perceptual hash (near-duplicate check)
  -> original kept in originals/ (git-ignored) -> EXIF/GPS stripped by re-encoding
  -> 480w and 1200w WebP in work/img/ -> palette of HEX colours.
Failures are written to the record (download_error) and logs/ingest.log, and
counted in the run summary. Nothing is skipped silently.

Local-folder imports: sidecar.csv columns (all optional except filename):
  filename,title,event_name,designer,year,city,country,event_category,source_url,
  rights,license_name,license_url,credit_line,permission_ref
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import imagehash
import numpy as np
from PIL import Image, ImageOps

from common import (PUBLISHABLE_RIGHTS, ORIGINALS, WORK, fetch, load_manifest, log, new_record, normalise_license,
                    now, record_id, save_manifest)

Image.MAX_IMAGE_PIXELS = 400_000_000
IMG_OUT = WORK / "img"
SIZES = (480, 1200)
NEAR_DUP_DISTANCE = 6  # phash hamming distance treated as the same artwork
WORKERS = 8
TIMEOUT = 45


def palette(img: Image.Image, k: int = 6) -> list[dict]:
    """K-means palette on a downsampled copy. Returns [{hex, share}] sorted by share."""
    small = img.convert("RGB").copy()
    small.thumbnail((160, 160))
    px = np.asarray(small, dtype=np.float32).reshape(-1, 3)
    rng = np.random.default_rng(7)
    centers = px[rng.choice(len(px), size=min(k, len(px)), replace=False)]
    for _ in range(20):
        d = ((px[:, None, :] - centers[None, :, :]) ** 2).sum(-1)
        lab = d.argmin(1)
        new = np.array([px[lab == i].mean(0) if (lab == i).any() else centers[i] for i in range(len(centers))])
        if np.allclose(new, centers, atol=0.5):
            break
        centers = new
    counts = np.bincount(lab, minlength=len(centers)) / len(px)
    out = []
    for c, s in sorted(zip(centers, counts), key=lambda t: -t[1]):
        hx = "#{:02X}{:02X}{:02X}".format(*[int(round(v)) for v in c])
        # merge near-identical swatches
        if any(sum((int(hx[i:i + 2], 16) - int(o["hex"][i:i + 2], 16)) ** 2 for i in (1, 3, 5)) < 300 for o in out):
            continue
        out.append({"hex": hx, "share": round(float(s), 3)})
    return out


def process(rec: dict, raw: bytes, m: dict, by_sha: dict, phashes: list) -> None:
    sha = hashlib.sha256(raw).hexdigest()
    rec["sha256"] = sha
    if sha in by_sha and by_sha[sha] != rec["id"]:
        rec["duplicate_of"] = by_sha[sha]
        rec["duplicate_kind"] = "exact"
        rec["stage"] = "duplicate"
        log(f"exact duplicate {rec['id']} == {by_sha[sha]}", "ingest")
        return
    img = Image.open(io.BytesIO(raw))
    img.load()
    img = ImageOps.exif_transpose(img)
    if img.mode not in ("RGB", "L"):
        bg = Image.new("RGB", img.size, (255, 255, 255))
        rgba = img.convert("RGBA")
        bg.paste(rgba, mask=rgba.split()[-1])
        img = bg
    img = img.convert("RGB")
    if min(img.size) < 400:
        raise ValueError(f"image too small for the archive ({img.width}x{img.height}); source only offers a preview")
    ph = imagehash.phash(img)
    for other_id, other_ph in phashes:
        if other_id != rec["id"] and (ph - other_ph) <= NEAR_DUP_DISTANCE:
            rec["duplicate_of"] = other_id
            rec["duplicate_kind"] = f"near (phash distance {ph - other_ph})"
            rec["stage"] = "duplicate"
            rec["phash"] = str(ph)
            log(f"near duplicate {rec['id']} ~ {other_id} d={ph - other_ph}", "ingest")
            return
    ext = (img.format or "jpg").lower()
    ORIGINALS.mkdir(parents=True, exist_ok=True)
    (ORIGINALS / f"{rec['id']}.{'jpg' if ext in ('jpeg', 'mpo') else ext}").write_bytes(raw)
    IMG_OUT.mkdir(parents=True, exist_ok=True)
    for w in SIZES:
        d = img.copy()
        if d.width > w:
            d = d.resize((w, round(d.height * w / d.width)), Image.LANCZOS)
        # Re-encoding without exif= drops all EXIF/GPS metadata.
        d.save(IMG_OUT / f"{rec['id']}-{w}.webp", "WEBP", quality=82, method=5)
    rec.update(width=img.width, height=img.height, phash=str(ph), palette=palette(img),
               stage="collected", download_error=None, collected_at=now())
    by_sha[sha] = rec["id"]
    phashes.append((rec["id"], ph))


def _indexes(m: dict):
    by_sha, phashes = {}, []
    for r in m["records"].values():
        if r.get("stage") in ("collected", "tagged") and r.get("sha256"):
            by_sha[r["sha256"]] = r["id"]
            if r.get("phash"):
                phashes.append((r["id"], imagehash.hex_to_hash(r["phash"])))
    return by_sha, phashes


def collect(m: dict, retry_failed: bool) -> dict:
    by_sha, phashes = _indexes(m)
    stats = {"attempted": 0, "collected": 0, "duplicates": 0, "failed": 0}
    todo = [r for r in m["records"].values()
            if r.get("download_permitted") and r.get("image_url") and r.get("stage") == "discovered"
            and (retry_failed or not r.get("download_error"))]
    log(f"collect: {len(todo)} records to fetch ({WORKERS} parallel downloads, per-host throttled)", "ingest")

    def dl(rec):
        try:
            return rec, fetch(rec["image_url"], binary=True, cache=False, timeout=TIMEOUT, retries=3), None
        except Exception as e:
            return rec, None, e

    pool = ThreadPoolExecutor(WORKERS)
    for i, (rec, raw, err) in enumerate(pool.map(dl, todo), 1):
        stats["attempted"] += 1
        try:
            if err:
                raise err
            process(rec, raw, m, by_sha, phashes)
            if rec["stage"] == "duplicate":
                stats["duplicates"] += 1
            else:
                stats["collected"] += 1
        except Exception as e:
            rec["download_error"] = f"{type(e).__name__}: {e}"[:300]
            stats["failed"] += 1
            log(f"FAILED {rec['id']} {rec['image_url']}: {rec['download_error']}", "ingest")
        if i % 10 == 0:
            save_manifest(m)
            log(f"progress {i}/{len(todo)} {stats}", "ingest")
    save_manifest(m)
    return stats


def import_dir(m: dict, folder: Path, source_name: str, sidecar: Path | None) -> dict:
    meta = {}
    if sidecar and sidecar.exists():
        with open(sidecar, newline="") as f:
            for row in csv.DictReader(f):
                meta[row["filename"]] = {k: (v or None) for k, v in row.items()}
    by_sha, phashes = _indexes(m)
    stats = {"attempted": 0, "collected": 0, "duplicates": 0, "failed": 0}
    for p in sorted(folder.iterdir()):
        if p.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".gif"):
            continue
        stats["attempted"] += 1
        sm = meta.get(p.name, {})
        rid = record_id("local", f"{source_name}/{p.name}")
        if rid in m["records"] and m["records"][rid]["stage"] != "discovered":
            continue
        rights = normalise_license(sm.get("rights") or sm.get("license_name"), sm.get("license_url"))
        if (sm.get("rights") or "").lower() in ("owned", "creator_permission", "licensed"):
            rights = sm["rights"].lower()
        rec = new_record(
            id=rid, source=source_name, source_url=sm.get("source_url"), title=sm.get("title") or p.stem,
            event_name=sm.get("event_name"), designer=sm.get("designer"),
            year=int(sm["year"]) if (sm.get("year") or "").isdigit() else None,
            city=sm.get("city"), country=sm.get("country"), event_category=sm.get("event_category"),
            rights=rights, license_name=sm.get("license_name"), license_url=sm.get("license_url"),
            credit_line=sm.get("credit_line"),
            rights_evidence={"kind": "local import sidecar", "statement": sm.get("permission_ref") or "No permission reference supplied."},
            download_permitted=True, discovery_query=f"local:{folder}",
            private_review=rights not in PUBLISHABLE_RIGHTS,
        )
        m["records"][rid] = rec
        try:
            process(rec, p.read_bytes(), m, by_sha, phashes)
            stats["duplicates" if rec["stage"] == "duplicate" else "collected"] += 1
        except Exception as e:
            rec["download_error"] = f"{type(e).__name__}: {e}"[:300]
            stats["failed"] += 1
            log(f"FAILED local {p}: {rec['download_error']}", "ingest")
    save_manifest(m)
    return stats


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--retry-failed", action="store_true")
    ap.add_argument("--timeout", type=int, default=45)
    ap.add_argument("--dir", type=Path)
    ap.add_argument("--source-name", default="Local import")
    ap.add_argument("--sidecar", type=Path)
    a = ap.parse_args()
    TIMEOUT = a.timeout
    m = load_manifest()
    if a.dir:
        s = import_dir(m, a.dir.expanduser(), a.source_name, a.sidecar or (a.dir / "sidecar.csv"))
    else:
        s = collect(m, a.retry_failed)
    log(f"RUN SUMMARY {s}", "ingest")
