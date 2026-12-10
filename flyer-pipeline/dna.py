"""Visual DNA as individually selectable elements, plus precomputed related flyers.

Every element comes from data already on the record: the extracted palette, the
vision-pass observations (visual.observed / inferred), the curated aesthetic
classification and the image's own pixel dimensions. Nothing here adds facts.
Elements carry a stable id so the detail page, flyers.json and the visitor's
saved selections (localStorage) all refer to the same thing.
"""
from __future__ import annotations

import hashlib
import re
from fractions import Fraction

CATEGORIES = [  # order = display order everywhere
    ("color", "Colour"), ("typography", "Typography"), ("composition", "Composition"),
    ("aesthetic", "Aesthetic"), ("texture", "Texture & material"), ("imagery", "Imagery"), ("format", "Format"),
]
CAT_LABEL = dict(CATEGORIES)


def _id(slug, cat, value):
    return hashlib.sha1(f"{slug}|{cat}|{value}".encode()).hexdigest()[:10]


def _norm(s):
    return re.sub(r"[^a-z0-9#]+", " ", str(s).lower()).strip()


def _list(v):
    if not v:
        return []
    return [x for x in (v if isinstance(v, list) else [v]) if x and str(x).strip()]


def ratio_label(w, h):
    if not w or not h:
        return None
    named = [(1, 1), (4, 5), (3, 4), (2, 3), (5, 7), (1, 1.414), (9, 16), (16, 9), (3, 2), (4, 3), (1.414, 1)]
    r = w / h
    best = min(named, key=lambda t: abs(t[0] / t[1] - r))
    if abs(best[0] / best[1] - r) / r > .04:
        f = Fraction(w, h).limit_denominator(12)
        best = (f.numerator, f.denominator)
    name = {(1, 1.414): "ISO A-series portrait (1:√2)", (1.414, 1): "ISO A-series landscape (√2:1)"}.get(best)
    orient = "Square" if abs(r - 1) < .03 else "Portrait" if r < 1 else "Landscape"
    return orient, name or f"{best[0]}:{best[1]}"


def elements(r) -> list[dict]:
    """[{id, cat, kind, value, label, note}] for one flyer. `value` is what goes into a prompt."""
    slug = r["_slug"]
    v = r.get("visual") or r.get("remix_dna") or {}
    o = v.get("observed") or {}
    inf = v.get("inferred") or {}
    out, seen = [], set()

    def add(cat, kind, value, label=None, note=None):
        value = str(value).strip().rstrip(".")
        key = (cat, _norm(value))
        if not value or key in seen:
            return
        seen.add(key)
        out.append({"id": _id(slug, cat, value), "cat": cat, "kind": kind, "value": value,
                    "label": label or value, **({"note": note} if note else {})})

    pal = [p for p in (r.get("palette") or []) if p.get("hex")]
    if pal:
        add("color", "palette", ", ".join(p["hex"].upper() for p in pal[:6]), "Full palette",
            " · ".join(f'{round(p["share"] * 100)}%' for p in pal[:6]))
        for p in pal[:6]:
            add("color", "swatch", p["hex"].upper(), note=f'{round(p["share"] * 100)}% of the sheet')

    for t in _list(o.get("typography")):
        add("typography", "trait", t)
    for t in _list(o.get("type_traits")):
        add("typography", "trait", t)

    if o.get("composition"):
        add("composition", "layout", o["composition"], note="layout")
    for t in _list(o.get("composition_traits")):
        add("composition", "trait", t)
    if o.get("hierarchy"):
        add("composition", "hierarchy", o["hierarchy"], note="information hierarchy")
    if o.get("density"):
        add("composition", "density", f'{o["density"]} visual density')

    for a in r.get("_aesthetics") or []:
        add("aesthetic", "family", a, note="style family")
    for m in _list(inf.get("movements")):
        add("aesthetic", "influence", m, note="influence · interpretation")
    for m in _list(o.get("mood")):
        add("aesthetic", "mood", m, note="mood")
    if v.get("era_look") and not re.fullmatch(r"\d{4}.*", str(v["era_look"])):
        add("aesthetic", "era", f'reads as {v["era_look"]}', note="era look · interpretation")

    for t in _list(o.get("texture")):
        add("texture", "texture", t)
    for t in _list(o.get("technique")):
        add("texture", "technique", t, note="technique")

    for t in _list(o.get("imagery")):
        add("imagery", "treatment", t)
    for t in _list(o.get("motifs")):
        add("imagery", "motif", t, note="motif")

    ro = ratio_label(r.get("width"), r.get("height"))
    if ro:
        add("format", "orientation", f"{ro[0].lower()} sheet, {ro[1]}", f"{ro[0]} · {ro[1]}", "measured from the scan")
    for t in _list(o.get("format")):
        add("format", "trait", t)
    return out


# ------------------------------------------------------------------ similarity
def _words(xs):
    stop = {"and", "the", "with", "of", "a", "on", "in", "for", "to", "or", "at", "very", "small", "large"}
    return {w for x in xs for w in _norm(x).split() if len(w) > 2 and w not in stop}


def _feat(r):
    v = r.get("visual") or r.get("remix_dna") or {}
    o = v.get("observed") or {}
    return {
        "aes": set(r.get("_aesthetics") or []), "cat": r.get("_cat"), "era": r.get("_era"),
        "col": set(r.get("_colours") or []),
        "type": _words(_list(o.get("typography"))),
        "tex": _words(_list(o.get("texture")) + _list(o.get("technique"))),
        "comp": _words([o.get("composition") or ""] + _list(o.get("composition_traits"))) | ({o["density"]} if o.get("density") else set()),
    }


def _j(a, b):
    return len(a & b) / len(a | b) if a and b else 0.0


def related(recs, n=10) -> dict[str, list[str]]:
    feats = {r["_slug"]: _feat(r) for r in recs}
    out = {}
    for r in recs:
        f = feats[r["_slug"]]
        scored = []
        for x in recs:
            if x is r:
                continue
            g = feats[x["_slug"]]
            s = (3 * _j(f["aes"], g["aes"]) + 1.6 * _j(f["col"], g["col"]) + 1.4 * _j(f["type"], g["type"])
                 + 1.2 * _j(f["tex"], g["tex"]) + .8 * _j(f["comp"], g["comp"])
                 + (1.0 if f["cat"] and f["cat"] == g["cat"] else 0) + (.4 if f["era"] == g["era"] else 0))
            scored.append((s, x["_slug"]))
        scored.sort(key=lambda t: (-t[0], t[1]))
        out[r["_slug"]] = [s for _, s in scored[:n]]
    return out
