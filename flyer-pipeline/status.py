"""Write ../FLYER_ARCHIVE_STATUS.md from the manifest (counts are computed, never typed by hand).

    .venv/bin/python status.py
"""
from __future__ import annotations

import collections
import json
from datetime import datetime

from common import PUBLISHABLE_RIGHTS, REPO, ROOT, is_publishable, load_manifest

NOTES = ROOT / "status_notes.json"  # hand-maintained: sources researched, blockers, batch log


def main():
    m = load_manifest()["records"]
    R = list(m.values())
    notes = json.loads(NOTES.read_text()) if NOTES.exists() else {}
    by_src = collections.Counter(r["source"] for r in R)
    img = [r for r in R if r["stage"] in ("collected", "tagged") and not r.get("duplicate_of")]
    dup = [r for r in R if r.get("duplicate_of")]
    failed = [r for r in R if r.get("download_error") and r["stage"] == "discovered"]
    linkonly = [r for r in R if not r.get("download_permitted")]
    triaged = [r for r in img if r.get("triage")]
    passed = [r for r in triaged if r["triage"].get("pass")]
    tagged = [r for r in img if r.get("visual")]
    rights_doc = [r for r in img if r["rights"] in PUBLISHABLE_RIGHTS]
    verified = [r for r in img if r.get("rights_verified")]
    approved = [r for r in img if r.get("curation") == "approved"]
    ready = [r for r in R if is_publishable(r)]
    awaiting = [r for r in passed if r.get("visual") and r.get("curation") == "pending"]
    cand_ready = [r for r in awaiting if r["rights"] in PUBLISHABLE_RIGHTS]
    fail_kinds = collections.Counter((r["download_error"] or "").split(":")[0] for r in failed)

    def table(rows):
        return "\n".join(f"| {a} | {b} |" for a, b in rows)

    src_rows = []
    for s, n in sorted(by_src.items(), key=lambda t: -t[1]):
        si = [r for r in img if r["source"] == s]
        src_rows.append(f"| {s} | {n} | {sum(1 for r in R if r['source']==s and r['download_permitted'])} | {len(si)} | {sum(1 for r in si if (r.get('triage') or {}).get('pass'))} |")

    out = f"""# Flyer Archive: status

_Generated {datetime.now():%Y-%m-%d %H:%M} by `flyer-pipeline/status.py` from `manifest.json`._

## Headline counts

| Metric | Count |
|---|---|
{table([
    ("Candidates discovered", len(R)),
    ("…with a licence that permits download", sum(1 for r in R if r['download_permitted'])),
    ("…link-only (no reuse licence, NC/ND, or robots-restricted)", len(linkonly)),
    ("Images successfully collected (unique)", len(img)),
    ("Duplicates removed (exact + near)", len(dup)),
    ("Downloads failed (logged, retryable)", len(failed)),
    ("Images triaged by vision pass", len(triaged)),
    ("…passed triage (is a flyer/poster, quality ≥ 3)", len(passed)),
    ("Images fully categorised (visual DNA + prompt)", len(tagged)),
    ("Collected images with documented publishable rights (PD / CC0 / CC BY / CC BY-SA)", len(rights_doc)),
    ("Publication rights verified by a human", len(verified)),
    ("Aesthetically approved by a human", len(approved)),
    ("**Ready to publish (both gates passed)**", f"**{len(ready)}**"),
    ("Awaiting your review (categorised, rights documented, pending)", len(cand_ready)),
])}

Nothing is published until a record has **both** curator approval and human-verified rights.
"Rights documented" means the source states a public-domain status or open licence; you still confirm it in the curation UI.

## By source

| Source | Discovered | Download permitted | Collected | Passed triage |
|---|---|---|---|---|
{chr(10).join(src_rows)}

## Download failures by type

{chr(10).join(f"- {k or 'unknown'}: {v}" for k, v in fail_kinds.most_common()) or "- none"}

Full list: `flyer-pipeline/logs/ingest.log`. Retry with `.venv/bin/python ingest.py --retry-failed`.

## Collection batches

{chr(10).join(f"- {b}" for b in notes.get("batches", [])) or "- none yet"}

## Sources researched

{chr(10).join(f"- {s}" for s in notes.get("sources", []))}

## Estimated remaining work

{chr(10).join(f"- {s}" for s in notes.get("remaining", []))}

## Genuine blockers and decisions for Amina

{chr(10).join(f"- {s}" for s in notes.get("blockers", []))}

## How to run

```
cd flyer-pipeline
.venv/bin/python discover.py         # find candidates (resumable)
.venv/bin/python ingest.py           # collect permitted images (+ --retry-failed, --dir for local folders)
.venv/bin/python tag.py sheets       # contact sheets for the vision pass; tag.py import merges tags/
.venv/bin/python review.py           # curation UI  -> http://127.0.0.1:8765
.venv/bin/python build.py            # publish build -> /flyers (approved + verified only)
.venv/bin/python build.py --preview  # design preview of candidates (never deployed)
.venv/bin/python serve.py            # local site   -> http://127.0.0.1:8766/flyers/
.venv/bin/python status.py           # refresh this file
```
"""
    (REPO / "FLYER_ARCHIVE_STATUS.md").write_text(out)
    print(out.split("## By source")[0])


if __name__ == "__main__":
    main()
