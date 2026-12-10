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
    <a href="{up}flyers/#builder">Prompt builder</a>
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
    <button class="fa-pick" type="button" data-pick="{e(r['_slug'])}" aria-pressed="false">+ Brief</button>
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
<section class="fa-hero">
  <h1><span class="fa-h-big">Flyer Archive</span><span class="fa-h-sub">Human-made graphics for <em>parties, dinners, salons</em> and late nights.</span></h1>
  <p class="fa-lede">Browse the collection, read each flyer's visual DNA, and turn what you love into an original brief for your next gathering.</p>
  <p class="fa-count">{f'{len(recs)} works · private local preview · from {e(", ".join(sources))}' if recs and preview else f'{len(recs)} works · from {e(", ".join(sources))} · updated {date.today():%b %Y}' if recs else f'Opening soon · first works in review · {date.today():%b %Y}'}{f' · <a href="references/">{n_refs} linked references →</a>' if n_refs else ''}</p>
</section>

<section class="fa-tools" aria-label="Search and filter">
  <label class="fa-search"><span class="vh">Search the archive</span><input id="fa-q" type="search" placeholder="Search: chrome, supper club, riso, jazz…" autocomplete="off"></label>
  <div class="fa-selects">
    <label><span class="vh">Aesthetic</span><select id="fa-aes">{options(aes, "Any aesthetic")}</select></label>
    <label><span class="vh">Event type</span><select id="fa-cat">{options(events, "Any event")}</select></label>
    <label><span class="vh">Era</span><select id="fa-era">{options(eras, "Any era")}</select></label>
    <button type="button" class="fa-reset" id="fa-reset">Reset</button>
  </div>
  <div class="fa-colours" role="group" aria-label="Filter by colour">{colour_chips}</div>
  <p class="fa-status" id="fa-status" aria-live="polite"></p>
</section>

<section class="fa-grid" id="fa-grid" aria-label="Flyers">
{grid}
</section>

<section class="fa-builder" id="builder" aria-labelledby="b-h">
  <div class="fa-b-head">
    <h2 id="b-h">Prompt builder</h2>
    <p>Pick up to three flyers with <b>+ Brief</b>. We blend their typography, palette, texture and mood into an original brief: a prompt for an image model, or a brief for a human designer. It runs in your browser, with no sign-up and no AI calls.</p>
  </div>
  <div class="fa-tray" id="fa-tray" aria-live="polite"><p class="fa-tray-empty">No flyers picked yet. Use <b>+ Brief</b> on any flyer above.</p></div>
  <form class="fa-bform" id="fa-bform">
    <label>Event type<select name="event">{sel("event", TPL["event_types"])}</select></label>
    <label>Mood<select name="mood"><option value="">From picked flyers</option>{sel("mood", TPL["moods"])}</select></label>
    <label>Typography<select name="typography"><option value="">From picked flyers</option>{sel("t", TPL["typography"])}</select></label>
    <label>Palette<select name="palette"><option value="">From picked flyers</option><option value="mono">One colour + paper</option><option value="duo">Two-colour</option><option value="bright">Saturated brights</option><option value="muted">Muted, sun-faded</option></select></label>
    <label>Texture<select name="texture"><option value="">From picked flyers</option>{sel("x", TPL["textures"])}</select></label>
    <label>Format<select name="format">{fmt_opts}</select></label>
    <label class="wide">Your event details (optional)<input name="text" placeholder="e.g. Night Garden · Sat 14 March · 9pm · Mission, SF · RSVP link"></label>
  </form>
  <div class="fa-out">
    <div class="fa-tabs" role="tablist"><button type="button" role="tab" aria-selected="true" data-mode="image">Image prompt</button><button type="button" role="tab" aria-selected="false" data-mode="brief">Designer brief</button></div>
    <textarea id="fa-prompt" rows="9" readonly aria-label="Generated prompt"></textarea>
    <div class="fa-out-actions"><button class="btn primary" type="button" id="fa-copy">Copy prompt</button><span id="fa-copied" role="status"></span></div>
  </div>
  <details class="fa-guide"><summary>How to use your prompt</summary>
    <ol>
      <li><b>ChatGPT Images or Midjourney:</b> paste the image prompt, generate a few variations, then regenerate with your real text. Image models still misspell, so check every word or add the final type yourself.</li>
      <li><b>Claude:</b> paste the prompt and ask for an SVG or HTML poster you can edit, or ask it to tighten the copy hierarchy.</li>
      <li><b>A human designer:</b> switch to "Designer brief", send it with your event details, budget and deadline, and credit them on the final piece.</li>
      <li>Treat references as principles, not templates. Never copy another artist's poster, logo or illustration.</li>
    </ol>
  </details>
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
  <div class="fa-form-card fa-news">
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


def detail_page(r, recs, preview):
    v = r.get("visual") or {}
    o = v.get("observed") or {}
    inf = v.get("inferred") or {}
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
    rel = [x for x in recs if x is not r and (set(x["_aesthetics"]) & set(r["_aesthetics"]) or x["_cat"] == r["_cat"])][:6]
    swatches = "".join(
        f'<button type="button" class="fa-swatch" data-copy="{p["hex"]}" style="--sw:{p["hex"]}" aria-label="Copy {p["hex"]}"><i></i><span>{p["hex"]}</span><small>{round(p["share"] * 100)}%</small></button>'
        for p in r.get("palette") or [])
    fact = dl([
        ("Event", e(r.get("event_name"))), ("Credited", e(r.get("designer") or "Unknown")),
        ("Year", e(r.get("year") or "Undated")), ("Place", e(", ".join(x for x in [r.get("city"), r.get("country")] if x)) or "Unknown"),
        ("Event type", e(r["_cat"])),
        ("Source", f'<a href="{e(r["source_url"])}" rel="noopener" target="_blank">{e(r["source"])} ↗</a>'),
        ("Rights", "Not licensed for republication here · linked reference only" if r.get("_ref") else
         f'Not licensed · shown for editorial commentary · © the creator · <a href="../#submit">request credit or removal</a>' if r.get("_basis") == "editorial" else f'<a href="{e(lic_url)}" rel="noopener license" target="_blank">{e(lic)}</a>' if lic_url and lic_url.startswith("http") else e(lic)),
        ("Credit", e(r.get("credit_line"))),
        ("Found via", f'<a href="{e((r.get("rights_evidence") or {}).get("original_source"))}" rel="noopener" target="_blank">original upload ↗</a>' if (r.get("rights_evidence") or {}).get("original_source") else ""),
    ])
    dna = dl([
        ("Typography", e(joinl(o.get("typography"), 6))), ("Composition", e(o.get("composition"))),
        ("Hierarchy", e(o.get("hierarchy"))), ("Texture", e(joinl(o.get("texture"), 6))),
        ("Technique", e(joinl(o.get("technique"), 6))), ("Density", e(o.get("density"))),
        ("Motifs", e(joinl(o.get("motifs"), 8))), ("Mood", e(joinl(o.get("mood"), 6))),
    ])
    if not v:
        note = (r.get("triage") or {}).get("note") or ""
        rc = r.get("_recipe") or {}
        dna = dl([("At a glance", e(note.split(":", 1)[1].strip() if ":" in note else note)),
                  ("Type recipe", e(rc.get("typography"))), ("Texture recipe", e(rc.get("texture"))),
                  ("Mood", e(rc.get("mood")))])
    infl = dl([("Influences", e(joinl(inf.get("movements"), 6))),
               ("Reads as", e(v.get("era_look") or (r["_era"] + (" · judged by look" if r.get("_era_inferred") else "")))),
               ("Aesthetic", e(", ".join(r["_aesthetics"])))])
    orig = (r.get("rights_evidence") or {}).get("original_source")
    return f"""<!doctype html>
<html lang="en">
{head(f"{title} · Flyer Archive · Kanpai", desc, url, og_img=None if r.get("_ref") else f"{BASE}/flyers/img/{r['_slug']}-og.jpg", noindex=preview, depth=2, jsonld=ld)}
<body class="fa fa-detail-page">
{preview_banner(preview)}
{nav(2)}
<main id="main" class="fa-detail" data-slug="{e(r['_slug'])}">
  <figure class="fa-art" style="--ar:{r.get('width') or 3}/{r.get('height') or 4}">
    {ref_tile(r, True) if r.get("_ref") else img_tag(r, '../../', eager=True, sizes="(max-width: 900px) 100vw, 55vw")}
    <figcaption>{e(attribution(r))}{ref_caption(r)}</figcaption>
  </figure>
  <article class="fa-info">
    <p class="fa-meta">{meta_line(r)}</p>
    <h1>{e(title)}</h1>
    {f'<p class="fa-distinct">{e(v.get("distinctive"))}</p>' if v.get("distinctive") else ""}
    <section><h2>Record</h2>{fact}</section>
    <section><h2>Palette</h2><div class="fa-swatches">{swatches}</div><p class="fa-note">Colours extracted from the scan; click to copy.</p></section>
    <section><h2>Visual DNA</h2><h3>Observed</h3>{dna}<h3>Inferred influences</h3>{infl}
      <p class="fa-note">{"Visual notes are AI-assisted and awaiting curator review." if r.get("curation")!="approved" else "Visual notes are AI-assisted and curator-approved."} Influences are interpretation, not provenance.</p></section>
    <section class="fa-prompt-box"><h2>Creative prompt</h2>
      <p>An original direction inspired by this flyer's broad principles. Swap in your own event details.</p>
      <textarea readonly rows="8" id="fa-one-prompt" aria-label="Creative prompt">{e(r['_prompt'])}</textarea>
      <div class="fa-out-actions"><button class="btn primary" type="button" data-copy-from="fa-one-prompt">Copy prompt</button>
      <a class="btn outline" href="../?add={e(r['_slug'])}#builder">Blend in prompt builder</a><span class="fa-copied" role="status"></span></div>
    </section>
    <p class="fa-note"><a href="../#submit">Request a credit correction or removal</a></p>
    <nav class="fa-pn" aria-label="More flyers">
      {f'<a href="../{e(prev_r["_slug"])}/" rel="prev">← {e(prev_r.get("title") or "Previous")}</a>' if prev_r else "<span></span>"}
      {f'<a href="../{e(next_r["_slug"])}/" rel="next">{e(next_r.get("title") or "Next")} →</a>' if next_r else "<span></span>"}
    </nav>
  </article>
  {('<section class="fa-related" aria-label="Related flyers"><h2>Related</h2><div class="fa-rel">' + "".join(f'<a href="../{e(x["_slug"])}/">{art(x, "../../", sizes="160px")}<span>{e(x.get("title") or "")}</span></a>' for x in rel) + "</div></section>") if rel else ""}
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
        (d / "index.html").write_text(detail_page(r, recs, preview))
    (out / "index.html").write_text(index_page(recs, preview, len(refs)))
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
        })
    (out / "data" / "flyers.json").write_text(json.dumps({"generated": str(date.today()), "flyers": data}, ensure_ascii=False))
    urls = [f"{BASE}/flyers/"] + [f"{BASE}/flyers/{r['_slug']}/" for r in recs]
    sm = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">']
    for r_url, r in zip(urls, [None] + recs):
        img = "" if (r and r.get("_ref")) else (f"<image:image><image:loc>{BASE}/flyers/img/{r['_slug']}-1200.webp</image:loc></image:image>" if r else "")
        sm.append(f"<url><loc>{r_url}</loc><lastmod>{date.today()}</lastmod>{img}</url>")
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
