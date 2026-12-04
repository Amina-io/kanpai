"""Build hero-a.html / hero-b.html from index.html: new nav lockup, new
opening animation, new hero. Everything below the hero is untouched."""
import re, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
src = (ROOT / 'index.html').read_text()

PIN = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="M12 21s-7-6.1-7-11.5a7 7 0 0 1 14 0C19 14.9 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/></svg>'
CTAS = '''<button class="btn primary" type="button" data-open="sponsor">Find communities to sponsor</button>
        <button class="btn outline" type="button" data-open="host">Get sponsored</button>'''
LEDE = 'Kanpai connects real-world communities with sponsors who want to reach them. From hack nights and salons to book clubs and supper clubs, we’re making good gatherings easier to fund.'

INTRO = '''<div class="k-intro" aria-hidden="true" onclick="this.style.display='none';document.documentElement.classList.remove('intro-on')">
  <div class="lk">
    <div class="bloom">
      <img class="pt tl" src="assets/petal-tl.webp" alt=""><img class="pt tr" src="assets/petal-tr.webp" alt="">
      <img class="pt bl" src="assets/petal-bl.webp" alt=""><img class="pt br" src="assets/petal-br.webp" alt="">
      <span class="glint"></span>
    </div>
    <img class="iw" src="brand/v2/kanpai-wordmark.svg" alt="">
  </div>
</div>
'''

HERO_A = f'''<section class="hx hxa" aria-labelledby="hero-title">
  <div class="frame">
    <h1 id="hero-title" class="rv">
      <span class="l1">Good things</span>
      <span class="l2">happen when</span>
      <span class="l3">people <em>get together</em><span class="dot" aria-hidden="true"></span></span>
    </h1>
    <figure class="sculpt" aria-hidden="true"><img src="assets/flower-pearl.webp" alt="" width="746" height="706" fetchpriority="high"><span class="light"></span></figure>
    <svg class="curve" viewBox="0 0 640 220" aria-hidden="true"><path d="M4 200 C 120 40, 300 10, 420 70 S 600 210, 636 120"/></svg>
    <figure class="print rv" style="--d:.2s"><span class="tape" aria-hidden="true"></span><img src="assets/temp/photo-dinner-laugh.jpg" alt="Two friends laughing across a candlelit supper club table" width="390" height="492"><figcaption>Supper clubs</figcaption></figure>
    <div class="copy rv" style="--d:.12s">
      <p class="lede">{LEDE}</p>
      <div class="ctas">
        {CTAS}
      </div>
      <p class="launch">{PIN}Launching in San Francisco. Coming to more cities soon.</p>
    </div>
    <svg class="plus" viewBox="0 0 18 18" aria-hidden="true"><path d="M9 0v18M0 9h18" stroke="currentColor" stroke-width="1.2"/></svg>
    <span class="side" aria-hidden="true">Launching in San Francisco</span>
  </div>
</section>'''

HERO_B = f'''<section class="hx hxb" aria-labelledby="hero-title">
  <div class="frame">
    <h1 id="hero-title">
      <span class="big rv">Good things happen</span>
      <span class="sub rv" style="--d:.08s"><span class="hrule" aria-hidden="true"></span>when people <em>get together.</em></span>
    </h1>
    <div class="kstage">
      <div class="flyer rv" style="--d:.14s">
        <svg class="stamp" viewBox="0 0 100 100" aria-hidden="true"><use href="#kx"/></svg>
        <p class="lede"><b>Kanpai connects real-world communities with sponsors who want to reach them.</b> From hack nights and salons to book clubs and supper clubs, we’re making good gatherings easier to fund.</p>
        <div class="ctas">
          {CTAS}
        </div>
        <p class="launch">{PIN}Launching in San Francisco. Coming to more cities soon.</p>
      </div>
      <div class="table" data-depth-root>
        <figure class="pr p1" data-depth="6"><img src="assets/temp/photo-supper.jpg" alt="A long candlelit supper club table of friends talking" width="388" height="244"><figcaption>Supper clubs</figcaption></figure>
        <figure class="pr p2" data-depth="10"><img src="assets/temp/photo-workshop.jpg" alt="Three people leaning over a table drawing at a creative workshop" width="484" height="308" style="object-position:40% 50%"><figcaption>Workshops</figcaption></figure>
        <figure class="pr p3" data-depth="14"><img src="assets/temp/photo-hackathon.jpg" alt="Friends gathered around a laptop at a hack night" width="415" height="244"><figcaption>Hack nights</figcaption></figure>
        <figure class="pr p4" data-depth="8"><img src="assets/temp/photo-reading.jpg" alt="A woman reading a pink paperback at a reading party" width="444" height="286" style="object-position:70% 50%"><figcaption>Reading parties</figcaption></figure>
        <img class="note" src="assets/temp/note-list.jpg" alt="Handwritten note: workshops, salons, reading parties, hackathons, dinners, art events" width="162" height="312">
        <img class="halftone" src="assets/temp/print-halftone.jpg" alt="" width="202" height="198">
        <span class="tape s t1" aria-hidden="true"></span><span class="tape c t2" aria-hidden="true"></span><span class="tape s t3" aria-hidden="true"></span>
        <div class="sculpt" aria-hidden="true"><img src="assets/flower-pearl-sm.webp" alt="" width="373" height="353"></div>
      </div>
    </div>
  </div>
  <div class="strip"><ul aria-label="Kinds of gatherings on Kanpai"><li>Reading parties</li><li>Hackathons</li><li>Salons</li><li>Supper clubs</li><li>Creative workshops</li><li>Founder dinners</li><li>Art events</li></ul></div>
</section>'''

SYMBOL_DEF = '<symbol id="kx" viewBox="0 0 100 100"><image href="brand/v2/kanpai-symbol.svg" width="100" height="100"/></symbol>'

JS_A = '''<script>{const h=document.querySelector(".hxa"),s=h&&h.querySelector(".sculpt"),p=h&&h.querySelector(".print");
if(h&&!matchMedia("(prefers-reduced-motion: reduce)").matches&&matchMedia("(pointer:fine)").matches){let raf=0;
h.addEventListener("pointermove",e=>{cancelAnimationFrame(raf);raf=requestAnimationFrame(()=>{const r=h.getBoundingClientRect(),x=(e.clientX-r.left)/r.width,y=(e.clientY-r.top)/r.height;
s.style.setProperty("--lx",(x*100).toFixed(1)+"%");s.style.setProperty("--ly",(y*100).toFixed(1)+"%");s.style.setProperty("--rot",(-6+(x-.5)*5).toFixed(2)+"deg");
p.style.setProperty("--px",((x-.5)*-10).toFixed(1)+"px");p.style.setProperty("--py",((y-.5)*-8).toFixed(1)+"px")})});
h.addEventListener("pointerleave",()=>{s.style.removeProperty("--rot");p.style.removeProperty("--px");p.style.removeProperty("--py")})}}</script>'''

JS_B = '''<script>{const t=document.querySelector("[data-depth-root]");
if(t&&!matchMedia("(prefers-reduced-motion: reduce)").matches&&matchMedia("(pointer:fine)").matches){const items=[...t.querySelectorAll("[data-depth]")];let raf=0;
t.closest(".hxb").addEventListener("pointermove",e=>{cancelAnimationFrame(raf);raf=requestAnimationFrame(()=>{const r=t.getBoundingClientRect(),x=(e.clientX-r.left)/r.width-.5,y=(e.clientY-r.top)/r.height-.5;
items.forEach(i=>{const d=+i.dataset.depth;i.style.setProperty("--px",(x*-d).toFixed(1)+"px");i.style.setProperty("--py",(y*-d*.7).toFixed(1)+"px")})})});
t.closest(".hxb").addEventListener("pointerleave",()=>items.forEach(i=>{i.style.removeProperty("--px");i.style.removeProperty("--py")}))}}</script>'''

def badge(name, other, desc):
    return (f'<aside class="rev" id="rev"><button type="button" aria-label="Hide note" onclick="this.parentNode.remove()">✕</button>'
            f'<b>Hero {name}</b>{desc} Only the hero, nav and opening animation are new; the rest of the page is unchanged until you choose. '
            f'Photos are temporary moodboard crops. <a href="{other}">See the other direction →</a></aside>'
            '<script>if(window.top!==window){var r=document.getElementById("rev");r&&r.remove()}</script>')

def build(hero, css, js, name, other, desc, out):
    s = src
    # intro: swap old intro for petal gather
    s = re.sub(r'<div class="intro".*?</div>\n</div>\n', INTRO, s, count=1, flags=re.S)
    # nav + footer + sheet logos -> compact horizontal lockup
    s = re.sub(r'<img class="wmk" data-v="horizontal-mono" src="brand/kanpai-logo-primary.svg" alt="Kanpai"[^>]*>',
               '<img src="brand/v2/kanpai-lockup-horizontal.svg" alt="Kanpai" height="26">', s)
    s = s.replace('<img class="lockup rv wmk" data-v="vertical-mono" src="brand/kanpai-lockup-vertical-mono.svg" alt="">', '<img class="lockup rv" src="brand/v2/kanpai-lockup-stacked.svg" alt="">')
    # hero
    s = re.sub(r'<section class="hero".*?</section>', hero, s, count=1, flags=re.S)
    # stylesheets after the page's own <style>
    s = s.replace('</head>', f'<link rel="stylesheet" href="preview/shared.css">\n<link rel="stylesheet" href="preview/{css}">\n</head>', 1)
    s = s.replace('<g id="ovals">', SYMBOL_DEF + '\n    <g id="ovals">', 1)
    # drop old review switcher, add badge + hero script
    s = re.sub(r'\n<div class="wsw".*?</script>\n', '\n', s, count=1, flags=re.S)
    s = s.replace('</body>', badge(name, other, desc) + '\n' + js + '\n</body>', 1)
    s = s.replace('<title>Kanpai — Real-World Communities, Sponsored</title>', f'<title>Kanpai — Hero {name} (preview)</title>')
    s = s.replace('<meta name="viewport"', '<meta name="robots" content="noindex">\n<meta name="viewport"', 1)
    (ROOT / out).write_text(s)
    print(out, len(s), 'intro' if 'k-intro' in s else 'NO INTRO', 'hero' if 'class="hx ' in s else 'NO HERO')

build(HERO_A, 'hero-a.css', JS_A, 'A · Sculptural editorial', 'hero-b.html',
      'Porcelain, an oversized stepped headline, one freestanding pearl flower that follows your cursor, one taped print.', 'hero-a.html')
build(HERO_B, 'hero-b.css', JS_B, 'B · Cultural platform', 'hero-a.html',
      'Poster-scale condensed headline, a table of overlapping candid prints, the call to action on a taped citron flyer.', 'hero-b.html')
