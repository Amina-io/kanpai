"""Stage 3: vision categorisation.

Vision runs inside Claude Code (plan option A, no paid API): this script makes
numbered contact sheets, Claude looks at them and writes JSON into tags/, and
`import` merges that JSON into the manifest.

    .venv/bin/python tag.py sheets --mode triage   # 20-up sheets of untriaged images -> work/sheets/
    .venv/bin/python tag.py sheets --mode detail   # 4-up large sheets of triage-passed images
    .venv/bin/python tag.py import                 # merge tags/*.json into manifest.json

tags/triage-*.json : {"<id>": {"is_flyer": bool, "quality": 1-5, "note": str}}
tags/detail-*.json : {"<id>": {visual DNA, see SCHEMA below}}

Everything written here is AI-suggested. It is flagged ai_suggested=True and is
shown as a suggestion in the curation UI. It never sets factual fields
(event name, designer, year, place) and never touches rights.
"""
from __future__ import annotations

import argparse
import json
import sys

from PIL import Image, ImageDraw, ImageFont

from common import TAGS, WORK, load_manifest, log, now, save_manifest

SHEETS = WORK / "sheets"
IMG = WORK / "img"

SCHEMA = {
    "event_category": "suggested category (rave | club night | disco | party | dinner | salon | book club | exhibition | concert | experimental music | dance | cabaret | festival | performance | community)",
    "observed": {
        "typography": "list of observable type traits",
        "composition": "one sentence",
        "texture": "list",
        "technique": "list of identifiable print/digital techniques (only if visible)",
        "density": "sparse | balanced | dense",
        "motifs": "list",
        "hierarchy": "one sentence on information hierarchy",
        "mood": "list",
    },
    "inferred": {"movements": "list of aesthetic movements/influences (inferred, not provenance)"},
    "era_look": "visual era it reads as (inference, not a date)",
    "distinctive": "one sentence: what makes it distinctive",
    "confidence": {"observed": "0-1", "inferred": "0-1"},
    "alt_text": "factual description for screen readers",
    "brief_core": "one-line original creative direction (no copying of composition, logos or illustrations)",
    # added for element-level sampling (Remix Studio); optional, describe only what is visible
    "observed.composition_traits": "list: alignment, symmetry/asymmetry, negative space, grid",
    "observed.imagery": "list: illustration / photo treatment / abstract graphics / collage",
    "observed.format": "list: framing, borders, where information sits",
    "why": "one sentence: why the design works (observable reasons only)",
    "_rule": "describe letterforms; never name a typeface unless it is printed on the flyer",
}


def _font(size):
    for p in ("/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/System/Library/Fonts/Helvetica.ttc"):
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            pass
    return ImageFont.load_default()


def sheets(mode: str, only_from: str | None = None, published: bool = False) -> None:
    m = load_manifest()["records"]
    if mode == "triage":
        seen = set()
        for f in TAGS.glob("triage-*.json"):
            seen.update(json.loads(f.read_text()).keys())
        ids = [r["id"] for r in m.values() if r["stage"] == "collected" and r.get("triage") is None
               and r["id"] not in seen]
        cols, rows, cell = 6, 5, 250
    else:
        # triage may still be only in tags/ (not yet imported); detail may already be written
        tri, done = {}, set()
        for f in TAGS.glob("triage-*.json"):
            tri.update(json.loads(f.read_text()))
        for f in TAGS.glob("detail-*.json"):
            done.update(json.loads(f.read_text()).keys())
        def passed(r):
            t = r.get("triage") or tri.get(r["id"]) or {}
            return bool(t.get("is_flyer")) and int(t.get("quality", 0)) >= 3
        ids = [r["id"] for r in m.values() if r["stage"] in ("collected", "tagged") and passed(r)
               and r.get("visual") is None and r["id"] not in done]
        if only_from:  # restrict to ids triaged in tags/<only_from>*.json
            keep = set()
            for f in TAGS.glob(f"{only_from}*.json"):
                keep.update(json.loads(f.read_text()).keys())
            ids = [i for i in ids if i in keep]
        if published:  # only records live on the site (publication gate), for the Remix Studio DNA pass
            from common import publication_basis
            ids = [i for i in ids if publication_basis(m[i])]
        ids.sort(key=lambda i: -int((m[i].get("triage") or tri.get(i) or {}).get("quality", 0)))
        cols, rows, cell = 2, 2, 720
    SHEETS.mkdir(parents=True, exist_ok=True)
    for old in SHEETS.glob(f"{mode}-*"):
        old.unlink()
    per = cols * rows
    font = _font(28 if mode == "triage" else 34)
    index = {}
    for s in range(0, len(ids), per):
        chunk = ids[s:s + per]
        sheet = Image.new("RGB", (cols * cell, rows * (cell + 40)), "white")
        d = ImageDraw.Draw(sheet)
        for i, rid in enumerate(chunk):
            src = IMG / f"{rid}-{480 if mode == 'triage' else 1200}.webp"
            x, y = (i % cols) * cell, (i // cols) * (cell + 40)
            try:
                im = Image.open(src).convert("RGB")
                im.thumbnail((cell - 8, cell - 8))
                sheet.paste(im, (x + (cell - im.width) // 2, y + 40 + (cell - im.height) // 2))
            except Exception as e:
                d.text((x + 10, y + 60), f"missing {e}", fill="red")
            d.text((x + 6, y + 4), str(i + 1), fill="black", font=font)
        name = f"{mode}-{s // per + 1:03d}"
        sheet.save(SHEETS / f"{name}.jpg", quality=80)
        index[name] = chunk
    (SHEETS / f"{mode}-index.json").write_text(json.dumps(index, indent=1))
    print(f"{len(ids)} images -> {len(index)} {mode} sheets in {SHEETS}")


def import_tags() -> None:
    mf = load_manifest()
    m = mf["records"]
    n_t = n_d = 0
    for f in sorted(TAGS.glob("triage-*.json")):
        for rid, t in json.loads(f.read_text()).items():
            if rid in m:
                t = dict(t)
                t["pass"] = bool(t.get("is_flyer")) and int(t.get("quality", 0)) >= 3
                t["ai_suggested"] = True
                m[rid]["triage"] = t
                n_t += 1
    for f in sorted(TAGS.glob("detail-*.json")):
        for rid, t in json.loads(f.read_text()).items():
            if rid not in m:
                print("unknown id", rid, file=sys.stderr)
                continue
            r = m[rid]
            r["visual"] = {k: v for k, v in t.items() if k not in ("alt_text", "brief_core", "event_category")}
            r["visual"]["ai_suggested"] = True
            r["visual"]["tagged_at"] = now()
            r["alt_text"] = r.get("alt_text_human") or t.get("alt_text")
            r["brief_core"] = t.get("brief_core")
            r["suggested_category"] = t.get("event_category")
            if r["stage"] == "collected":
                r["stage"] = "tagged"
            n_d += 1
    save_manifest(mf)
    log(f"imported triage={n_t} detail={n_d}", "tag")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("sheets")
    s.add_argument("--mode", choices=["triage", "detail"], default="triage")
    s.add_argument("--from", dest="only_from", help="detail only: restrict to ids in tags/<prefix>*.json")
    s.add_argument("--published", action="store_true", help="detail only: restrict to records that pass publication_basis()")
    sp.add_parser("import")
    a = ap.parse_args()
    if a.cmd == "sheets":
        sheets(a.mode, a.only_from, a.published)
    else:
        import_tags()
