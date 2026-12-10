"""Stage 5: build the public /flyers archive (static, crawlable, no backend).

    .venv/bin/python build.py            # PUBLISH build -> ../flyers/  (only records that pass BOTH gates)
    .venv/bin/python build.py --preview  # PREVIEW build -> work/preview/flyers/ (rights-documented candidates
                                         #   not yet human-approved; noindex + banner; never committed)

Publish gates (common.is_publishable): curation == approved AND rights_verified
AND rights in PUBLISHABLE_RIGHTS. The preview build exists only so the design can
be reviewed before any approvals; it is written outside the deployable tree.
"""
from __future__ import annotations
import re

import argparse
import colorsys
import html
import json
import shutil
from datetime import date
from pathlib import Path

from PIL import Image

from dna import CATEGORIES, elements, related
from taxonomy import AESTHETICS, ERA_LABEL, ERAS, EVENT_ORDER, classify, short_title
from common import (PUBLISHABLE_RIGHTS, REPO, RIGHTS_LABELS, ROOT, WORK, is_publishable, publication_basis,
                    load_manifest, slugify)

SITE = ROOT / "site"
BASE = "https://kanpai.events"
FORM = "https://formspree.io/f/xppzqvgv"
TPL = json.loads((SITE / "templates.json").read_text())
e = lambda s: html.escape(str(s if s is not None else ""), quote=True)

AESTHETIC_ORDER = None  # vocabulary comes from tags (visual.aesthetics)


# ------------------------------------------------------------------ derived fields
def colour_family(hx: str) -> str:
    r, g, b = (int(hx[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    if l > 0.88:
        return "white"
    if l < 0.13:
        return "black"
    if s < 0.16:
        return "grey"
    if l > 0.72 and 0.05 < h < 0.17 and s < 0.6:
        return "cream"
    d = h * 360
    if 15 <= d < 45 and l < 0.45:
        return "brown"
    for lim, name in ((15, "red"), (45, "orange"), (68, "yellow"), (160, "green"), (195, "teal"),
                      (255, "blue"), (290, "purple"), (335, "pink"), (361, "red")):
        if d < lim:
            return name
    return "red"


def colour_families(palette) -> list[str]:
    fams = []
    for p in palette or []:
        if p["share"] < 0.06:
            continue
        f = colour_family(p["hex"])
        if f not in fams:
            fams.append(f)
    return fams


def era(rec) -> str | None:
    y = rec.get("year")
    if isinstance(y, int) and 1800 <= y <= 2100:
        return f"{y // 10 * 10}s"
    return None


def joinl(v, n=4):
    if isinstance(v, list):
        return ", ".join(str(x) for x in v[:n])
    return v or ""


def prompt_fields(r) -> dict:
    v = r.get("visual") or {}
    o = v.get("observed") or {}
    pal = ", ".join(p["hex"] for p in (r.get("palette") or [])[:5])
    rc = r.get("_recipe") or {}
    note = (r.get("triage") or {}).get("note") or ""
    note = note.split(":", 1)[1].strip() if ":" in note else note
    return {
        "direction": r.get("brief_core") or v.get("distinctive") or (f"a {', '.join(r.get('_aesthetics') or [])} flyer: {note}" if note else ""),
        "typography": joinl(o.get("typography")) or rc.get("typography", ""),
        "palette": pal,
        "texture": joinl((o.get("texture") or []) + (o.get("technique") or [])) or rc.get("texture", ""),
        "mood": joinl(o.get("mood")) or rc.get("mood", ""),
        "layout": f"{o.get('density') or 'balanced'} density; {o.get('hierarchy') or 'one dominant headline, details grouped and easy to scan'}".strip("; "),
    }


def flyer_prompt(r) -> str:
    f = prompt_fields(r)
    return TPL["image_prompt"].format(
        format=TPL["formats"]["ig_post"]["spec"], event="[your event: type, name, city]",
        text=TPL["default_text"], guardrail=TPL["guardrail"], **f)


def attribution(r) -> str:
    """Human-readable credit. CC BY / BY-SA require author, title, source, licence, changes."""
    who = r.get("designer") or "Designer unknown"
    parts = [f"“{r.get('title') or 'Untitled'}”", who]
    if r.get("year"):
        parts.append(str(r["year"]))
    lic = RIGHTS_LABELS.get(r["rights"], r["rights"])
    parts.append(f"via {r['source']}")
    parts.append("linked reference" if r.get("_ref") else "shown for editorial commentary, not licensed" if r.get("_basis") == "editorial" else lic)
    s = " · ".join(parts)
    if r["rights"] in ("cc-by", "cc-by-sa"):
        s += " · Resized and re-encoded for the web."
    return s


ORG_HINT = re.compile(r"(?i)project|\(|diputaci|coleccionista|editor|museum|library|society")


def tidy_credit(s):
    """Source name strings ('burroughs, leslie bryan, federal theatre project (u.s.)') -> 'Leslie Bryan Burroughs, Federal Theatre Project (U.S.)'.
    Reformats only; never adds names."""
    if not s:
        return None
    s = re.sub(r"\s*\((author|autor|autorin|auteur)\)", "", s).strip()
    if re.fullmatch(r"(?i)unidentified|unknown|anonymous", s):
        return None
    if not s.islower() and s.count(",") == 1 and "(" not in s:  # 'Ivask, Anu'
        last, first = [x.strip() for x in s.split(",")]
        return f"{first} {last}"
    if not s.islower():
        return s
    parts = [p.strip() for p in s.split(",")]
    out, i = [], 0
    while i < len(parts):
        p = parts[i]
        if ORG_HINT.search(p) or i + 1 >= len(parts) or ORG_HINT.search(parts[i + 1]):
            out.append(p); i += 1
        else:
            out.append(f"{parts[i+1]} {p}"); i += 2
    def cap(w):
        if re.fullmatch(r"\(?(u\.s\.|n\.y\.)\)?", w):
            return w.upper()
        return re.sub(r"^(\(?)(\w)", lambda m: m.group(1) + m.group(2).upper(), w)
    return ", ".join(" ".join(cap(w) for w in x.split()) for x in out)


# ------------------------------------------------------------------ selection
def _tag_overlay() -> dict:
    """Triage written to tags/ but not yet imported (e.g. while ingest holds the manifest)."""
    tri = {}
    for f in sorted((ROOT / "tags").glob("triage-*.json")):
        for k, t in json.loads(f.read_text()).items():
            tri[k] = {"is_flyer": t.get("is_flyer"), "quality": int(t.get("quality", 0)), "note": t.get("note"),
                      "pass": bool(t.get("is_flyer")) and int(t.get("quality", 0)) >= 3}
    return tri


def gallery_ok(r) -> bool:
    """Preview curation: modern references lead; the older archive is trimmed hard."""
    t = r.get("triage") or {}
    q = t.get("quality", 0)
    if r.get("private_review"):
        return bool(t.get("is_flyer")) and q >= 4
    if not r.get("visual"):
        return False
    y = r.get("year") or 0
    if y and y < 1960:  # keep only the very best pre-1960 work, and drop the 1890s French posters
        return q >= 5 and "france" not in (r.get("country") or "").lower()
    return q >= 4


def select(m, preview: bool, approved_only: bool = False, assume_editorial: bool = False):
    out = []
    tri = _tag_overlay() if preview else {}
    for r in m["records"].values():
        if r.get("duplicate_of") or r.get("stage") not in ("collected", "tagged"):
            continue
        if preview:
            if r.get("curation") == "rejected" or (r["rights"] not in PUBLISHABLE_RIGHTS and not r.get("private_review")):
                continue
            if not r.get("triage") and r["id"] in tri:
                r["triage"] = tri[r["id"]]
            if approved_only and r.get("curation") != "approved":
                continue
            if not approved_only and not gallery_ok(r):
                continue
        else:
            if assume_editorial and r.get("curation") == "approved" and not publication_basis(r):
                # local what-if preview only: simulate the founder decision in memory, never saved
                r["publication"] = {"basis": "editorial", "decided_by": "founder", "decided_at": "PREVIEW"}
            if not publication_basis(r) and not (r.get("curation") == "approved" and r.get("source_url")):
                continue
        r["_basis"] = "licence" if preview else publication_basis(r)
        r["_ref"] = (not preview) and r["_basis"] is None
        out.append(r)
    for r in out:
        c = classify(r)
        r["_aesthetics"], r["_cat"], r["_recipe"] = c["aesthetics"], c["event"], c["recipe"]
        r["_era"], r["_era_inferred"] = ERA_LABEL[c["era"]], c["era_inferred"]
        r["title"] = short_title(r)
        r["designer"] = tidy_credit(r.get("designer"))
        if r.get("year"):  # source metadata is the authority on dates
            r["title"] = re.sub(r"^(1[89]\d\d|20\d\d)(?=\s)", str(r["year"]), r["title"])
    era_rank = {ERA_LABEL[x]: i for i, x in enumerate(ERAS)}
    out.sort(key=lambda r: (r["_ref"] and not preview, era_rank[r["_era"]] > 1, -(r.get("triage") or {}).get("quality", 0),
                            not r.get("private_review"), r["id"]))
    used = set()
    for i, r in enumerate(out, 1):
        s = slugify(r.get("title") or "flyer", 48) or "flyer"
        base = s
        k = 2
        while s in used:
            s = f"{base}-{k}"
            k += 1
        used.add(s)
        r["_slug"], r["_no"] = s, i
        r["_colours"] = colour_families(r.get("palette"))
        r["_prompt"] = flyer_prompt(r)
        r["_alt"] = r.get("alt_text_human") or r.get("alt_text") or r.get("title") or "Flyer"
    return out


# ------------------------------------------------------------------ html shell
def head(title, desc, canonical, og_img=None, noindex=False, depth=1, jsonld=None):
    up = "../" * depth
    tags = [
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">',
        f"<title>{e(title)}</title>",
        f'<meta name="description" content="{e(desc)}">',
        '<meta name="theme-color" content="#FAF9F6">',
        f'<link rel="canonical" href="{e(canonical)}">',
        '<meta property="og:site_name" content="Kanpai">',
        '<meta property="og:type" content="website">',
        f'<meta property="og:url" content="{e(canonical)}">',
        f'<meta property="og:title" content="{e(title)}">',
        f'<meta property="og:description" content="{e(desc)}">',
        f'<meta property="og:image" content="{e(og_img or BASE + "/og-image.png?v=2")}">',
        '<meta name="twitter:card" content="summary_large_image">',
        '<meta name="twitter:site" content="@kanpaievents">',
        '<link rel="icon" href="/favicon.ico" sizes="32x32">',
        '<link rel="icon" href="/favicon.svg" type="image/svg+xml">',
        '<link rel="apple-touch-icon" href="/apple-touch-icon.png">',
        f'<link rel="stylesheet" href="{up}css/kanpai.css">',
        f'<link rel="stylesheet" href="{up}flyers/flyers.css">',
    ]
    if noindex:
        tags.append('<meta name="robots" content="noindex,nofollow">')
    if jsonld:
        tags.append('<script type="application/ld+json">' + json.dumps(jsonld, ensure_ascii=False).replace("</", "<\\/") + "</script>")
    return "<head>\n" + "\n".join(tags) + "\n</head>"


def nav(depth=1):
    up = "../" * depth
    return f"""<header class="fa-nav">
  <a class="fa-logo" href="/" aria-label="Kanpai home"><img src="{up}brand/v2/kanpai-lockup-horizontal.svg" alt="Kanpai" width="118" height="26"></a>
  <a class="fa-mark" href="{up}flyers/">Flyer Archive</a>
  <nav aria-label="Archive">
    <a href="{up}flyers/studio/" data-track="builder_start" data-track-where="nav">Remix Studio</a>
    <a href="{up}flyers/#submit">Submit a flyer</a>
    <a href="/host/" data-track="host_click" data-track-where="nav">Host with Kanpai</a>
  </nav>
</header>"""


def preview_banner(preview):
    if not preview:
        return ""
    return ('<div class="fa-preview" role="note">Local preview · these candidates are rights-documented '
            'or private references (Are.na, your own saves) with <b>unknown rights</b>, none curator-approved or rights-verified. '
            'Nothing here is published.</div>')


def footer(depth=1):
    up = "../" * depth
    return f"""<footer class="fa-foot">
  <p>The Flyer Archive is a free, ungated collection of human-made graphics for gatherings, kept by <a href="/">Kanpai</a>. Images marked with a licence are public domain, openly licensed or shown with the creator's permission. Images marked <b>editorial</b> are not licensed to us: we show them at web size to comment on and credit their design, and take them down on request. We never host originals. Other entries are <b>linked references</b>: our own notes, colour analysis and prompts, with the artwork left at its original source. All works remain the property of their creators. <a href="{up}flyers/#submit">Submit a flyer, or request a credit correction or removal</a>.</p>
  <p class="fa-foot-l"><a href="/">kanpai.events</a> · <a href="/host/" data-track="host_click" data-track-where="footer">Host with Kanpai</a> · <a href="https://www.instagram.com/kanpaievents/" rel="noopener" target="_blank">Instagram</a></p>
</footer>"""


def img_tag(r, up, eager=False, sizes="(max-width: 600px) 50vw, (max-width: 1100px) 33vw, 22vw"):
    w, h = r.get("width") or 3, r.get("height") or 4
    ratio_h = round(480 * h / w)
    return (f'<img src="{up}flyers/img/{r["_slug"]}-480.webp" '
            f'srcset="{up}flyers/img/{r["_slug"]}-480.webp 480w, {up}flyers/img/{r["_slug"]}-1200.webp 1200w" '
            f'sizes="{sizes}" width="480" height="{ratio_h}" alt="{e(r["_alt"])}" '
            f'{"fetchpriority=high" if eager else "loading=lazy"} decoding="async">')


def ref_tile(r, big=False):
    """Colour-field made from the extracted palette: the artwork itself is not hosted."""
    pal = [p for p in (r.get("palette") or []) if p.get("hex")] or [{"hex": "#DDD", "share": 1}]
    tot = sum(p.get("share") or 0 for p in pal) or 1
    stops, at = [], 0.0
    for p in pal:
        nxt = at + 100 * (p.get("share") or 0) / tot
        stops.append(f'{p["hex"]} {at:.1f}% {nxt:.1f}%')
        at = nxt
    grad = "linear-gradient(180deg," + ",".join(stops) + ")"
    h = pal[0]["hex"].lstrip("#")
    lum = sum(w * int(h[i:i + 2], 16) / 255 for w, i in ((.299, 0), (.587, 2), (.114, 4))) if len(h) == 6 else 0
    light = " fa-ref-light" if lum > .62 else ""
    return (f'<span class="fa-ref{" fa-ref-big" if big else ""}{light}" style="background:{grad}" role="img" '
            f'aria-label="Colour palette of {e(r.get("title") or "this flyer")}; artwork shown at source">'
            f'<b>{e(r.get("title") or "Untitled")}</b><i>Reference · view at source ↗</i></span>')


def art(r, up, **kw):
    return ref_tile(r, kw.pop("big", False)) if r.get("_ref") else img_tag(r, up, **{k: v for k, v in kw.items() if k != "big"})


def meta_line(r):
    bits = [f"No. {r['_no']:03d}"]
    bits.append(str(r["year"]) if r.get("year") else r["_era"].split(" (")[0])
    if r.get("country"):
        bits.append(r["country"])
    if r["_cat"]:
        bits.append(r["_cat"])
    return " · ".join(e(b) for b in bits)


# ------------------------------------------------------------------ pages
def how_it_works(recs):
    """Compact 01/02/03 explainer illustrated with real archive artwork and a real palette."""
    demo = [r for r in recs if not r.get("_ref")][:3]
    if len(demo) < 3:
        return ""
    thumbs = "".join(f'<span class="fa-hw-th" style="--i:{i}">{art(r, "../", sizes="64px")}</span>' for i, r in enumerate(demo))
    pal = (demo[0].get("palette") or [])[:4]
    dots = "".join(f'<i style="background:{e(c["hex"])}"></i>' for c in pal)
    return f"""<ol class="fa-how" aria-label="How it works">
    <li><span class="fa-hw-vis fa-hw-stack" aria-hidden="true">{thumbs}</span><span class="fa-hw-n">01</span><b>Discover</b><span>Browse real graphic design.</span></li>
    <li><span class="fa-hw-vis fa-hw-pick" aria-hidden="true"><span class="fa-hw-dots">{dots}</span><span class="fa-hw-chip">Aa <em>type</em></span><span class="fa-hw-plus">+</span></span><span class="fa-hw-n">02</span><b>Collect</b><span>Save the individual design elements you love.</span></li>
    <li><span class="fa-hw-vis fa-hw-doc" aria-hidden="true"><i></i><i></i><i></i><i></i></span><span class="fa-hw-n">03</span><b>Create</b><span>Build a custom prompt for your event.</span></li>
  </ol>"""


def card(r, i):
    data = {
        "slug": r["_slug"], "cat": r["_cat"] or "", "era": r["_era"] or "undated",
        "aes": "|".join(r["_aesthetics"]), "col": "|".join(r["_colours"]),
        "q": " ".join(str(x) for x in [r.get("title"), r.get("designer"), r.get("country"), r.get("year"),
                                        r["_cat"], " ".join(r["_aesthetics"]),
                                        joinl(((r.get("visual") or {}).get("observed") or {}).get("motifs"), 8)] if x).lower(),
    }
    attrs = " ".join(f'data-{k}="{e(v)}"' for k, v in data.items())
    return f"""<article class="fa-card" {attrs}>
  <a class="fa-img" href="{e(r['_slug'])}/" style="--ar:{r.get('width') or 3}/{r.get('height') or 4};--c:{e((r.get('palette') or [{'hex':'#EEE'}])[0]['hex'])}">{art(r, '../', eager=i < 6)}</a>
  <div class="fa-cap">
    <p class="fa-meta">{meta_line(r)}</p>
    <h3><a href="{e(r['_slug'])}/">{e(r.get('title') or 'Untitled')}</a></h3>
  </div>
</article>"""


def options(values, label):
    return f'<option value="">{e(label)}</option>' + "".join(
        f'<option value="{e(v)}">{e(v)} ({n})</option>' for v, n in values)


def counts(recs, key):
    c = {}
    for r in recs:
        vals = r[key] if isinstance(r[key], list) else [r[key]]
        for v in vals:
            if v:
                c[v] = c.get(v, 0) + 1
    return sorted(c.items(), key=lambda t: (-t[1], t[0]))


def index_page(recs, preview, n_refs=0):
    sources = sorted({r["source"] for r in recs})
    era_rank = {ERA_LABEL[x]: i for i, x in enumerate(ERAS)}
    eras = sorted(counts(recs, "_era"), key=lambda t: era_rank.get(t[0], 9))
    ev_rank = {x: i for i, x in enumerate(EVENT_ORDER)}
    events = sorted(counts(recs, "_cat"), key=lambda t: ev_rank.get(t[0], 9))
    aes_rank = {x: i for i, x in enumerate(AESTHETICS)}
    aes = sorted(counts(recs, "_aesthetics"), key=lambda t: aes_rank.get(t[0], 9))
    colour_chips = "".join(
        f'<button type="button" class="fa-sw" data-colour="{c}" aria-pressed="false" title="{c}"><i class="c-{c}"></i><span>{c}</span></button>'
        for c, _ in counts(recs, "_colours"))
    desc = "A free archive of human-made flyers for parties, raves, dinners, salons and gatherings, with visual DNA, colour palettes and creative prompts to make something new."
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": "Flyer Archive · Kanpai",
          "url": f"{BASE}/flyers/", "description": desc,
          "isPartOf": {"@type": "WebSite", "name": "Kanpai", "url": BASE + "/"},
          "mainEntity": {"@type": "ItemList", "numberOfItems": len(recs),
                         "itemListElement": [{"@type": "ListItem", "position": r["_no"],
                                              "url": f"{BASE}/flyers/{r['_slug']}/"} for r in recs[:100]]}}
    grid = "\n".join(card(r, i) for i, r in enumerate(recs)) if recs else \
        '<p class="fa-empty">The first works are being reviewed. Check back soon, or <a href="#submit">submit a flyer</a>.</p>'
    fmt_opts = "".join(f'<option value="{k}">{e(v["label"])}</option>' for k, v in TPL["formats"].items())
    sel = lambda name, vals: "".join(f'<option>{e(v)}</option>' for v in vals)
    return f"""<!doctype html>
<html lang="en">
{head("Flyer Archive · Kanpai", desc, BASE + "/flyers/", noindex=preview, jsonld=ld)}
<body class="fa">
{preview_banner(preview)}
{nav()}
<main id="main">
<section class="fa-hero fa-hero2">
  <div class="fa-hero-copy">
  <h1><span class="fa-h-big">Flyer Archive</span><span class="fa-h-sub">Good design starts with <em>good taste.</em></span></h1>
  <p class="fa-lede">Explore real human-designed flyers. Collect the colours, typography and textures you love. Turn them into a custom creative prompt for your next event.</p>
  <p class="fa-hero-cta"><a class="btn primary" href="#fa-grid" data-track="explore_click">Explore flyers <span aria-hidden="true">↓</span></a> <a class="btn outline" href="studio/" data-track="builder_start" data-track-where="hero">Build my flyer <span aria-hidden="true">→</span></a></p>
  <p class="fa-count">{f'{len(recs)} works · private local preview · from {e(", ".join(sources))}' if recs and preview else f'{len(recs)} works · from {e(", ".join(sources))} · updated {date.today():%b %Y}' if recs else f'Opening soon · first works in review · {date.today():%b %Y}'}{f' · <a href="references/">{n_refs} linked references →</a>' if n_refs else ''}</p>
  </div>
  {how_it_works(recs)}
</section>

<section class="fa-tools" aria-label="Search and filter">
  <label class="fa-search"><span class="vh">Search the archive</span><input id="fa-q" type="search" placeholder="Search: chrome, supper club, riso, jazz…" autocomplete="off"></label>
  <div class="fa-selects">
    <label><span class="vh">Aesthetic</span><select id="fa-aes">{options(aes, "Any aesthetic")}</select></label>
    <label><span class="vh">Event type</span><select id="fa-cat">{options(events, "Any event")}</select></label>
    <label><span class="vh">Era</span><select id="fa-era">{options(eras, "Any era")}</select></label>
    <button type="button" class="fa-reset" id="fa-reset">Reset</button>
    <button type="button" class="fa-reset fa-surprise">Surprise me</button>
  </div>
  <div class="fa-colours" role="group" aria-label="Filter by colour">{colour_chips}</div>
  <p class="fa-status" id="fa-status" aria-live="polite"></p>
</section>

<section class="fa-grid" id="fa-grid" aria-label="Flyers">
{grid}
</section>

<section class="fa-builder" id="builder" aria-labelledby="b-h">
  <div class="fa-b-head">
    <h2 id="b-h">Remix Studio</h2>
    <p>Open any flyer and collect single traits with <b>+</b>: two colours from one, the type from another, a texture from a third. The Studio turns your collection and your event details into an original brief and a ChatGPT Images prompt for every platform you post on. Free, no sign-up, nothing leaves your browser.</p>
    <p class="fa-b-cta"><a class="btn primary" href="studio/" data-track="builder_start" data-track-where="index">Build my flyer →</a> <button type="button" class="btn outline fa-surprise">Surprise me</button></p>
  </div>
</section>

<section class="fa-forms" id="submit">
  <div class="fa-form-card">
    <h2>Submit a flyer</h2>
    <p>Designed something for a party, dinner, salon or night out? Send it in. We only publish work with the designer's permission, and we always credit you.</p>
    <form class="fa-form" data-form="flyer_submission">
      <input type="hidden" name="source" value="flyer-archive"><input type="hidden" name="type" value="flyer_submission">
      <label>Your name<input name="name" required autocomplete="name"></label>
      <label>Email<input name="email" type="email" required autocomplete="email"></label>
      <label>Link to the flyer (Instagram, Drive, portfolio)<input name="flyer_link" type="url" required placeholder="https://"></label>
      <label>Designer / studio and event<input name="designer_event" placeholder="Designer, event name, city, year"></label>
      <label class="chk"><input type="checkbox" name="rights_confirm" required> I made this flyer or have the designer's permission to submit it.</label>
      <label class="chk"><input type="checkbox" name="removal_request"> This is a removal or correction request.</label>
      <button class="btn primary" type="submit">Send</button>
      <p class="fa-form-msg" role="status"></p>
    </form>
  </div>
  <div class="fa-form-card fa-news" id="news">
    <h2>New drops</h2>
    <p>A short note when new flyers and prompt packs land. No spam.</p>
    <form class="fa-form" data-form="newsletter_signup">
      <input type="hidden" name="source" value="flyer-archive"><input type="hidden" name="type" value="newsletter">
      <label>Email<input name="email" type="email" required autocomplete="email"></label>
      <button class="btn outline" type="submit">Subscribe</button>
      <p class="fa-form-msg" role="status"></p>
    </form>
    <a class="fa-host" href="/host/" data-track="host_click" data-track-where="archive">Hosting something? Kanpai connects gatherings with sponsors →</a>
  </div>
</section>
</main>
{footer()}
<script>window.KANPAI_FORM={json.dumps(FORM)};</script>
<script src="flyers.js" defer></script>
</body>
</html>
"""


def dl(rows):
    return "<dl>" + "".join(f"<dt>{e(k)}</dt><dd>{v}</dd>" for k, v in rows if v) + "</dl>"


def ref_caption(r):
    if not r.get("_ref"):
        return ""
    orig = (r.get("rights_evidence") or {}).get("original_source")
    links = [f'<a href="{e(r["source_url"])}" rel="noopener" target="_blank">{e(r["source"])} ↗</a>']
    if orig:
        links.append(f'<a href="{e(orig)}" rel="noopener" target="_blank">original upload ↗</a>')
    return ('<br>The artwork is not hosted on Kanpai. See it at ' + " · ".join(links) +
            '. Colours above are our analysis of the original.')


def tag_link(kind, value, label=None, up="../", swatch=None):
    """Discovery link: opens the gallery filtered to this value (distinct from the + that adds to a brief)."""
    from urllib.parse import quote
    return (f'<a class="fa-tag" href="{up}?{kind}={e(quote(str(value)))}" data-track="tag_click" data-track-where="{kind}">'
            f'{f"<i class=c-{swatch}></i>" if swatch else ""}{e(label or value)}</a>')


ADD_VERB = {"color": "Add colour", "typography": "Add type", "composition": "Add layout", "aesthetic": "Add style",
            "texture": "Add texture", "imagery": "Add imagery", "format": "Add format"}


def dna_block(r, els):
    groups = []
    for cat, label in CATEGORIES:
        rows = [x for x in els if x["cat"] == cat]
        if not rows:
            continue
        items = []
        for x in rows:
            verb = "Add palette" if x["kind"] == "palette" else "Add" if x["kind"] == "swatch" else ADD_VERB.get(cat, "Add")
            add = (f'<button type="button" class="fa-add" data-el="{x["id"]}" aria-pressed="false" '
                   f'aria-label="{e(verb)}: {e(x["label"])} to your flyer brief"><i aria-hidden="true">+</i><span class="fa-add-t">{e(verb)}</span><span class="fa-add-d" aria-hidden="true">Added</span></button>')
            if x["kind"] == "swatch":
                items.append(f'<li class="fa-el fa-el-sw" style="--sw:{e(x["value"])}"><i class="fa-chip" aria-hidden="true"></i>'
                             f'<button type="button" class="fa-hex" data-copy="{e(x["value"])}" aria-label="Copy {e(x["value"])}">{e(x["value"])}</button>'
                             f'<small>{e(x.get("note", ""))}</small>{add}</li>')
            elif x["kind"] == "palette":
                strip = "".join(f'<i style="background:{h.strip()}"></i>' for h in x["value"].split(","))
                items.append(f'<li class="fa-el fa-el-pal"><span class="fa-strip" aria-hidden="true">{strip}</span>'
                             f'<span class="fa-el-v">Whole palette</span>{add}</li>')
            else:
                items.append(f'<li class="fa-el"><span class="fa-el-v">{e(x["label"])}</span>'
                             + (f"<small>{e(x['note'])}</small>" if x.get("note") else "") + f'{add}</li>')
        groups.append(f'<section class="fa-dna-g" data-cat="{cat}"><h3>{e(label)}</h3><ul class="fa-els fa-els-{cat}">{"".join(items)}</ul></section>')
    return "".join(groups)


def detail_page(r, recs, preview, rel_slugs=()):
    v = r.get("visual") or r.get("remix_dna") or {}
    o = v.get("observed") or {}
    url = f"{BASE}/flyers/{r['_slug']}/"
    title = r.get("title") or "Untitled flyer"
    desc = (v.get("distinctive") or r["_alt"])[:155]
    lic_url = r.get("license_url")
    lic = RIGHTS_LABELS.get(r["rights"], r["rights"])
    ld = {
        "@context": "https://schema.org", "@type": "CreativeWork", "name": title, "url": url,
        "artform": "Poster", "description": desc, "genre": r["_cat"],
        "creator": {"@type": "Person", "name": r["designer"]} if r.get("designer") else None,
        "dateCreated": str(r["year"]) if r.get("year") else None,
        "locationCreated": r.get("country"),
        "isBasedOn": r.get("source_url"),
        "license": lic_url,
        "image": {"@type": "ImageObject", "contentUrl": f"{BASE}/flyers/img/{r['_slug']}-1200.webp",
                  "license": lic_url, "acquireLicensePage": r.get("source_url"),
                  "creditText": attribution(r), "creator": {"@type": "Person", "name": r.get("designer") or "Unknown"},
                  "copyrightNotice": lic},
        "isPartOf": {"@type": "CollectionPage", "name": "Flyer Archive · Kanpai", "url": BASE + "/flyers/"},
    }
    if r.get("_ref"):
        ld.pop("image", None)
        ld.pop("license", None)
    if r.get("_basis") == "editorial":  # no licence claim in structured data
        ld.pop("license", None)
        if isinstance(ld.get("image"), dict):
            for k in ("license", "acquireLicensePage"):
                ld["image"].pop(k, None)
    ld = {k: val for k, val in ld.items() if val}
    i = recs.index(r)
    prev_r, next_r = recs[i - 1] if i > 0 else None, recs[i + 1] if i + 1 < len(recs) else None
    by_slug = {x["_slug"]: x for x in recs}
    rel = [by_slug[s] for s in rel_slugs if s in by_slug][:10]
    els = r["_els"]
    place = ", ".join(x for x in [r.get("city"), r.get("country")] if x)
    tags = []
    if r["_cat"]:
        tags.append(tag_link("cat", r["_cat"]))
    tags += [tag_link("aes", a) for a in r["_aesthetics"]]
    tags.append(tag_link("era", r["_era"], r["_era"].split(" (")[0]))
    tags += [tag_link("colour", c, swatch=c) for c in r["_colours"]]
    fact = dl([
        ("Event", e(r.get("event_name"))),
        ("Designer", tag_link("q", r["designer"]) if r.get("designer") else "Not credited at source"),
        ("Date", e(r.get("year") or "Undated at source")),
        ("Place", e(place) or "Not recorded"),
        ("Source", f'<a href="{e(r["source_url"])}" rel="noopener" target="_blank">{e(r["source"])} ↗</a>'),
        ("Found via", f'<a href="{e((r.get("rights_evidence") or {}).get("original_source"))}" rel="noopener" target="_blank">original upload ↗</a>' if (r.get("rights_evidence") or {}).get("original_source") else ""),
        ("Rights", "Not licensed for republication here · linked reference only" if r.get("_ref") else
         f'Not licensed · shown for editorial commentary · © the creator · <a href="../#submit">request credit or removal</a>' if r.get("_basis") == "editorial" else f'<a href="{e(lic_url)}" rel="noopener license" target="_blank">{e(lic)}</a>' if lic_url and lic_url.startswith("http") else e(lic)),
        ("Credit", e(r.get("credit_line"))),
    ])
    why = v.get("why") or v.get("distinctive")
    page_data = {"slug": r["_slug"], "title": title, "no": r["_no"], "img": f"img/{r['_slug']}-480.webp",
                 "elements": els}
    w, h = r.get("width") or 3, r.get("height") or 4
    page_json = json.dumps(page_data, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!doctype html>
<html lang="en">
{head(f"{title} · Flyer Archive · Kanpai", desc, url, og_img=None if r.get("_ref") else f"{BASE}/flyers/img/{r['_slug']}-og.jpg", noindex=preview, depth=2, jsonld=ld)}
<body class="fa fa-detail-page">
{preview_banner(preview)}
{nav(2)}
<main id="main" class="fa-detail" data-slug="{e(r['_slug'])}">
  <figure class="fa-art" style="--ar:{w}/{h}">
    <button type="button" class="fa-zoom" aria-label="Zoom artwork: {e(title)}" data-full="../img/{e(r['_slug'])}-1200.webp" data-w="{w}" data-h="{h}">
      {img_tag(r, '../../', eager=True, sizes="(max-width: 900px) 100vw, 58vw")}
      <span class="fa-zoom-hint" aria-hidden="true">Zoom</span>
    </button>
    <figcaption>{e(attribution(r))}</figcaption>
  </figure>
  <article class="fa-info">
    <p class="fa-meta">{meta_line(r)}</p>
    <h1>{e(title)}</h1>
    <p class="fa-tags" aria-label="Browse similar flyers"><span class="fa-tags-l">Browse similar</span>{"".join(tags)}</p>
    {f'<section class="fa-why"><h2>Why it works</h2><p>{e(why)}</p></section>' if why else ""}
    <section class="fa-dna" aria-labelledby="dna-h">
      <div class="fa-dna-head"><h2 id="dna-h">Visual DNA</h2>
        <p><b>Collect what you love.</b> Press <span class="fa-plus-demo" aria-hidden="true">+ Add</span> on any single colour, type trait, layout or texture to save it to your flyer brief. Keep browsing: your picks follow you. The tags above only browse similar flyers.</p></div>
      {dna_block(r, els)}
      <p class="fa-note">Colours are measured from the scan. Typography, layout and texture notes are AI-assisted observations{" reviewed by a curator" if r.get("visual") and r.get("curation") == "approved" else " (not yet curator-reviewed)"}; influences are interpretation, not provenance. We describe letterforms rather than name fonts we can't verify.</p>
    </section>
    <section class="fa-record"><h2>Record</h2>{fact}</section>
    <div class="fa-actions">
      <button type="button" class="btn outline fa-share" data-url="{e(url)}" data-title="{e(title)}">Share</button>
      <button type="button" class="btn outline fa-surprise">Surprise me</button>
      <span class="fa-copied" role="status"></span>
    </div>
    <details class="fa-quick"><summary>Quick prompt from this flyer alone</summary>
      <textarea readonly rows="7" id="fa-one-prompt" aria-label="Creative prompt">{e(r['_prompt'])}</textarea>
      <div class="fa-out-actions"><button class="btn outline" type="button" data-copy-from="fa-one-prompt">Copy prompt</button></div>
    </details>
    <p class="fa-note"><a href="../#submit">Request a credit correction or removal</a></p>
    <nav class="fa-pn" aria-label="Previous and next flyer">
      {f'<a href="../{e(prev_r["_slug"])}/" rel="prev"><small>Previous</small>{e(prev_r.get("title") or "Previous")}</a>' if prev_r else "<span></span>"}
      {f'<a href="../{e(next_r["_slug"])}/" rel="next"><small>Next</small>{e(next_r.get("title") or "Next")}</a>' if next_r else "<span></span>"}
    </nav>
  </article>
  {('<section class="fa-related" aria-labelledby="rel-h"><h2 id="rel-h">Related by palette, type and texture</h2><div class="fa-rel">' + "".join(f'<a href="../{e(x["_slug"])}/" data-track="related_click" data-track-where="detail">{art(x, "../../", sizes="180px")}<span>{e(x.get("title") or "")}</span></a>' for x in rel) + "</div></section>") if rel else ""}
</main>
<dialog class="fa-lightbox" aria-label="Artwork zoom"><button type="button" class="fa-lb-close" aria-label="Close zoom">Close ×</button><div class="fa-lb-stage"><img alt="{e(r["_alt"])}"></div></dialog>
{footer(2)}
<script type="application/json" id="fa-page">{page_json}</script>
<script>window.KANPAI_FORM={json.dumps(FORM)};</script>
<script src="../flyers.js" defer></script>
</body>
</html>
"""


def studio_page(preview):
    desc = "Combine colours, type, layout and texture you collected from real human-made flyers into an original brief and ChatGPT Images prompt for every platform you post on."
    return f"""<!doctype html>
<html lang="en">
{head("Remix Studio · Flyer Archive · Kanpai", desc, BASE + "/flyers/studio/", noindex=preview, depth=2)}
<body class="fa fa-studio-page">
{preview_banner(preview)}
{nav(2)}
<main id="main" class="fa-studio">
  <header class="fa-st-head">
    <p class="fa-meta"><a href="../">← Flyer Archive</a></p>
    <h1><span class="fa-h-big">Remix Studio</span><span class="fa-h-sub">Collect what you love. <em>Make something of your own.</em></span></h1>
    <ol class="fa-steps" aria-label="Stages">
      <li><a href="#st-a"><b>A</b> Your inspiration</a></li><li><a href="#st-b"><b>B</b> Your event</a></li>
      <li><a href="#st-c"><b>C</b> Your formats</a></li><li><a href="#st-d"><b>D</b> Your prompt</a></li>
    </ol>
  </header>

  <section class="fa-st" id="st-a" aria-labelledby="st-a-h">
    <div class="fa-st-l"><b class="fa-st-n">A</b><h2 id="st-a-h">Your inspiration</h2>
      <p>Everything you collected, grouped by kind. Mark one <b>lead</b> per group, edit the wording, or remove what doesn't fit. Only what's here goes into your prompt.</p></div>
    <div class="fa-st-body" id="fa-insp" aria-live="polite"></div>
  </section>

  <section class="fa-st" id="st-b" aria-labelledby="st-b-h">
    <div class="fa-st-l"><b class="fa-st-n">B</b><h2 id="st-b-h">Your event</h2>
      <p>Fill in what you know. Blank fields stay blank: we never make up names, dates or places, and you can generate an exploratory brief before anything is final.</p></div>
    <form class="fa-st-body fa-evform" id="fa-ev" autocomplete="off">
      <label>Event name<input name="name" placeholder="e.g. Night Garden"></label>
      <label>Event type<input name="type" list="fa-evtypes" placeholder="e.g. supper club"></label>
      <datalist id="fa-evtypes">{"".join(f"<option>{e(t)}</option>" for t in TPL["event_types"])}</datalist>
      <label>Date and time<input name="when" placeholder="e.g. Sat 14 March · 9pm–late"></label>
      <label>Venue or location<input name="where" placeholder="e.g. The Greenhouse, Mission SF"></label>
      <label>RSVP link or call to action<input name="cta" placeholder="e.g. RSVP at partiful.com/e/…"></label>
      <label>Organiser<input name="org" placeholder="e.g. Kanpai Supper Club"></label>
      <label class="wide">Short description<textarea name="desc" rows="2" placeholder="Optional · what guests should know"></textarea></label>
      <label class="wide">Other text to set<input name="extra" placeholder="Optional · e.g. DJ line-up, dress code, 'free before 10'"></label>
      <label>Desired mood<input name="mood" list="fa-moods" placeholder="Optional · e.g. intimate"></label>
      <datalist id="fa-moods">{"".join(f"<option>{e(t)}</option>" for t in TPL["moods"])}</datalist>
      <label>Creative notes<input name="notes" placeholder="Optional · e.g. no photography, one illustration"></label>
    </form>
  </section>

  <section class="fa-st" id="st-c" aria-labelledby="st-c-h">
    <div class="fa-st-l"><b class="fa-st-n">C</b><h2 id="st-c-h">Your formats</h2>
      <p>Pick every place it will live. Each format is recomposed, not stretched. <i>Required</i> marks a fixed standard, <i>official</i> a ratio the platform itself recommends; the rest are recommended design presets.</p></div>
    <div class="fa-st-body">
      <div class="fa-kits" id="fa-kits"></div>
      <div class="fa-plats" id="fa-plats" role="group" aria-label="Platforms"></div>
      <fieldset class="fa-custom"><legend>Custom size</legend>
        <label>Width<input id="fa-cw" inputmode="decimal" placeholder="1200"></label><span aria-hidden="true">×</span>
        <label>Height<input id="fa-ch" inputmode="decimal" placeholder="1500"></label>
        <label>Unit<select id="fa-cu"><option>px</option><option>mm</option><option>in</option></select></label>
        <button type="button" class="btn outline" id="fa-cadd">Add custom size</button>
      </fieldset>
      <p class="fa-note">Platform sizes checked against platform help pages and current guides on <span id="fa-checked"></span>. <a href="../data/platforms.json">See sources</a>.</p>
    </div>
  </section>

  <section class="fa-st" id="st-d" aria-labelledby="st-d-h">
    <div class="fa-st-l"><b class="fa-st-n">D</b><h2 id="st-d-h">Your prompt</h2>
      <p>An art-directed brief for ChatGPT Images. Kanpai doesn't make the images: copy the prompt, paste it into ChatGPT, and ChatGPT generates the artwork. Built in your browser from your selections, with nothing sent anywhere.</p></div>
    <div class="fa-st-body">
      <div class="fa-gen-bar">
        <button type="button" class="btn primary" id="fa-gen">Generate my prompt</button>
        <span class="fa-gen-status" id="fa-gen-status" role="status"></span>
      </div>
      <div class="fa-result" id="fa-result" hidden>
        <div class="fa-res-actions">
          <button type="button" class="btn primary" id="fa-copy-all">Copy my prompt</button>
          <button type="button" class="btn outline" id="fa-copy-master">Copy master art direction</button>
          <button type="button" class="btn outline" id="fa-open-gpt">Open ChatGPT</button>
          <a class="btn outline" href="#st-a" id="fa-edit-brief">Edit my brief</a>
          <button type="button" class="btn outline" id="fa-download">Download .txt</button>
          <span class="fa-copied" id="fa-copied" role="status"></span>
        </div>
        <div class="fa-cta fa-cta2" id="fa-cta" hidden><div><b>Your flyer is the beginning.</b><p>Find sponsors for the gathering you're bringing to life.</p></div><a class="btn primary" href="/host/?for=event" data-track="host_click" data-track-where="studio_after_copy">Find event sponsorship</a></div>
        <h3>Master art direction</h3>
        <pre class="fa-pre" id="fa-master" tabindex="0"></pre>
        <div id="fa-per"></div>
        <details class="fa-guide" open><summary>How to make your flyers in ChatGPT</summary>
          <ol>
            <li>Copy your prompt, then open ChatGPT and paste it into a new chat. Image generation is built in: no extra setup.</li>
            <li>ChatGPT will make one format at a time. If it stops after the first, reply <i>“next format”</i>, or paste a single platform's prompt from the list above.</li>
            <li>Check every word against your event details. Image models still misspell: fix text with a follow-up message, or set the final type yourself.</li>
            <li>Resize the result to the exact pixel size listed for each platform (Preview, Canva or Photoshop) and keep text inside the safe areas.</li>
          </ol>
        </details>
      </div>
      <div class="fa-reset-row"><button type="button" class="fa-linkbtn" id="fa-reset-all">Reset and start again</button></div>
    </div>
  </section>

  <aside class="fa-st-more">
    <p>Keep exploring: <a href="../">browse the archive</a> · <button type="button" class="fa-linkbtn fa-surprise">surprise me</button> · <a href="../#submit">submit your own flyer</a> · <a href="../#news">get new drops by email</a></p>
  </aside>
</main>
{footer(2)}
<script>window.KANPAI_FORM={json.dumps(FORM)};</script>
<script src="../flyers.js" defer></script>
</body>
</html>
"""


def references_page(refs):
    groups = {}
    for r in refs:
        groups.setdefault(r["_cat"], []).append(r)
    rows = []
    for cat in EVENT_ORDER:
        rs = groups.get(cat)
        if not rs:
            continue
        rows.append(f'<h2>{e(cat)} <small>{len(rs)}</small></h2><ul class="fa-reflist">')
        for r in rs:
            note = (r.get("triage") or {}).get("note") or ""
            look = note.split(":", 1)[1].strip() if ":" in note else note
            orig = (r.get("rights_evidence") or {}).get("original_source")
            links = f'<a href="{e(r["source_url"])}" rel="noopener nofollow" target="_blank">{e(r["source"])} ↗</a>'
            if orig:
                links += f' · <a href="{e(orig)}" rel="noopener nofollow" target="_blank">original ↗</a>'
            rows.append(f'<li id="{e(r["_slug"])}"><b>{e(r.get("title") or "Untitled")}</b> <span class="fa-refmeta">{e(", ".join(r["_aesthetics"]))}</span>'
                        f'<p>{e(look)}</p><p class="fa-reflinks">{links}</p></li>')
        rows.append("</ul>")
    desc = "Flyers we admire whose artwork lives at its original source. Notes and links only."
    return f"""<!doctype html>
<html lang="en">
{head("Linked references · Flyer Archive · Kanpai", desc, BASE + "/flyers/references/", depth=2)}
<body class="fa">
{nav(2)}
<main id="main" class="fa-refs">
<p class="fa-meta"><a href="../">← Flyer Archive</a></p>
<h1>Linked references</h1>
<p class="fa-refintro">{len(refs)} flyers we admire whose rights we haven't cleared, so the artwork isn't shown here. Each entry has our notes on the look and links to see it where it was posted. Made one of these? <a href="../#submit">Tell us</a>: we'd love to show it properly, or remove it.</p>
{"".join(rows)}
</main>
{footer(2)}
</body>
</html>
"""


# ------------------------------------------------------------------ build
def og_image(src: Path, dst: Path):
    im = Image.open(src).convert("RGB")
    canvas = Image.new("RGB", (1200, 630), (250, 249, 246))
    im.thumbnail((1100, 570))
    canvas.paste(im, ((1200 - im.width) // 2, (630 - im.height) // 2))
    canvas.save(dst, "JPEG", quality=84, optimize=True)


def build(preview: bool, approved_only: bool = False, assume_editorial: bool = False):
    m = load_manifest()
    allrecs = select(m, preview, approved_only, assume_editorial)
    refs = [r for r in allrecs if r.get("_ref")]
    recs = [r for r in allrecs if not r.get("_ref")]
    for i, r in enumerate(recs, 1):
        r["_no"] = i
    out = (WORK / "preview" / "flyers") if preview else (WORK / "preview-editorial" / "flyers") if assume_editorial else (REPO / "flyers")
    if out.exists():
        for p in out.iterdir():
            if p.is_dir():
                shutil.rmtree(p)
            else:
                p.unlink()
    (out / "img").mkdir(parents=True, exist_ok=True)
    (out / "data").mkdir(exist_ok=True)
    shutil.copy(SITE / "flyers.css", out / "flyers.css")
    shutil.copy(SITE / "flyers.js", out / "flyers.js")
    shutil.copy(SITE / "templates.json", out / "data" / "templates.json")
    shutil.copy(SITE / "platforms.json", out / "data" / "platforms.json")
    for r in recs:
        r["_els"] = elements(r)
    rel = related(recs)
    missing = []
    for r in recs:
        for w in (480, 1200):
            src = WORK / "img" / f"{r['id']}-{w}.webp"
            if src.exists():
                shutil.copy(src, out / "img" / f"{r['_slug']}-{w}.webp")
            else:
                missing.append(str(src))
        src = WORK / "img" / f"{r['id']}-1200.webp"
        if src.exists():
            og_image(src, out / "img" / f"{r['_slug']}-og.jpg")
        d = out / r["_slug"]
        d.mkdir(exist_ok=True)
        (d / "index.html").write_text(detail_page(r, recs, preview, rel[r["_slug"]]))
    (out / "index.html").write_text(index_page(recs, preview, len(refs)))
    (out / "studio").mkdir(exist_ok=True)
    (out / "studio" / "index.html").write_text(studio_page(preview))
    if refs:
        (out / "references").mkdir(exist_ok=True)
        (out / "references" / "index.html").write_text(references_page(refs))
        for r in refs:  # keep previously shared /flyers/<slug>/ links working
            d = out / r["_slug"]
            d.mkdir(exist_ok=True)
            to = f"../references/#{r['_slug']}"
            (d / "index.html").write_text(f'<!doctype html><meta charset="utf-8"><meta name="robots" content="noindex">'
                                          f'<link rel="canonical" href="{BASE}/flyers/references/"><meta http-equiv="refresh" content="0; url={to}">'
                                          f'<title>Moved · Flyer Archive</title><a href="{to}">This entry moved to Linked references</a>')
    data = []
    for r in recs:
        v = r.get("visual") or {}
        o = v.get("observed") or {}
        rc = r.get("_recipe") or {}
        note = (r.get("triage") or {}).get("note") or ""
        data.append({
            "slug": r["_slug"], "no": r["_no"], "title": r.get("title"), "designer": r.get("designer"),
            "year": r.get("year"), "country": r.get("country"), "category": r["_cat"], "era": r["_era"],
            "aesthetics": r["_aesthetics"], "colours": r["_colours"],
            "palette": [p["hex"] for p in (r.get("palette") or [])][:6],
            "typography": o.get("typography") or [rc.get("typography")] if (o.get("typography") or rc.get("typography")) else [],
            "texture": ((o.get("texture") or []) + (o.get("technique") or [])) or ([rc["texture"]] if rc.get("texture") else []),
            "mood": o.get("mood") or ([rc["mood"]] if rc.get("mood") else []), "density": o.get("density"), "hierarchy": o.get("hierarchy"),
            "motifs": o.get("motifs") or [], "movements": (v.get("inferred") or {}).get("movements") or [],
            "direction": r.get("brief_core") or v.get("distinctive") or (f'a {", ".join(r["_aesthetics"])} flyer: ' + (note.split(":", 1)[1].strip() if ":" in note else note) if note else None),
            "img": None if r.get("_ref") else f"img/{r['_slug']}-480.webp", "ref": bool(r.get("_ref")),
            "source_url": r.get("source_url"), "rights": r["rights"], "source": r["source"],
            "elements": r["_els"], "related": rel[r["_slug"]][:6],
        })
    (out / "data" / "flyers.json").write_text(json.dumps({"generated": str(date.today()), "flyers": data}, ensure_ascii=False))
    urls = [f"{BASE}/flyers/"] + [f"{BASE}/flyers/{r['_slug']}/" for r in recs]
    sm = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">']
    for r_url, r in zip(urls, [None] + recs):
        img = "" if (r and r.get("_ref")) else (f"<image:image><image:loc>{BASE}/flyers/img/{r['_slug']}-1200.webp</image:loc></image:image>" if r else "")
        sm.append(f"<url><loc>{r_url}</loc><lastmod>{date.today()}</lastmod>{img}</url>")
    sm.append(f"<url><loc>{BASE}/flyers/studio/</loc><lastmod>{date.today()}</lastmod></url>")
    if refs:
        sm.append(f"<url><loc>{BASE}/flyers/references/</loc><lastmod>{date.today()}</lastmod></url>")
    sm.append("</urlset>")
    (out / "sitemap.xml").write_text("\n".join(sm))
    print(f"{'PREVIEW' if preview else 'PUBLISH'} build: {len(recs)} flyers with artwork, {len(refs)} linked references -> {out}")
    if missing:
        print(f"WARNING missing derivatives: {len(missing)}", *missing[:5], sep="\n  ")
    return len(recs)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--approved", action="store_true", help="preview only the curated (approved) set")
    ap.add_argument("--editorial-preview", action="store_true",
                    help="LOCAL what-if: public build as if every curated record had a founder editorial decision -> work/preview-editorial/")
    a = ap.parse_args()
    build(a.preview, a.approved and a.preview, a.editorial_preview and not a.preview)
