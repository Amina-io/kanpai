"""Merge the Remix Studio vision pass (tags/remix/*.json) into the manifest as `remix_dna`.

    .venv/bin/python tag.py sheets --mode detail --published   # sheets of live flyers lacking visual DNA
    (Claude reads the sheets and writes tags/remix/rNN.json keyed "<sheet>:<position>")
    .venv/bin/python remix_import.py

Kept apart from `visual` on purpose: taxonomy.classify() reads `visual`, so storing
these observations there would silently re-classify live flyers (aesthetic, era).
`remix_dna` feeds only the element-level Visual DNA, related flyers and alt text.
AI-suggested, observation only: never sets factual fields or rights.
"""
from __future__ import annotations

import json

from common import ROOT, TAGS, WORK, load_manifest, log, now, save_manifest

KEYS = {"t": "typography", "c": "composition", "ct": "composition_traits", "h": "hierarchy", "d": "density",
        "x": "texture", "q": "technique", "i": "imagery", "m": "motifs", "o": "mood", "f": "format"}


def main():
    index = json.loads((WORK / "sheets" / "detail-index.json").read_text())
    mf = load_manifest()
    m = mf["records"]
    n = 0
    for f in sorted((TAGS / "remix").glob("r*.json")):
        for key, t in json.loads(f.read_text()).items():
            sheet, pos = key.split(":")
            rid = index[f"detail-{sheet}"][int(pos) - 1]
            r = m[rid]
            r["remix_dna"] = {
                "observed": {KEYS[k]: v for k, v in t.items() if k in KEYS},
                "inferred": {"movements": t.get("v") or []},
                "why": t.get("w"), "distinctive": t.get("w"),
                "ai_suggested": True, "tagged_at": now(), "source": f"tags/remix/{f.name}",
            }
            if not r.get("alt_text") and t.get("a"):
                r["alt_text"] = t["a"]
            n += 1
    save_manifest(mf)
    log(f"remix_dna imported for {n} records", "tag")
    print(f"remix_dna: {n} records")


if __name__ == "__main__":
    main()
