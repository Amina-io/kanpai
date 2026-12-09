"""Local-only page of newly collected, not-yet-screened images (Are.na, inbox).

    .venv/bin/python incoming.py   -> work/preview/flyers/incoming/index.html
Served by `serve.py --preview` at /flyers/incoming/. Never deployed: work/ is gitignored
and the publish build ignores it. Rights for everything here are unknown.
"""
import html
import os

from common import WORK, load_manifest

OUT = WORK / "preview" / "flyers" / "incoming"


def main() -> None:
    m = load_manifest()
    recs = [r for r in m["records"].values()
            if r.get("private_review") and r.get("stage") in ("collected", "tagged")
            and not r.get("duplicate_of") and r.get("curation") != "rejected"]
    recs.sort(key=lambda r: (-(r.get("triage") or {}).get("quality", 0), r.get("collected_at") or ""), reverse=False)
    OUT.mkdir(parents=True, exist_ok=True)
    link = OUT / "img"
    if not link.exists():
        os.symlink(WORK / "img", link)
    cards = []
    for r in recs:
        ch = (r.get("discovery_query") or "").split(":", 1)[-1]
        q = (r.get("triage") or {}).get("quality")
        badge = f'<b class="q">★{q}</b>' if q else ""
        cards.append(
            f'<a href="{html.escape(r.get("source_url") or "#")}" target="_blank" rel="noopener">'
            f'<img loading="lazy" src="img/{r["id"]}-480.webp" alt="">'
            f'<span>{badge}{html.escape(ch)}</span></a>')
    page = f"""<!doctype html><meta charset="utf-8"><meta name="robots" content="noindex">
<title>Incoming · {len(recs)} Are.na references · Flyer Archive</title>
<style>
body{{margin:0;background:#111;color:#eee;font:13px/1.4 ui-monospace,Menlo,monospace}}
header{{position:sticky;top:0;background:#111e;padding:14px 20px;border-bottom:1px solid #333;z-index:2}}
h1{{margin:0;font:600 20px system-ui}} p{{margin:4px 0 0;color:#aaa}}
main{{columns:220px;column-gap:10px;padding:14px}}
a{{display:block;break-inside:avoid;margin:0 0 10px;color:#999;text-decoration:none}}
img{{width:100%;display:block;border-radius:4px;background:#222}}
span{{display:block;padding:3px 2px;font-size:11px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}}
.q{{color:#ff0;margin-right:6px}}
</style>
<header><h1>Incoming: all {len(recs)} Are.na images</h1>
<p>Private reference · rights unknown · local only. Click an image to open its Are.na source. Yellow stars are my screening score; 4★+ flyers appear in the main gallery.</p></header>
<main>{''.join(cards)}</main>"""
    (OUT / "index.html").write_text(page)
    print(f"incoming: {len(recs)} -> {OUT / 'index.html'}")


if __name__ == "__main__":
    main()
