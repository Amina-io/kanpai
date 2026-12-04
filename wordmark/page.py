"""Build the local comparison page: wordmark/index.html"""
import json, os
HERE = os.path.dirname(__file__)
M = json.load(open(os.path.join(HERE, 'out', 'wordmarks.json')))

DIRS = [
    ('A', 'Sculptural Grotesk', 'kanpai',
     'Heavy lowercase with squared, superelliptic bowls. Every stem top is cut on the same rising angle, so the word reads as one forward gesture. The i’s dot is a single petal from the flower.',
     ['Rising terminal cut on k, a, n, p, a, i (and mirrored on the p descender)',
      'Notched joins where bowls and arches meet the stems',
      'k: arm and leg pulled from one wedge, no curl',
      'Recognizable letter: the a'],
     'Most robust at small sizes. Closest to “international cultural brand” and the safest choice for a sticky nav.'),
    ('B', 'Experimental Display', 'KANPAI',
     'Wide capitals with hard thick/thin contrast and no serifs. The A is a round arch, never a point. The N’s right stroke is also the P’s stem: a single NP ligature.',
     ['Round-arch A with a stress that swells from left to right',
      'NP ligature: one shared hairline stem',
      'Contrast flips letter to letter (thick K stem, hairline P stem), which gives the word its rhythm',
      'Recognizable letters: A and the NP pair'],
     'Most poster-like and most “record label”. The hairlines get thin below about 20px tall, so the nav would need a slightly heavier cut.'),
    ('C', 'Soft Modernist', 'Kanpai',
     'Even-weight strokes in mixed case. Each stem has one softened top-left corner and is otherwise square. The n has a square left shoulder and a wide round right one. The bowls tilt a few degrees in opposite directions.',
     ['Softened top-left corner on every stem, the one irregularity repeated through the word',
      'Asymmetric n: square shoulder on the left, wide curve on the right',
      'The a leans back and the p leans forward',
      'Recognizable letter: the n'],
     'Warmest and most tactile, and it pairs most naturally with the soft flower. It is also the closest of the three to clean tech typography, so the n has to carry the personality.'),
]

CSS = r"""
@font-face{font-family:"Instrument Serif";src:url(fonts/InstrumentSerif-Regular.woff2) format("woff2")}
@font-face{font-family:"Instrument Serif";src:url(fonts/InstrumentSerif-Italic.woff2) format("woff2");font-style:italic}
:root{--por:#FAF9F6;--ink:#232323;--muted:#6b6763;--line:rgba(35,35,35,.12);--serif:"Instrument Serif",Georgia,serif;--sans:"Inter Tight",ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;--mono:ui-monospace,"SFMono-Regular",Menlo,monospace}
*{box-sizing:border-box}
body{margin:0;background:var(--por);color:var(--ink);font:15px/1.5 var(--sans);-webkit-font-smoothing:antialiased}
.wrap{max-width:1240px;margin:0 auto;padding:0 28px}
.lab{font:500 11px/1 var(--mono);letter-spacing:.12em;text-transform:uppercase;color:var(--muted)}
header.top{padding:56px 0 28px;border-bottom:1px solid var(--line)}
header.top h1{font:400 clamp(40px,5vw,64px)/1 var(--serif);margin:14px 0 12px;letter-spacing:-.01em}
header.top p{max-width:46em;color:#3b3937;margin:0}
.glance{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;padding:28px 0 8px}
.glance a{display:flex;flex-direction:column;gap:18px;padding:22px;border:1px solid var(--line);border-radius:18px;text-decoration:none;color:inherit;background:#fff;transition:box-shadow .2s}
.glance a:hover{box-shadow:0 12px 32px -14px rgba(35,35,35,.25)}
.glance img{height:46px;align-self:flex-start;max-width:100%}
.glance .tiny{display:flex;gap:18px;align-items:center}
.glance .tiny img{height:14px}
.glance .tiny img+img{height:10px}
section.dir{padding:72px 0 24px;border-bottom:1px solid var(--line)}
.dhead{display:grid;grid-template-columns:1.1fr 1fr;gap:28px 48px;align-items:start;margin-bottom:28px}
.dhead h2{font:400 clamp(36px,4.2vw,54px)/1 var(--serif);margin:12px 0 0}
.dhead h2 em{font-style:italic}
.dhead p{margin:0 0 10px;color:#3b3937}
.dhead ul{margin:0;padding-left:18px;color:#3b3937}
.dhead li{margin:3px 0}
.verdict{font-size:14px;color:var(--muted);border-left:2px solid var(--ink);padding-left:12px;margin-top:14px}
.grid{display:grid;grid-template-columns:repeat(2,1fr);gap:16px}
.tile{position:relative;border-radius:22px;border:1px solid var(--line);background:#fff;min-height:300px;display:grid;place-items:center;padding:56px 40px 40px;overflow:hidden}
.tile .lab{position:absolute;top:18px;left:20px}
.tile.ink{background:var(--ink);border-color:var(--ink)}
.tile.ink .lab{color:rgba(250,249,246,.55)}
.tile.wide{grid-column:span 2;min-height:360px}
.tile.wide img{width:min(78%,820px)}
.vert img{width:min(64%,330px)}
.mono{display:flex;flex-direction:column;align-items:center;gap:34px}
.mono .row{display:flex;align-items:center;gap:40px;flex-wrap:wrap;justify-content:center}
.mono .v{width:150px}
.mono .h{height:40px}
.mono .s{height:16px}
.navmock{width:100%;align-self:start;margin-top:8px}
.bar{display:flex;align-items:center;justify-content:space-between;height:72px;padding:0 24px;border:1px solid var(--line);border-radius:16px;background:rgba(250,249,246,.9)}
.bar img{height:30px;max-width:46%;object-fit:contain;object-position:left}
.bar nav{white-space:nowrap}
.bar nav{display:flex;align-items:center;gap:24px;font-size:14px;color:#3b3937}
.bar .btn{background:var(--ink);color:var(--por);border-radius:999px;padding:10px 16px;font-weight:600;font-size:13px}
.navmock .hero{padding:34px 8px 0;font:400 40px/1.04 var(--serif);max-width:12em}
.navmock .hero em{font-style:italic}
.phones{display:flex;flex-wrap:nowrap!important;gap:18px;align-items:flex-start;justify-content:center;flex-wrap:wrap}
.phone{width:206px;height:400px;border-radius:38px;border:9px solid #1b1b1b;background:var(--por);overflow:hidden;box-shadow:0 20px 40px -22px rgba(0,0,0,.45)}
.phone .pb{display:flex;align-items:center;justify-content:space-between;height:54px;padding:0 14px;border-bottom:1px solid var(--line)}
.phone .pb img{height:19px}
.phone .pb span{background:var(--ink);color:var(--por);border-radius:999px;padding:7px 11px;font:600 10px/1 var(--sans)}
.phone .ph{padding:20px 14px;font:400 26px/1.04 var(--serif)}
.phone .ph em{font-style:italic}
.phone .ph small{display:block;font:13px/1.45 var(--sans);color:#3b3937;margin-top:12px}
.phone.splash{display:grid;place-items:center;background:var(--ink)}
.phone.splash img{width:124px}
.card{width:100%;max-width:520px;border:1px solid #cfd9de;border-radius:16px;overflow:hidden;background:#fff;font-family:ui-sans-serif,system-ui,sans-serif}
.card img{display:block;width:100%;aspect-ratio:1200/630}
.card div{padding:10px 14px 12px;border-top:1px solid #cfd9de}
.card b{display:block;font-size:15px;font-weight:600;color:#0f1419}
.card span{font-size:13px;color:#536471}
.socialwrap{display:flex;flex-direction:column;gap:16px;width:100%;align-items:center}
.avatars{display:flex;gap:16px;align-items:center}
.avatars img{width:54px;height:54px;border-radius:50%;border:1px solid var(--line)}
.alts{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;width:100%;max-width:520px}.alts figure{margin:0}.alts img{width:100%;border-radius:6px;border:1px solid var(--line);display:block}.alts figcaption{font-size:11px;color:var(--muted);margin-top:5px}
.note{font-size:12px;color:var(--muted)}
.avatars img.fav{width:24px;height:24px;border-radius:6px}
footer{padding:40px 0 80px;color:var(--muted);font-size:13px}
@media (max-width:820px){.glance,.grid,.dhead{grid-template-columns:1fr}.tile.wide{grid-column:auto}}
"""


def section(key, name, word, desc, notes, verdict):
    p = f'out/{key}/'
    lis = ''.join(f'<li>{n}</li>' for n in notes)
    return f'''
<section class="dir" id="dir-{key}">
 <div class="wrap">
  <div class="dhead">
   <div><span class="lab">Direction {key}</span><h2>{name}</h2></div>
   <div><p>{desc}</p><ul>{lis}</ul><p class="verdict">{verdict}</p></div>
  </div>
  <div class="grid">
   <div class="tile wide"><span class="lab">Wordmark alone</span><img src="{p}kanpai-wordmark.svg" alt="Kanpai wordmark, direction {key}"></div>
   <div class="tile vert"><span class="lab">Flower above wordmark</span><img src="{p}kanpai-lockup-vertical-primary.svg" alt=""></div>
   <div class="tile ink vert"><span class="lab">Ink background</span><img src="{p}kanpai-lockup-vertical-reverse.svg" alt=""></div>
   <div class="tile"><span class="lab">Monochrome</span>
     <div class="mono"><img class="v" src="{p}kanpai-lockup-vertical-mono.svg" alt="">
       <div class="row"><img class="h" src="{p}kanpai-lockup-horizontal-mono.svg" alt=""><img class="s" src="{p}kanpai-lockup-horizontal-mono.svg" alt=""></div></div></div>
   <div class="tile"><span class="lab">Horizontal navigation lockup</span>
     <div class="navmock"><div class="bar"><img src="{p}kanpai-lockup-horizontal-primary.svg" alt=""><nav><span>For sponsors</span><span>For hosts</span><span class="btn">Join Kanpai</span></nav></div>
     <div class="hero">Good things happen when people <em>get together.</em></div></div></div>
   <div class="tile"><span class="lab">Mobile scale</span>
     <div class="phones">
      <div class="phone"><div class="pb"><img src="{p}kanpai-lockup-horizontal-primary.svg" alt=""><span>Join</span></div>
       <div class="ph">Good things happen when people <em>get together.</em><small>Kanpai connects real-world communities with sponsors who want to reach them.</small></div></div>
      <div class="phone splash"><img src="{p}kanpai-lockup-vertical-reverse.svg" alt=""></div>
     </div></div>
   <div class="tile"><span class="lab">Social sharing preview</span>
     <div class="socialwrap"><div class="card"><img src="out/og-{key}-lime.png" alt=""><div><span>kanpai.events</span><b>Kanpai — Real-World Communities, Sponsored</b><span>Good things happen when people get together.</span></div></div>
     <div class="alts"><figure><img src="out/og-{key}-lime.png" alt=""><figcaption>#E8F5BB · current</figcaption></figure><figure><img src="out/og-{key}-citron.png" alt=""><figcaption>Citron</figcaption></figure><figure><img src="out/og-{key}-ink.png" alt=""><figcaption>Ink</figcaption></figure><figure><img src="out/og-{key}-sea.png" alt=""><figcaption>Sea Glass</figcaption></figure></div>
     <div class="avatars"><img src="apple-touch-icon.png" alt=""><img class="fav" src="favicon.svg" alt=""><small class="note">Profile icon and favicon stay the flower</small></div></div></div>
  </div>
 </div>
</section>'''


def glance(key, name, *_):
    p = f'out/{key}/'
    return (f'<a href="#dir-{key}"><span class="lab">{key} — {name}</span>'
            f'<img src="{p}kanpai-wordmark.svg" alt="">'
            f'<div class="tiny"><img src="{p}kanpai-lockup-horizontal-primary.svg" alt=""><img src="{p}kanpai-wordmark.svg" alt=""></div></a>')


html = f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Kanpai — Wordmark explorations</title><link rel="icon" href="favicon.svg" type="image/svg+xml">
<style>{CSS}</style></head><body>
<header class="top"><div class="wrap">
 <span class="lab">Kanpai — final wordmark art direction · round 1</span>
 <h1>Three lettering systems</h1>
 <p>Each wordmark is drawn from scratch as editable vector outlines, with no font underneath. They are three separate letter systems, not three versions of one typeface. The flower stays as its own symbol, and every treatment still reads in flat ink with no colour or motion.</p>
 <div class="glance">{''.join(glance(*d) for d in DIRS)}</div>
</div></header>
{''.join(section(*d) for d in DIRS)}
<footer><div class="wrap">Files: wordmark/out/&lt;A|B|C&gt;/ (wordmark, reverse, vertical and horizontal lockups in primary, reverse and mono) and out/og-&lt;A|B|C&gt;.png. Glyph source: wordmark/glyphs.py.</div></footer>
</body></html>'''
open(os.path.join(HERE, 'index.html'), 'w').write(html)
print('ok')
