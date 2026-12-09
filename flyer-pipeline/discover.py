"""Stage 1: discover candidate flyers from permitted sources.

    .venv/bin/python discover.py                 # all sources
    .venv/bin/python discover.py --only commons  # one source

Discovery is separate from publication. Every candidate is recorded with its
source URL, factual metadata the source states, and license evidence. Only
records whose license is in PUBLISHABLE_RIGHTS are marked download_permitted;
everything else is kept as a link-only record.

Results are merged into manifest.json (idempotent, resumable: API responses are
cached under .cache/, and existing records keep their review state).
"""
from __future__ import annotations

import argparse
import json
import re
import urllib.parse
from xml.etree import ElementTree as ET

from common import (PUBLISHABLE_RIGHTS, fetch, fetch_json, load_manifest, log,
                    new_record, normalise_license, record_id, save_manifest,
                    strip_html, upsert)

# Event-category hints come from the query that found the item. They are a
# starting suggestion for review, never a factual claim about the item.
COMMONS_QUERIES = [
    ("rave flyer", "rave"), ("rave poster", "rave"), ("acid house flyer", "rave"),
    ("techno party poster", "club night"), ("techno flyer", "club night"),
    ("club night flyer", "club night"), ("nightclub flyer", "club night"),
    ("party flyer", "party"), ("party poster 1990s", "party"),
    ("disco poster", "disco"), ("disco flyer", "disco"), ("discotheque poster", "disco"),
    ("electroclash", "club night"), ("indie club night poster", "club night"),
    ("punk gig flyer", "experimental music"), ("noise concert flyer", "experimental music"),
    ("experimental music poster", "experimental music"), ("jazz concert poster", "concert"),
    ("psychedelic poster", "concert"), ("dance hall poster", "dance"),
    ("cabaret poster", "cabaret"), ("ball poster", "dance"),
    ("supper club poster", "dinner"), ("dinner party invitation", "dinner"),
    ("salon poster", "salon"), ("lecture poster", "salon"), ("book club poster", "book club"),
    ("reading club poster", "book club"), ("poetry reading poster", "book club"),
    ("art exhibition poster", "exhibition"), ("gallery opening flyer", "exhibition"),
    ("festival poster", "festival"), ("community event flyer", "community"),
    ("zine fair poster", "community"), ("drag night flyer", "club night"),
    ("queer party flyer", "party"), ("soundsystem party poster", "party"),
    ("Love Parade poster", "rave"), ("Fête de la musique affiche", "festival"),
]

AIC_QUERIES = [
    ("cabaret", "cabaret"), ("moulin rouge", "cabaret"), ("concert", "concert"),
    ("dance", "dance"), ("ball", "dance"), ("exhibition", "exhibition"),
    ("salon", "salon"), ("theatre", "performance"), ("festival", "festival"),
    ("bal", "dance"), ("jazz", "concert"), ("club", "club night"),
]

LOC_QUERIES = [
    ("dance", "dance"), ("concert", "concert"), ("exhibition", "exhibition"),
    ("music", "concert"), ("art", "exhibition"), ("theatre", "performance"),
    ("lecture", "salon"), ("library", "book club"), ("festival", "festival"),
    ("puppet", "performance"), ("folk", "concert"),
]

EUROPEANA_QUERIES = [
    ("poster dance evening", "dance"), ("dance party poster", "party"), ("concert poster", "concert"),
    ("jazz poster", "concert"), ("cabaret poster", "cabaret"), ("ball poster", "dance"),
    ("exhibition poster", "exhibition"), ("festival poster", "festival"),
    ("disco poster", "disco"), ("rock concert poster", "concert"),
    ("party invitation", "party"), ("lecture evening poster", "salon"),
    ("club poster", "club night"), ("Plakat Tanz", "dance"), ("affiche bal", "dance"),
    ("affiche concert", "concert"), ("poster beat music", "concert"),
]


# Pass 2 (Amina, Dec 9): more real, modern events: club, disco, party, book club,
# literary evenings, plus Asia. (query, category hint, year range or None)
EUROPEANA_MODERN = [
    ("disco", "disco", "[1970 TO 2025]"), ("diskoteek", "disco", None), ("diskotek affisch", "disco", None),
    ("disko plakat", "disco", None), ("klubi pidu", "club night", None), ("pidu plakat", "party", None),
    ("peoõhtu", "party", None), ("tantsuõhtu", "dance", None), ("noortepidu", "party", None),
    ("party poster", "party", "[1970 TO 2025]"), ("club night", "club night", "[1980 TO 2025]"),
    ("techno", "club night", "[1988 TO 2025]"), ("rave", "rave", "[1988 TO 2025]"), ("DJ", "club night", "[1985 TO 2025]"),
    ("rock concert", "concert", "[1965 TO 2025]"), ("punk", "experimental music", "[1976 TO 2025]"),
    ("festival plakat", "festival", "[1970 TO 2025]"), ("jazz festival", "concert", "[1960 TO 2025]"),
    ("bal affisch", "dance", None), ("vårbal", "dance", None), ("studentbal", "party", None),
    ("fest affisch", "party", "[1960 TO 2025]"), ("Fasching Plakat", "party", None), ("carnaval affiche", "party", None),
    ("kirjandusõhtu", "book club", None), ("luuleõhtu", "book club", None), ("litteraturafton", "book club", None),
    ("bokcirkel", "book club", None), ("poetry evening poster", "book club", None), ("literary evening", "book club", None),
    ("lesung Plakat", "book club", None), ("book fair poster", "book club", "[1950 TO 2025]"),
    ("näitus plakat", "exhibition", "[1960 TO 2025]"), ("exhibition opening poster", "exhibition", "[1960 TO 2025]"),
    ("dinner invitation", "dinner", None), ("supper menu card", "dinner", None), ("banquet invitation", "dinner", None),
    ("Japanese poster", "exhibition", None), ("Japan poster concert", "concert", None), ("affiche japonaise", "exhibition", None),
    ("Chinese poster", "festival", None), ("India poster", "festival", None), ("Korea poster", "festival", None),
    ("Indonesia poster", "festival", None), ("Shanghai poster", "party", None), ("Tokyo poster", "exhibition", None),
]


def europeana_modern(m: dict) -> int:
    added = 0
    for q, cat, years in EUROPEANA_MODERN:
        params = {"wskey": "api2demo", "query": q, "reusability": "open", "media": "true",
                  "rows": 40, "qf": ["TYPE:IMAGE"], "profile": "rich"}
        if years:
            params["qf"].append(f"YEAR:{years}")
        url = "https://api.europeana.eu/record/v2/search.json?" + urllib.parse.urlencode(params, doseq=True)
        try:
            d = fetch_json(url)
        except Exception as e:
            log(f"europeana2 query failed q={q!r}: {e}", "discover")
            continue
        n_q = 0
        for x in d.get("items", []):
            img = (x.get("edmIsShownBy") or [None])[0]
            if not img:
                continue
            rights_url = (x.get("rights") or [None])[0]
            rights = normalise_license(None, rights_url)
            year = next((int(y) for y in x.get("year") or [] if str(y).isdigit()), None)
            rec = new_record(
                id=record_id("europeana", x["id"]), source="Europeana",
                source_url=x.get("guid", "").split("?")[0] or None, image_url=img,
                title=(x.get("title") or [None])[0], designer=(x.get("dcCreator") or [None])[0], year=year,
                country=(x.get("country") or [None])[0],
                description_source=(x.get("dcDescription") or [None])[0],
                rights=rights, license_name=rights_url, license_url=rights_url,
                credit_line=f"{(x.get('dataProvider') or [''])[0]} via Europeana",
                rights_evidence={
                    "kind": "aggregator rights statement",
                    "statement": f"Europeana edm:rights = {rights_url}",
                    "data_provider": (x.get("dataProvider") or [None])[0],
                    "caveat": "Rights statement supplied by the contributing institution. For posters made after ~1950, confirm the institution holds the designer's rights (a museum marking a 1990s poster CC0 may only cover its scan).",
                },
                download_permitted=rights in PUBLISHABLE_RIGHTS,
                discovery_query=f"europeana2:{q}", category_hint=cat,
            )
            if upsert(m, rec):
                added += 1
                n_q += 1
        log(f"europeana2 q={q!r} new={n_q}", "discover")
        save_manifest(m)
    return added


# ------------------------------------------------------------ Wikimedia Commons
def commons(m: dict) -> int:
    added = 0
    for q, cat in COMMONS_QUERIES:
        params = {
            "action": "query", "format": "json", "generator": "search",
            "gsrsearch": f"{q} filetype:bitmap", "gsrnamespace": 6, "gsrlimit": 40,
            "prop": "imageinfo", "iiprop": "url|size|extmetadata|mime",
            "iiurlwidth": 1600,
        }
        url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)
        try:
            d = fetch_json(url)
        except Exception as e:
            log(f"commons query failed q={q!r}: {e}", "discover")
            continue
        n_q = 0
        for p in (d.get("query", {}).get("pages") or {}).values():
            ii = (p.get("imageinfo") or [{}])[0]
            em = {k: v.get("value") for k, v in (ii.get("extmetadata") or {}).items()}
            if ii.get("mime") not in ("image/jpeg", "image/png", "image/tiff", "image/webp", "image/gif"):
                continue
            if (ii.get("width") or 0) < 500 or (ii.get("height") or 0) < 500:
                continue
            title = p["title"][5:]
            lic_name = em.get("LicenseShortName")
            rights = normalise_license(lic_name, em.get("LicenseUrl"))
            year = None
            dto = strip_html(em.get("DateTimeOriginal")) or ""
            ym = re.search(r"\b(19[0-9]{2}|20[0-2][0-9])\b", dto)
            if ym:
                year = int(ym.group(1))
            rec = new_record(
                id=record_id("commons", title), source="Wikimedia Commons",
                source_url=ii.get("descriptionurl"),
                image_url=ii.get("thumburl") or ii.get("url"),
                title=re.sub(r"\.(jpe?g|png|tiff?|webp|gif)$", "", title, flags=re.I),
                designer=strip_html(em.get("Artist")),
                year=year, description_source=strip_html(em.get("ImageDescription")),
                rights=rights, license_name=lic_name, license_url=em.get("LicenseUrl"),
                credit_line=strip_html(em.get("Credit")),
                rights_evidence={
                    "kind": "source license metadata",
                    "statement": f"Commons file page states license: {lic_name}",
                    "usage_terms": em.get("UsageTerms"),
                    "attribution_required": em.get("AttributionRequired"),
                    "copyrighted": em.get("Copyrighted"),
                    "restrictions": em.get("Restrictions") or None,
                    "caveat": "License is declared by the Commons uploader; confirm the uploader is the designer or that the work is genuinely PD before publishing.",
                },
                download_permitted=rights in PUBLISHABLE_RIGHTS,
                discovery_query=f"commons:{q}", event_category=None,
                category_hint=cat, width=ii.get("width"), height=ii.get("height"),
            )
            if upsert(m, rec):
                added += 1
                n_q += 1
        log(f"commons q={q!r} new={n_q}", "discover")
        save_manifest(m)
    return added


# ------------------------------------------------------------ Art Institute of Chicago (CC0 public-domain images)
def aic(m: dict) -> int:
    added = 0
    fields = "id,title,artist_display,artist_title,date_display,date_start,place_of_origin,image_id,classification_titles,medium_display,credit_line,is_public_domain,api_link"
    for q, cat in AIC_QUERIES:
        query = {"bool": {"must": [{"term": {"is_public_domain": True}},
                                   {"match": {"classification_titles": "poster"}}]}}
        url = ("https://api.artic.edu/api/v1/artworks/search?" + urllib.parse.urlencode(
            {"q": q, "limit": 40, "fields": fields, "params": json.dumps({"query": query})}))
        try:
            d = fetch_json(url)
        except Exception as e:
            log(f"aic query failed q={q!r}: {e}", "discover")
            continue
        n_q = 0
        for x in d.get("data", []):
            if not x.get("image_id") or not x.get("is_public_domain"):
                continue
            if "poster" not in " ".join(x.get("classification_titles") or []).lower():
                continue
            rec = new_record(
                id=record_id("aic", str(x["id"])), source="Art Institute of Chicago",
                source_url=f"https://www.artic.edu/artworks/{x['id']}",
                image_url=f"https://www.artic.edu/iiif/2/{x['image_id']}/full/1686,/0/default.jpg",
                title=x.get("title"), designer=x.get("artist_title") or x.get("artist_display"),
                year=x.get("date_start"), country=x.get("place_of_origin"),
                description_source=x.get("medium_display"),
                rights="cc0", license_name="CC0 (public-domain artwork image)",
                license_url="https://creativecommons.org/publicdomain/zero/1.0/",
                credit_line=f"{x.get('artist_display') or ''}. {x.get('credit_line') or ''} Art Institute of Chicago.".strip(),
                rights_evidence={
                    "kind": "museum open access",
                    "statement": "AIC API: is_public_domain=true. AIC releases images of public-domain works under CC0.",
                    "policy_url": "https://www.artic.edu/open-access/open-access-images",
                },
                download_permitted=True, discovery_query=f"aic:{q}", category_hint=cat,
            )
            if upsert(m, rec):
                added += 1
                n_q += 1
        log(f"aic q={q!r} new={n_q}", "discover")
        save_manifest(m)
    return added


# ------------------------------------------------------------ Library of Congress WPA posters
def loc(m: dict) -> int:
    added = 0
    for q, cat in LOC_QUERIES:
        url = "https://www.loc.gov/collections/works-progress-administration-posters/?" + urllib.parse.urlencode(
            {"q": q, "fo": "json", "c": 40})
        try:
            d = fetch_json(url, timeout=90)
        except Exception as e:
            log(f"loc query failed q={q!r}: {e}", "discover")
            continue
        n_q = 0
        for x in d.get("results", []):
            imgs = [u for u in (x.get("image_url") or []) if u]
            if not imgs:
                continue
            # Prefer the largest offered derivative.
            img = imgs[-1].split("#")[0]
            date = x.get("date") or ""
            ym = re.search(r"\b(18|19|20)\d{2}\b", str(date))
            rights_txt = " ".join(x.get("rights") or []) if isinstance(x.get("rights"), list) else (x.get("rights") or "")
            rec = new_record(
                id=record_id("loc", x.get("id") or x.get("url")), source="Library of Congress",
                source_url=x.get("url") or x.get("id"), image_url=img,
                title=x.get("title"),
                designer=", ".join(x.get("contributor") or []) or None,
                year=int(ym.group(0)) if ym else None,
                city=None, country="United States",
                description_source=" ".join(x.get("description") or []) or None,
                rights="public_domain", license_name="No known restrictions on publication",
                license_url="https://www.loc.gov/rr/print/res/271_wpa.html",
                credit_line="Library of Congress, Prints & Photographs Division, WPA Poster Collection",
                rights_evidence={
                    "kind": "library rights advisory",
                    "statement": "LoC WPA Poster Collection: posters produced by the U.S. government Works Progress Administration; LoC rights advisory: no known restrictions on publication.",
                    "item_rights_text": rights_txt or None,
                    "policy_url": "https://www.loc.gov/rr/print/res/271_wpa.html",
                },
                download_permitted=True, discovery_query=f"loc-wpa:{q}", category_hint=cat,
            )
            if upsert(m, rec):
                added += 1
                n_q += 1
        log(f"loc q={q!r} new={n_q}", "discover")
        save_manifest(m)
    return added


# ------------------------------------------------------------ Europeana (open reuse only)
def europeana(m: dict) -> int:
    added = 0
    for q, cat in EUROPEANA_QUERIES:
        url = "https://api.europeana.eu/record/v2/search.json?" + urllib.parse.urlencode(
            {"wskey": "api2demo", "query": q, "reusability": "open", "media": "true",
             "rows": 30, "qf": "TYPE:IMAGE", "profile": "rich"})
        try:
            d = fetch_json(url)
        except Exception as e:
            log(f"europeana query failed q={q!r}: {e}", "discover")
            continue
        n_q = 0
        for x in d.get("items", []):
            img = (x.get("edmIsShownBy") or [None])[0]
            if not img:
                continue
            rights_url = (x.get("rights") or [None])[0]
            rights = normalise_license(None, rights_url)
            title = (x.get("title") or [None])[0]
            year = None
            for y in x.get("year") or []:
                if str(y).isdigit():
                    year = int(y)
                    break
            rec = new_record(
                id=record_id("europeana", x["id"]), source="Europeana",
                source_url=x.get("guid", "").split("?")[0] or None, image_url=img,
                title=title, designer=(x.get("dcCreator") or [None])[0], year=year,
                country=(x.get("country") or [None])[0],
                description_source=(x.get("dcDescription") or [None])[0],
                rights=rights, license_name=rights_url, license_url=rights_url,
                credit_line=f"{(x.get('dataProvider') or [''])[0]} via Europeana",
                rights_evidence={
                    "kind": "aggregator rights statement",
                    "statement": f"Europeana edm:rights = {rights_url}",
                    "data_provider": (x.get("dataProvider") or [None])[0],
                    "caveat": "Rights statement supplied by the contributing institution.",
                },
                download_permitted=rights in PUBLISHABLE_RIGHTS,
                discovery_query=f"europeana:{q}", category_hint=cat,
            )
            if upsert(m, rec):
                added += 1
                n_q += 1
        log(f"europeana q={q!r} new={n_q}", "discover")
        save_manifest(m)
    return added


# ------------------------------------------------------------ Internet Archive (record-only unless licensed)
def internet_archive(m: dict) -> int:
    added = 0
    q = "(title:flyer OR title:flyers OR subject:flyer OR subject:flyers) AND (rave OR party OR club OR techno OR disco OR dance) AND mediatype:(image OR texts)"
    url = "https://archive.org/advancedsearch.php?" + urllib.parse.urlencode(
        {"q": q, "fl[]": ["identifier", "title", "licenseurl", "date", "creator", "collection"],
         "rows": 120, "output": "json", "sort[]": "downloads desc"}, doseq=True)
    try:
        d = fetch_json(url)
    except Exception as e:
        log(f"ia query failed: {e}", "discover")
        return 0
    for x in d["response"]["docs"]:
        lic = x.get("licenseurl")
        rights = normalise_license(None, lic) if lic else "unknown"
        ident = x["identifier"]
        date = str(x.get("date") or "")
        ym = re.search(r"\b(19|20)\d{2}\b", date)
        creator = x.get("creator")
        rec = new_record(
            id=record_id("ia", ident), source="Internet Archive",
            source_url=f"https://archive.org/details/{ident}",
            image_url=f"https://archive.org/services/img/{ident}",
            title=x.get("title") if isinstance(x.get("title"), str) else None,
            designer=creator if isinstance(creator, str) else None,
            year=int(ym.group(0)) if ym else None,
            rights=rights, license_name=lic, license_url=lic,
            rights_evidence={
                "kind": "item license field" if lic else "none",
                "statement": f"IA licenseurl = {lic}" if lic else "No license stated on the item. Upload to IA does not grant republication rights.",
            },
            download_permitted=rights in PUBLISHABLE_RIGHTS,
            discovery_query="ia:flyers", category_hint="party",
        )
        if upsert(m, rec):
            added += 1
    log(f"ia new={added}", "discover")
    save_manifest(m)
    return added


# ------------------------------------------------------------ Rave Preservation Project (link-only)
def rave_preservation(m: dict, limit: int = 60) -> int:
    """Record links only. RPP hosts scans contributed by collectors; no reuse
    license is stated, so nothing is downloaded."""
    added = 0
    try:
        xml = fetch("https://www.ravepreservationproject.com/sitemap.xml").decode("utf-8", "replace")
    except Exception as e:
        log(f"rpp sitemap failed: {e}", "discover")
        return 0
    locs = re.findall(r"<loc>([^<]+)</loc>", xml)
    sub = [u for u in locs if u.endswith(".xml")]
    pages = [u for u in locs if not u.endswith(".xml")]
    for s in sub[:6]:
        try:
            pages += re.findall(r"<loc>([^<]+)</loc>", fetch(s).decode("utf-8", "replace"))
        except Exception as e:
            log(f"rpp sub-sitemap failed {s}: {e}", "discover")
    flyer_pages = [u for u in pages if re.search(r"flyer|event|party|rave", u, re.I)]
    log(f"rpp sitemap urls={len(pages)} flyer-like={len(flyer_pages)}", "discover")
    for u in flyer_pages[:limit]:
        slug = u.rstrip("/").split("/")[-1]
        title = re.sub(r"[-_]+", " ", re.sub(r"\.\w+$", "", slug)).strip().title() or None
        rec = new_record(
            id=record_id("rpp", u), source="Rave Preservation Project", source_url=u,
            image_url=None, title=title, rights="unknown",
            rights_evidence={"kind": "none", "statement": "No reuse license stated. Link-only record; request permission from the rights holder to publish."},
            download_permitted=False, discovery_query="rpp:sitemap", category_hint="rave",
        )
        if upsert(m, rec):
            added += 1
    save_manifest(m)
    return added


# ------------------------------------------------------------ Are.na (private reference, rights unknown)
# Public channels read through the documented Are.na API (robots.txt allows it).
# Images re-shared on Are.na carry NO reuse licence: records are rights="unknown",
# private_review=True. They can appear in the local preview but can never pass the
# publish gate until a human records a publishable rights basis (e.g. creator permission).
ARENA_CHANNELS = [  # (slug, category hint, max images, newest first)
    ("party-flyer", "party", 80), ("flyer-t0uxbgydwai", None, 80), ("the-flyer-to-end-all-flyers", None, 120),
    ("deep-flyer-archive", None, 80), ("every-good-room-flyer", "club night", 80), ("poster-flyer-pd9hbtu9sp0", None, 100),
    ("posters-flyer-layout", None, 60), ("flyer-design-archive-weojch2hbgi", None, 60), ("flyer-design-inspo", None, 46),
    ("flyer-design-vot4s83czwu", None, 61), ("great-event-invites-flyers", "party", 44), ("archive-club-flyers", "club night", 60),
    ("scene-flyers", "club night", 80), ("yall-don-t-fw-event-posters-like-i-do", None, 100), ("collection-event-posters", None, 60),
    ("event-flyers-qvbetoqlhz4", None, 57), ("flyer-poster-inspo", None, 74), ("experimental-poster-inspo", None, 61),
    ("poster-inspo-fhewwn6hbuu", None, 60), ("good-gig-posters", "concert", 75), ("gigs-posters-dj-house", "club night", 33),
    ("gig-posters-dj-house", "club night", 33), ("dante-s-hifi-flyers", "club night", 80), ("expander-club-night-brainstorming", "club night", 80),
    ("supper-club-7hadx70qtmc", "dinner", 63), ("supper-club-koki8dyssz8", "dinner", 60), ("the-art-of-supper-club", "dinner", 75),
    ("future-supper-club", "dinner", 60), ("book-club-kmo_mligijq", "book club", 60), ("design-book-club-a7wm5lx9mx4", "book club", 50),
    ("typographic-posters", None, 60), ("exhibition-posters", "exhibition", 60), ("tu-jamon-zines-flyers-covers", None, 40),
    ("gen-x-soft-club", None, 50), ("the-y2k-misremembered-graphics-of-future-past", None, 40), ("rave-posters-lheghzdt8gg", "rave", 60),
]


def arena(m: dict) -> int:
    added = 0
    for slug, cat, cap in ARENA_CHANNELS:
        try:
            info = fetch_json(f"https://api.are.na/v2/channels/{slug}/thumb")
            length, title = info.get("length") or 0, info.get("title")
            owner = (info.get("user") or {}).get("full_name")
        except Exception as e:
            log(f"arena channel failed {slug}: {e}", "discover"); continue
        per = 100
        page, n_ch = max(1, -(-length // per)), 0
        while page >= 1 and n_ch < cap:        # walk backwards: newest blocks first
            try:
                d = fetch_json(f"https://api.are.na/v2/channels/{slug}/contents?per={per}&page={page}")
            except Exception as e:
                log(f"arena page failed {slug} p{page}: {e}", "discover"); break
            for b in reversed(d.get("contents") or []):
                if n_ch >= cap: break
                if b.get("class") != "Image" or not b.get("image"): continue
                img = b["image"]
                url = (img.get("large") or img.get("original") or {}).get("url")
                if not url: continue
                src = b.get("source") or {}
                rec = new_record(
                    id=record_id("arena", str(b["id"])), source="Are.na",
                    source_url=f"https://www.are.na/block/{b['id']}", image_url=url,
                    title=(b.get("title") or None) if not str(b.get("title") or "").lower().endswith((".jpg", ".jpeg", ".png", ".webp", ".gif")) else None,
                    description_source=b.get("description") or None,
                    rights="unknown", credit_line=None,
                    rights_evidence={
                        "kind": "none (re-shared reference image)",
                        "statement": "Are.na blocks carry no reuse licence. Original designer and rights holder unknown unless traced.",
                        "original_source": src.get("url"), "original_provider": ((src.get("provider") or {}).get("name")),
                        "arena_channel": f"https://www.are.na/{(info.get('user') or {}).get('slug', '')}/{slug}",
                        "arena_channel_title": title, "arena_channel_owner": owner,
                        "added_to_arena": b.get("created_at"),
                        "caveat": "PRIVATE REFERENCE ONLY. Downloaded at the owner's request for curation. Trace the designer and get permission (or a licence) before publishing.",
                    },
                    download_permitted=True, private_review=True,
                    discovery_query=f"arena:{slug}", category_hint=cat,
                )
                if upsert(m, rec):
                    added += 1; n_ch += 1
            page -= 1
        log(f"arena {slug} new={n_ch}", "discover")
        save_manifest(m)
    return added


SOURCES = {
    "arena": arena,
    "commons": commons, "aic": aic, "loc": loc, "europeana": europeana, "europeana_modern": europeana_modern,
    "ia": internet_archive, "rpp": rave_preservation,
}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=list(SOURCES), action="append")
    a = ap.parse_args()
    m = load_manifest()
    for name in a.only or list(SOURCES):
        before = len(m["records"])
        try:
            n = SOURCES[name](m)
        except Exception as e:  # report, never silently swallow
            log(f"SOURCE FAILED {name}: {e!r}", "discover")
            continue
        log(f"source={name} added={n} total={len(m['records'])} (was {before})", "discover")
    save_manifest(m)
