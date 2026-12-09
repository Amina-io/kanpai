# Flyer Archive: status

_Generated 2026-12-09 17:20 by `flyer-pipeline/status.py` from `manifest.json`._

## Headline counts

| Metric | Count |
|---|---|
| Candidates discovered | 3265 |
| …with a licence that permits download | 3150 |
| …link-only (no reuse licence, NC/ND, or robots-restricted) | 115 |
| Images successfully collected (unique) | 2738 |
| Duplicates removed (exact + near) | 51 |
| Downloads failed (logged, retryable) | 361 |
| Images triaged by vision pass | 2738 |
| …passed triage (is a flyer/poster, quality ≥ 3) | 1944 |
| Images fully categorised (visual DNA + prompt) | 126 |
| Collected images with documented publishable rights (PD / CC0 / CC BY / CC BY-SA) | 765 |
| Publication rights verified by a human | 0 |
| Aesthetically approved by a human | 0 |
| **Ready to publish (both gates passed)** | **0** |
| Awaiting your review (categorised, rights documented, pending) | 125 |

Nothing is published until a record has **both** curator approval and human-verified rights.
"Rights documented" means the source states a public-domain status or open licence; you still confirm it in the curation UI.

## By source

| Source | Discovered | Download permitted | Collected | Passed triage |
|---|---|---|---|---|
| Are.na | 2125 | 2125 | 1973 | 1559 |
| Europeana | 733 | 733 | 495 | 154 |
| Library of Congress | 247 | 247 | 236 | 212 |
| Internet Archive | 120 | 8 | 0 | 0 |
| Art Institute of Chicago | 37 | 37 | 34 | 19 |
| Rave Preservation Project | 3 | 0 | 0 | 0 |

## Download failures by type

- ValueError: 164
- RuntimeError: 92
- HTTPError: 83
- PermissionError: 12
- UnidentifiedImageError: 10

Full list: `flyer-pipeline/logs/ingest.log`. Retry with `.venv/bin/python ingest.py --retry-failed`.

## Collection batches

- Batch 1: AIC + LoC WPA + Europeana classic discovery (647 candidates); collected 373 + earlier 48; 6 duplicates; 93 failures (403s, TLS errors, dead image hosts, too-small previews), all logged in logs/ingest.log.
- Batch 2 (your feedback: modern, real events, club, party, book club, Asia): Europeana modern pass discovered 493 more (total 1,140). Collected 326, 6 duplicates, 139 failures (dead image hosts, 403s, favicon-only 'images'), all logged.
- Vision: 765 images triaged; 126 have full Visual DNA. New this round: 1980s-2010s Spanish disco and club flyers (theme nights, costume balls, opening nights, a 2010s DJ line-up), 2000s jazz festivals, and mid-century Baltic exhibition posters. Asia pass: mostly Chinese propaganda posters, which aren't event flyers, so they were screened out.
- Batch 3 (your direction: modern, stylish, great on screens; you verify rights later): Are.na API pass over 36 public design/flyer channels (robots allows; Pinterest and Cosmos not crawled because their robots/terms forbid it). 1,973 images collected, 37 duplicates, 115 failed. All 1,973 screened by eye: 1,196 rated 4-5 as strong modern flyers. Every Are.na record is a PRIVATE REFERENCE with rights=unknown and stays unpublishable until you record a rights basis in the review UI.
- Restructure: gallery now leads with the newest Are.na work. Older archive trimmed (pre-1960 kept only if rated 5 and not French; 1960+ kept at 4+). Condensed taxonomy: 7 aesthetics (Y2K & Chrome, Vibey Gradient, Bold Type, Euro Minimal, Hand-drawn & DIY, Retro Pop, Vintage), 6 event types (Club & Rave, Parties & Celebrations, Food & Drink, Art & Talks, Live Music, Markets & Pop-ups), 4 eras (Now, Y2K, Retro, Vintage). Undated eras are judged by look and labelled that way. Preview shows 1,295 flyers.

## Sources researched

- Art Institute of Chicago API (CC0 public-domain images): USED. Only 42 public-domain works are classified 'poster'; 37 have images. Dominated by Toulouse-Lautrec (cabaret, music hall), so it skews one artist. Some IIIF image requests return 403; recorded as failures, not worked around.
- Library of Congress, WPA Poster Collection (no known restrictions; U.S. government work): USED. 247 discovered (concerts, dances, exhibitions, theatre, lectures, library and community events, 1936-1943).
- Europeana API (open-reuse filter: PD, CC0, CC BY, CC BY-SA only): USED with the public demo key. 240 discovered in batch 1, plus 493 in a second 'modern events' pass (disco, party, club night, DJ, techno, student balls, carnival, literary evenings, poetry nights, book circles, exhibition openings, dinner invitations), and an Asia pass (Japanese, Chinese, Korean, Indian, Indonesian, Shanghai, Tokyo posters) across Sweden, Estonia, Netherlands, Poland, Romania, Czech Republic and more. Mixed relevance (includes photos of buildings and events), so vision triage filters it. Some contributing institutions' servers refuse downloads (403, TLS errors, robots.txt); each is recorded as a failure.
- Internet Archive advanced search: USED for discovery. 120 flyer items found (many 1990s-2000s rave and club flyers), but 110 have no licence or a non-commercial/no-derivatives licence, so they are link-only. The 10 openly licensed items only expose small previews, so they are recorded as 'too small'.
- Rave Preservation Project: robots.txt allows the sitemap; it lists only 3 pages, recorded as link-only. No reuse licence is stated, so nothing is downloaded. Publishing these needs rights-holder permission.
- Wikimedia Commons API: NOT USED. commons.wikimedia.org/robots.txt disallows /w/ (which includes /w/api.php) for all user agents, and you asked to respect robots.txt. Commons was the best open source for contemporary rave, techno and club flyers. Options: you decide that the API etiquette policy (which explicitly permits API use) overrides robots.txt for the API, or use the Wikimedia Enterprise / dumps route.
- Openverse API: NOT USED. robots.txt disallows /v1/images/ and blocks anthropic-ai specifically. One probe query was sent before the rules were read; no results were kept. That probe surfaced a CC BY-SA 'Detroit Rave Flyers' set on Flickr (uploader 'technochick') as a lead for the Flickr route below.
- Metropolitan Museum Open Access API: endpoint returned HTTP 410 (retired/moved); not pursued.
- Cornell Digital Collections (Hip Hop flyers), People's Grateful Dead Archive: in copyright with no reuse licence; not collected. Good candidates for permission requests or link-only 'further reading'.
- Rijksmuseum, Cooper Hewitt, Flickr, Cosmos, Are.na: need API keys or accounts, or have no reuse licence; not used in this batch.
- Your decision (this session): Europeana only for new sourcing, so no Commons API and no Flickr. Asia: Japan Search's API is disallowed by robots.txt; Korea's e-museum disallows all crawlers; Asian material therefore comes through Europeana's open-reuse collections (mostly Chinese opera prints and Japanese posters held by European museums).
- Instagram and other social platforms: NOT scraped. Instagram's terms forbid automated collection, and posted flyers are in copyright by default (posting is not a licence). The route is designer outreach: ask creators to submit through the Submit-a-flyer form with permission. I can draft the outreach message.
- Modern Europeana rights caveat: much 1980s-2000s material (Dalarnas Museum, Saaremaa Museum) is marked CC0 by the holding museum. For post-1950 works this may cover only the museum's scan, not the designer's artwork. Each such record carries a caveat, and you confirm in the curation UI.

## Estimated remaining work

- Your review: rapid pass in the curation UI (a / r / l keys), then verify rights on approved items (v). Roughly 20-40 minutes for the current queue.
- Contemporary material (2000s-today parties, supper clubs, salons, book clubs) is the gap: open-licence sources are almost all pre-1990. Needs designer outreach and submissions, or the Flickr / Commons routes listed under blockers. About 1-2 hours of engineering once a route is chosen, plus outreach time.
- Second vision pass on any newly collected batch (about 10 minutes per 100 images).
- Merge to main to go live (your call). Also: enable Vercel Web Analytics in the dashboard if you want event counts.

## Genuine blockers and decisions for Amina

- Contemporary (2010s-today) flyers: per your decision only Europeana is used. It reaches the 1980s-2000s (student balls, discos, community concerts) but has little true club or rave material. The rest needs designer outreach and submissions.
- Rights verification is yours: 'rights documented' means the source states PD or an open licence. For Europeana CC BY / BY-SA items the licence is set by the contributing institution, and you confirm each one in the curation UI.
- Analytics: kanpai.events has no analytics today. The archive sends events through window.va (Vercel Web Analytics) once you enable it in the Vercel dashboard. Custom events need a Vercel Pro plan. Until then, events are queued locally and dropped.
- Formspree plan limits are still unknown. The archive adds two forms (flyer submission, newsletter) to the same endpoint, tagged source=flyer-archive.
- Flagged for your judgement in the curation UI: one jazz poster using blackface minstrel imagery (recommend reject); a disco flyer with a third-party cartoon character; WPA posters with possible period caricatures; the WPA Picasso poster, whose embedded artwork may be in copyright; Royal Aquarium 'freak show' posters, screened out as exploitative.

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
