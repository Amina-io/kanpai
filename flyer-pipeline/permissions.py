"""Batch-record documented permissions / licences, instead of clicking through the review UI.

    .venv/bin/python permissions.py template            # -> permissions.csv (approved flyers still unlicensed)
    # fill in rights + evidence for the rows you actually have, delete or leave blank the rest
    .venv/bin/python permissions.py import permissions.csv
    .venv/bin/python build.py                           # those flyers now show their image

Columns: id, title, source_url, rights, evidence, designer, credit_line
  rights   : creator_permission | licensed | owned | public_domain | cc0 | cc-by | cc-by-sa
  evidence : REQUIRED. Where the permission or licence lives, e.g. "IG DM from @goodroom 2026-12-10",
             "email from designer 2026-12-11", or a licence URL. Rows without evidence are skipped.
Rows with a blank rights cell are ignored, so a half-filled sheet is fine.
"""
from __future__ import annotations

import csv
import sys
from datetime import datetime, timezone

from common import PUBLISHABLE_RIGHTS, ROOT, load_manifest, save_manifest
from taxonomy import short_title

COLS = ["id", "title", "source_url", "rights", "evidence", "designer", "credit_line"]


def template(path="permissions.csv"):
    m = load_manifest()
    rows = [r for r in m["records"].values()
            if r.get("curation") == "approved" and not r.get("rights_verified")]
    with open(ROOT / path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLS)
        for r in rows:
            w.writerow([r["id"], short_title(r), r.get("source_url") or "", "", "",
                        r.get("designer") or "", r.get("credit_line") or ""])
    print(f"wrote {len(rows)} rows -> {ROOT / path}")


def import_csv(path):
    m = load_manifest()
    recs = m["records"]
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    done, skipped = 0, []
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            rid, rights = (row.get("id") or "").strip(), (row.get("rights") or "").strip()
            evidence = (row.get("evidence") or "").strip()
            if not rights:
                continue
            if rid not in recs:
                skipped.append((rid, "unknown id")); continue
            if rights not in PUBLISHABLE_RIGHTS:
                skipped.append((rid, f"rights '{rights}' is not publishable")); continue
            if not evidence:
                skipped.append((rid, "no evidence given")); continue
            r = recs[rid]
            r.setdefault("human_edits", []).append(
                {"field": "rights", "from": r.get("rights"), "to": rights, "at": now, "via": "permissions.py"})
            r["rights"], r["permission_ref"] = rights, evidence
            for k in ("designer", "credit_line"):
                if (row.get(k) or "").strip():
                    r[k] = row[k].strip()
            r["rights_verified"], r["rights_verified_at"], r["reviewed_at"] = True, now, now
            done += 1
    save_manifest(m)
    print(f"recorded {done} permissions; skipped {len(skipped)}")
    for rid, why in skipped[:20]:
        print(f"  {rid}: {why}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "template":
        template(*(sys.argv[2:3]))
    elif cmd == "import" and len(sys.argv) > 2:
        import_csv(sys.argv[2])
    else:
        print(__doc__)
