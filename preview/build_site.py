"""Build index.html (Direction B) from the v1 page in preview/base-v1.html.
Keeps every section, form and script below the hero; swaps the identity,
hero, problem section and type system. Re-run after editing this file."""
import re, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
s = (ROOT / 'preview' / 'base-v1.html').read_text()

PIN = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="M12 21s-7-6.1-7-11.5a7 7 0 0 1 14 0C19 14.9 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/></svg>'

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

HERO = f'''<section class="hx hxb" aria-labelledby="hero-title">
  <div class="frame">
    <h1 id="hero-title">
      <span class="big rv">Good things happen</span>
      <span class="sub rv" style="--d:.08s">when people <em>get together.</em></span>
    </h1>
    <div class="kstage">
      <div class="flyer rv" style="--d:.14s">
        <p class="lede"><b>Kanpai connects real-world communities with sponsors who want to reach them.</b> From hack nights and salons to book clubs and supper clubs, we’re making good gatherings easier to fund.</p>
        <div class="ctas">
          <button class="btn primary" type="button" data-open="sponsor">Find communities to sponsor</button>
          <button class="btn outline" type="button" data-open="host">Get sponsored</button>
        </div>
        <p class="launch">{PIN}Launching in San Francisco. Coming to more cities soon.</p>
      </div>
      <div class="table" data-depth-root>
        <figure class="pr p1" data-depth="6"><img src="assets/e2.jpg" alt="Two people reading paperbacks side by side at a book club" width="900" height="1165" style="object-position:50% 45%"><figcaption>Book clubs</figcaption></figure>
        <figure class="pr p2" data-depth="11"><img src="assets/e1.jpg" alt="Two people talking over laptops at a hack night" width="900" height="1165" style="object-position:50% 12%"><figcaption>Hack nights</figcaption></figure>
        <figure class="pr p3" data-depth="15"><img src="assets/e5.jpg" alt="Two friends jogging together at a run club" width="900" height="1164" style="object-position:50% 45%"><figcaption>Run clubs</figcaption></figure>
        <span class="tape s t1" aria-hidden="true"></span><span class="tape c t2" aria-hidden="true"></span>
        <div class="sculpt" aria-hidden="true"><img src="assets/flower-pearl-sm.webp" alt="" width="373" height="353"></div>
      </div>
    </div>
  </div>
</section>'''

WHY = '''<section class="why" id="why" aria-labelledby="why-title">
  <figure><img src="assets/e3.jpg" alt="Friends piled on the floor reading together at a reading party" width="900" height="1165" loading="lazy"></figure>
  <div class="copy">
    <h2 id="why-title" class="rv">We’ve never been more connected. <span>So why aren’t we together?</span></h2>
    <dl class="nums">
      <div class="rv"><dt>20 min</dt><dd>a day is how long the average American spends with friends in person, down from an hour in 2003.<cite>U.S. Surgeon General, <a href="https://www.hhs.gov/sites/default/files/sg-social-connection-graphic-trends.pdf" target="_blank" rel="noopener">Social Connection advisory</a>, 2023</cite></dd></div>
      <div class="rv" style="--d:.06s"><dt>$524B</dt><dd>of 2025 ad spend is forecast to go to just three companies: Alphabet, Amazon and Meta.<cite>WARC <a href="https://www.mediaweek.com.au/data/global-ad-market-forecast-upgraded-as-social-media-spend-surges" target="_blank" rel="noopener">Global Ad Forecast</a>, Sept 2025</cite></dd></div>
      <div class="rv" style="--d:.12s"><dt>88%</dt><dd>of people trust recommendations from people they know more than any other kind of advertising.<cite><a href="https://finance.yahoo.com/news/comes-building-trust-consumers-brands-202140805.html" target="_blank" rel="noopener">Nielsen Trust in Advertising</a>, 2021</cite></dd></div>
    </dl>
    <p class="turn rv">Hosts already have the room and the trust, but they often pay for it out of their own pockets. Kanpai lets brands fund those gatherings directly, <b>so the money follows the people.</b></p>
  </div>
</section>'''

FOOT = '''<nav aria-label="Kanpai elsewhere" class="social">
    <a href="https://www.instagram.com/kanpaievents/" target="_blank" rel="noopener"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5.5" fill="none" stroke="currentColor" stroke-width="1.8"/><circle cx="12" cy="12" r="4.2" fill="none" stroke="currentColor" stroke-width="1.8"/><circle cx="17.4" cy="6.6" r="1.2" fill="currentColor"/></svg><span>Instagram</span></a>
    <a href="https://x.com/kanpaievents" target="_blank" rel="noopener"><svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M17.75 3h3.07l-6.7 7.66L22 21h-6.17l-4.83-6.32L5.47 21H2.4l7.17-8.2L2 3h6.33l4.37 5.77L17.75 3Zm-1.08 16.17h1.7L7.4 4.74H5.58l11.09 14.43Z"/></svg><span>@kanpaievents</span></a>
    <a href="https://amina-io.com" target="_blank" rel="noopener">amina-io.com</a>
  </nav>'''

JS_B = '''<script>{const t=document.querySelector("[data-depth-root]"),w=document.querySelector(".why figure img");
const ok=!matchMedia("(prefers-reduced-motion: reduce)").matches;
if(t&&ok&&matchMedia("(pointer:fine)").matches){const items=[...t.querySelectorAll("[data-depth]")];let raf=0;const h=t.closest(".hxb");
h.addEventListener("pointermove",e=>{cancelAnimationFrame(raf);raf=requestAnimationFrame(()=>{const r=t.getBoundingClientRect(),x=(e.clientX-r.left)/r.width-.5,y=(e.clientY-r.top)/r.height-.5;
items.forEach(i=>{const d=+i.dataset.depth;i.style.setProperty("--px",(x*-d).toFixed(1)+"px");i.style.setProperty("--py",(y*-d*.7).toFixed(1)+"px")})})});
h.addEventListener("pointerleave",()=>items.forEach(i=>{i.style.removeProperty("--px");i.style.removeProperty("--py")}))}
if(w&&ok){const f=()=>{const r=w.parentNode.getBoundingClientRect(),p=(r.top+r.height/2-innerHeight/2)/innerHeight;w.style.setProperty("--wy",(p*-18).toFixed(1)+"px")};addEventListener("scroll",()=>requestAnimationFrame(f),{passive:true});f()}}</script>'''

# head: self-hosted fonts only, new stylesheet
s = re.sub(r'<link rel="preconnect"[^>]*>\n', '', s)
s = re.sub(r'<link href="https://fonts.googleapis.com[^>]*>\n', '', s)
s = s.replace('</head>', '<link rel="stylesheet" href="css/kanpai.css">\n</head>', 1)
s = s.replace('content="The Kanpai flower and wordmark on soft lime"', 'content="The Kanpai flower and wordmark on citron"')
s = s.replace('https://kanpai.events/og-image.png', 'https://kanpai.events/og-image.png?v=2')
# identity
s = re.sub(r'<div class="intro".*?</div>\n</div>\n', INTRO, s, count=1, flags=re.S)
s = re.sub(r'<img class="wmk" data-v="horizontal-mono" src="brand/kanpai-logo-primary.svg" alt="Kanpai"[^>]*>',
           '<img src="brand/v2/kanpai-lockup-horizontal.svg" alt="Kanpai" height="26">', s)
s = s.replace('<img class="lockup rv wmk" data-v="vertical-mono" src="brand/kanpai-lockup-vertical-mono.svg" alt="">',
              '<img class="lockup rv" src="brand/v2/kanpai-lockup-stacked.svg" alt="">')
# hero, then the new problem section replaces rooms + problem
s = re.sub(r'<section class="hero".*?</section>', HERO, s, count=1, flags=re.S)
s = re.sub(r'<section class="sec rule" id="rooms".*?</section>\n\n?<section class="sec problem rule".*?</section>', WHY, s, count=1, flags=re.S)
s = re.sub(r'<nav aria-label="Footer">.*?</nav>', FOOT, s, count=1, flags=re.S)
s = s.replace('<img src="assets/e4.jpg" alt="">', '<img src="assets/e1.jpg" alt="" style="object-position:50% 15%">')
# no eyebrow labels anywhere
s = re.sub(r'<span class="label[^"]*">[^<]*</span>', '', s)
# drop the old wordmark switcher; add hero/why interactions
s = re.sub(r'\n<div class="wsw".*?</script>\n', '\n', s, count=1, flags=re.S)
s = s.replace('</body>', JS_B + '\n</body>', 1)
assert 'class="hx hxb"' in s and 'id="why"' in s and 'k-intro' in s and 'formspree' in s
(ROOT / 'index.html').write_text(s)
print('index.html', len(s))
