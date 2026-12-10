"""Condensed public taxonomy for the gallery: 7 aesthetics, 6 event types, 4 eras.

Classification reads only our own observations (triage note, visual DNA, title, the
category hint from the source channel). It is a browsing aid, not provenance: eras for
undated records are marked inferred ("reads as"), never stored as a year.
"""
from __future__ import annotations

import re

# name -> (keywords, prompt recipe used when a record has no full visual DNA)
AESTHETICS = {
    "Y2K & Chrome": (
        r"chrome|y2k|3d|blob|bubble|metallic|liquid|iridescent|holograph|cyber|ui |web|pixel|glossy|candy|neon",
        {"typography": "chrome, bubble or liquid display type with tiny technical labels",
         "texture": "glossy 3D render, metallic sheen, soft glow", "mood": "futuristic, playful, shiny"}),
    "Vibey Gradient": (
        r"gradient|haze|glow|blur|dreamy|sunset|aura|soft focus|airy|pastel|radial",
        {"typography": "thin or condensed sans floating over colour, generous spacing",
         "texture": "soft gradients, blur, grain", "mood": "dreamy, warm, after-hours"}),
    "Bold Type": (
        r"condensed|grotesk|huge|giant|stacked|heavy|big type|bold|typographic|letters|wordmark|outline type|stretched",
        {"typography": "huge condensed or heavy grotesk type filling the page",
         "texture": "flat colour, crisp print", "mood": "loud, confident, direct"}),
    "Euro Minimal": (
        r"minimal|swiss|grid|clean|white space|spaced|sparse|serif on white|pale|bauhaus|geometric|modernis",
        {"typography": "clean grotesk or classic serif, strict grid, lots of white space",
         "texture": "flat, precise, paper white", "mood": "calm, considered, design-literate"}),
    "Hand-drawn & DIY": (
        r"hand-drawn|hand drawn|handwritten|handwriting|hand-lettered|crayon|doodle|scribble|marker|riso|photocopy|zine|collage|cut-up|diy|sketch|cross-stitch|lino|ink",
        {"typography": "handwriting, hand-lettering or photocopied type",
         "texture": "risograph grain, marker, collage, photocopy", "mood": "warm, personal, homemade"}),
    "Retro Pop": (
        r"illustration|cartoon|comic|pop|polka|colour-block|colour block|playful|mascot|stars|retro|70s|80s|60s|psychedelic|op-art|leopard|tiger|flowers?",
        {"typography": "chunky retro display type, playful script",
         "texture": "flat saturated colour, illustration", "mood": "fun, sunny, nostalgic"}),
    "Vintage": (
        r"letterpress|lithograph|woodcut|silkscreen|art nouveau|art deco|wpa|victorian|1890|19th|engrav",
        {"typography": "period display type, letterpress or lithographic lettering",
         "texture": "aged paper, lithograph or silkscreen ink", "mood": "classic, crafted, historic"}),
}

EVENTS = {
    "Club & Rave": r"\b(club|rave|dj|djs|line-?up|good room|dante'?s|hifi|techno|house music|disco|all-?nighter|soundsystem|club night|bpm|b2b|foam party|dance party|decks|cdjs?|dancing|dancefloor|sound ?system|ravers?|names|line-?up)\b|\b(2[2-3]|0[0-4])[:.h]\d\d\b",
    "Live Music": r"\b(jazz|concert|gig|tour|festival|orchestra|band|live|radio|album|ensemble|music|folk)\b",
    "Food & Drink": r"\b(dinner|supper|wine|food|chef|tea|tea party|cocktails?|bbq|grill|brunch|caf[eé]|rum shack|tasting|farm-to-table|tacos|bev)\b",
    "Art & Talks": r"\b(exhibition|gallery|museum|talks?|lectures?|book|books|reading|poetry|symposium|workshops?|biennial|art|arts|design|launch|speaker|seminar|zine|craft|knit|campus|film|films|screening|cinema|theat(?:re|er)|documentary|filmmaking|conference|open day|open campus|panel|in conversation|studio|archive|activist)\b",
    "Markets & Pop-ups": r"\b(market|pop-?up|sample sale|sale|fair|swap|vendors?|emporium|stores?|shoppe)\b",
    "Parties & Celebrations": r"\b(birthday|holiday|christmas|xmas|nye|new year|invite|invited|ball|celebrat\w*|party|carnival|halloween|wedding|anniversar\w*|aniversario)\b",
}
EVENT_ORDER = ["Club & Rave", "Parties & Celebrations", "Food & Drink", "Art & Talks", "Live Music", "Markets & Pop-ups"]
ERAS = ["Now", "Y2K", "Retro", "Vintage"]  # 2015+, 1995-2014, 1960-94, pre-1960
ERA_LABEL = {"Now": "Now (2015+)", "Y2K": "Y2K (1995–2014)", "Retro": "Retro (1960–94)", "Vintage": "Vintage (pre-1960)"}

_CAT_TO_EVENT = {  # old fine-grained categories -> condensed
    "rave": "Club & Rave", "club night": "Club & Rave", "disco": "Club & Rave", "dance": "Club & Rave",
    "party": "Parties & Celebrations", "ball": "Parties & Celebrations", "carnival": "Parties & Celebrations",
    "dinner": "Food & Drink", "supper club": "Food & Drink",
    "concert": "Live Music", "festival": "Live Music", "experimental music": "Live Music", "performance": "Live Music",
    "exhibition": "Art & Talks", "exhibition opening": "Art & Talks", "salon": "Art & Talks", "book club": "Art & Talks",
    "lecture": "Art & Talks", "workshop": "Art & Talks", "reading": "Art & Talks",
    "market": "Markets & Pop-ups", "fair": "Markets & Pop-ups",
}


def _text(r: dict) -> str:
    v = r.get("visual") or {}
    o = v.get("observed") or {}
    bits = [(r.get("triage") or {}).get("note"), r.get("title"), v.get("era_look"), v.get("distinctive"),
            " ".join(v.get("aesthetics") or []), " ".join((v.get("inferred") or {}).get("movements") or [])]
    for k in ("typography", "texture", "technique", "motifs", "mood"):
        x = o.get(k)
        bits.append(" ".join(x) if isinstance(x, list) else x)
    bits.append(o.get("composition"))
    return " ".join(str(b) for b in bits if b).lower()


def era_of(r: dict) -> tuple[str, bool]:
    """(era, inferred). Uses the recorded year when present; otherwise reads the look."""
    y = r.get("year")
    if isinstance(y, int):
        return ("Now" if y >= 2015 else "Y2K" if y >= 1995 else "Retro" if y >= 1960 else "Vintage"), False
    t = _text(r)
    m = re.search(r"\b(19[3-9]\d|20[0-2]\d)\b", t)
    if m:
        return era_of({"year": int(m.group(1))})[0], True
    if re.search(r"\b(90s|1990s|y2k|00s)\b", t):
        return "Y2K", True
    if re.search(r"\b(60s|70s|80s)\b", t):
        return "Retro", True
    return ("Now" if r.get("private_review") else "Vintage"), True


def aesthetics_of(r: dict, era: str) -> list[str]:
    t = _text(r)
    scored = []
    for name, (pat, _) in AESTHETICS.items():
        n = len(re.findall(pat, t))
        if name == "Vintage" and era == "Vintage":
            n += 3
        if n:
            scored.append((n, name))
    scored.sort(key=lambda x: -x[0])
    out = [n for _, n in scored[:2]]
    if era == "Vintage" and "Vintage" not in out:
        out = (out[:1] + ["Vintage"])
    if not out:
        out = ["Bold Type"]
    return out


def event_of(r: dict) -> str:
    if r.get("event_override") in EVENTS:  # curator's call wins over keyword guessing
        return r["event_override"]
    t = _text(r)
    for name in ("Markets & Pop-ups", "Food & Drink", "Club & Rave", "Art & Talks", "Live Music",
                 "Parties & Celebrations"):  # specific event words first, generic "party" last
        if re.search(EVENTS[name], t):
            return name
    c = (r.get("event_category") or r.get("category_hint") or "").lower()
    return _CAT_TO_EVENT.get(c, "Parties & Celebrations")


def classify(r: dict) -> dict:
    era, inferred = era_of(r)
    aes = aesthetics_of(r, era)
    return {"aesthetics": aes, "event": event_of(r), "era": era, "era_inferred": inferred,
            "recipe": AESTHETICS[aes[0]][1]}


JUNK_TITLE = re.compile(r"(?i)^(untitled|image|instagram|\(\d+\) instagram|pin on\b.*|screenshot.*|img[_ -]?\d+.*|"
                        r"[0-9a-f-]{16,}|.*\.(jpe?g|png|webp|gif)(\?.*)?|\d{6,}_.*|.*efg=.*|download.*|edgar|original_.*|collection \\|.*)$")


def junk_title(t: str | None) -> bool:
    return not t or bool(JUNK_TITLE.match(t.strip())) or len(t) > 90


def short_title(r: dict) -> str:
    """Display title: source title, else the name we read off the flyer (text before ':')."""
    if r.get("title") and not junk_title(r["title"]):
        return r["title"]
    note = (r.get("triage") or {}).get("note") or ""
    head = note.split(":", 1)[0] if ":" in note else note.split(",", 1)[0]
    head = head.strip()
    return (head[:1].upper() + head[1:60]) if head else "Untitled"
