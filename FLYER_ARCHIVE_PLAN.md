# The Flyer Archive: Phase 0 plan

`kanpai.events/flyers` · branch `flyer-archive` · Dec 9, 2026

Roles: ChatGPT owns creative direction, research, content strategy and the aesthetic taxonomy. Claude (Claude Code) owns engineering and implementation.

Goal: a lean, image-heavy, SEO-friendly, searchable archive of authentic, human-designed flyers for parties, nightlife, dinners, salons, book clubs and cultural gatherings. It's free and ungated. It exists to drive host, sponsor and newsletter signups.

---

## 1. What the repo is today

| Area | Finding |
|---|---|
| Stack | Hand-written static HTML/CSS with vanilla JS. No framework, no `package.json`, no build step in deploy. |
| Pages | `/index.html` (landing) and `/host/index.html` (host intake, `noindex`). Routing is folder-based: `/host/` resolves to `host/index.html`. |
| Deploy | **Vercel Git integration** (project `aminas-projects-0048587d/kanpai`). Pushes to `main` deploy to **Production**. Any other branch gets a **Preview** URL. There's no `vercel.json`, so Vercel uses its defaults. |
| Design system | `css/kanpai.css` ("v2 / Direction B: cultural platform") and `brand/brand-tokens.json`. Each page also inlines its own `:root` tokens (porcelain `#FAF9F6`, ink `#232323`, citron/lime `#E8F5BB`, sea, opal, petal). Fonts are self-hosted, all OFL: Funnel Display, Bricolage Grotesque, Inter Tight, Zen Old Mincho, Instrument Serif. Logos are in `brand/v2/`. |
| Integrations | **Formspree** (`formspree.io/f/xppzqvgv`) handles both forms. That's the only external service. `support.js` is a generated Claude Design runtime that loads React and Babel from unpkg, but no page references it. |
| Generators | `preview/build_site.py` builds `index.html` from `preview/base-v1.html`. `wordmark/*.py` generates the logo assets. Both run offline, not in deploy. |
| SEO | Canonical, OG and Twitter tags are on the landing page. There's **no `robots.txt` or `sitemap.xml`**. |

**Note: everything in the repo is publicly served**, including `preview/`, `wordmark/*.py`, `brand/explorations/` and any markdown file. Anything we add for the pipeline, source originals, a `CLAUDE.md` or this plan would be public at `kanpai.events/<path>` once merged. Fix this with a `.vercelignore` (see §2).

## 2. Adding `/flyers` without touching existing functionality

- New folder `flyers/` containing `index.html`, its own `flyers.css`, `flyers.js`, `data/` and `img/`. It reuses `/css/kanpai.css` and `/assets/fonts/*` read-only.
- **Zero edits** to `index.html`, `host/index.html`, `css/kanpai.css` or the forms. Linking to the archive from the homepage nav is a separate, explicit decision at launch time.
- Tooling lives in `flyer-pipeline/` (Python). New `.vercelignore` entries keep it, the originals, `FLYER_ARCHIVE_PLAN.md` and `CLAUDE.md` out of the deploy:
  ```
  flyer-pipeline/
  FLYER_ARCHIVE_PLAN.md
  CLAUDE.md
  ```
- Everything stays on the `flyer-archive` branch. A Vercel **preview** URL (created automatically when the branch is pushed) is the review surface. Production changes only when Amina merges to `main`.

## 3. Architecture: build-time static, client-side search

```
originals (local folder / approved URLs)
   → flyer-pipeline/ingest.py   hash, dedupe, strip EXIF, make WebP derivatives, create record (status=inbox)
   → tagging                    vision pass writes draft metadata (marked ai_suggested)
   → catalog.csv                human review: status, rights, corrections
   → flyer-pipeline/build.py    approved + rights-cleared only →
        flyers/index.html            full grid rendered as real HTML (crawlable, works without JS)
        flyers/<slug>/index.html     one page per flyer: big image, credit, tags, prompt builder, JSON-LD
        flyers/data/flyers.json      compact index for search and filters
        flyers/img/<id>-480.webp, -1200.webp
        flyers/sitemap.xml
```

- **Why static:** it matches the repo, needs no new infrastructure, is fast on Vercel's CDN, and gives the best SEO because every flyer has its own indexable URL with title, alt text, description and `CreativeWork`/`ImageObject` JSON-LD.
- **Search:** vanilla JS over `flyers.json`, with a text query plus facet chips (event type, era, region, style, palette, typography). Under about 1,000 records this is instant, so no Algolia and no backend. If fuzzy search is needed later, add MiniSearch (≈7 KB).
- **Layout:** masonry/column grid with lazy-loaded `srcset` thumbnails and an archive-style metadata line under each item, in the spirit of are.na, Cosmos and the archive references. ChatGPT sets the visual direction; engineering keeps it to CSS columns plus one lightbox/detail route.
- **Images:** WebP derivatives committed to the repo for the MVP (about 100 flyers × ~200 KB ≈ 20 MB, which is fine). Past ~500 flyers, move derivatives to object storage (Vercel Blob or Cloudflare R2). That's a later purchase decision, not needed now.

## 4. Data model (one row in `catalog.csv` → one record)

```
id, slug, status, title, event_type, event_name, city, venue, date_or_era,
designer, designer_url, source_name, source_url,
rights_status, rights_holder, credit_line, permission_ref, license,
style_tags, palette, typography, layout, alt_text, description,
prompt_descriptors, ai_suggested_fields, reviewed_by, reviewed_at, sha256
```

`prompt_descriptors` is a short, human-approved list of visual traits ("risograph two-colour, oversized condensed sans, hand-drawn arrows, cream stock"). It powers the prompt builder.

## 5. Environment and API integrations (no secret values printed)

- **The repo has no `.env`, no secrets and no server code.** The only integration is the public Formspree form ID, which is meant to be public.
- Vercel environment variables can't be read from here (Vercel API and dashboard are unreachable from this sandbox). The site makes no server calls, so none should be needed.
- The env vars in this Claude cloud sandbox belong to the sandbox, not to Kanpai.
- Amina's separate local project `~/Desktop/kanpai-media` (ElevenLabs) may have keys in a `.env`. It wasn't connected to this session, so it hasn't been inspected. Check it from the terminal with `grep -o '^[A-Z_]*=' .env`, which prints names only.

## 6. Vision APIs for automated categorization

Yes, and it can run without any new service:

- **Option A (MVP, $0 extra):** run the tagging pass inside Claude Code. It can open each image and write draft metadata into `catalog.csv` against the taxonomy ChatGPT provides. That's fine for the first 50 to 200 flyers.
- **Option B (scale):** `flyer-pipeline/tag.py` calls the Anthropic Messages API (a vision-capable Claude model) with the taxonomy as a fixed schema. It needs an `ANTHROPIC_API_KEY` from console.anthropic.com, which is a separate pay-as-you-go account, so it's a purchase decision for Amina. The cost is on the order of cents per hundred images with a small model.
- Either way, AI output is a **draft**. Fields are flagged in `ai_suggested_fields` until a human confirms them. Nothing is published on AI tags alone, and AI never decides rights.

## 7. Ingestion pipeline (reusable)

`python flyer-pipeline/ingest.py --source <name>`

- **Local folder** (`--dir path/`): drop in images, plus an optional `sidecar.csv` with credit and rights info if known. This is the main MVP path.
- **Approved external sources** (`--urls list.txt`): fetches individual, explicitly listed URLs only. Each source must have an entry in `flyer-pipeline/sources.yaml` (name, terms URL, license, permission note, `allowed: true`). Unknown domains are refused. There's no crawler, no pagination and no bulk scraping.
- Every item goes through: sha256 dedupe → auto-orient → strip EXIF/GPS → keep the original in `flyer-pipeline/originals/` (git-ignored) → write `480w` and `1200w` WebP → append a row to `catalog.csv` with `status=inbox`.
- It's idempotent, so re-running skips known hashes.

## 8. Moderation workflow (simple)

Statuses: `inbox → in_review → approved | rejected | needs_rights`

1. `python flyer-pipeline/review.py` builds a local contact sheet (`review.html`, never deployed) showing each inbox flyer next to its draft metadata.
2. Amina (or a curator) edits `catalog.csv` in Numbers or Google Sheets for three checks:
   - **Aesthetic:** does it meet the bar? Reject otherwise.
   - **Metadata:** fix tags, alt text, credit and prompt descriptors.
   - **Rights:** set `rights_status` to one of `owned`, `creator_permission`, `licensed`, `cc0/public_domain` or `cc-by` (credit required). `unknown` blocks publication.
3. `build.py` publishes only rows where `status=approved` and `rights_status` is in the allowed set.
4. Every flyer page links to "Submit a flyer / request removal" (a Formspree form, with no email address shown, per the site rule). Removal means setting `status=rejected` and rebuilding.

There's no fabricated or AI-generated archival material. Every record must point to a real designer, event or source.

## 9. Prompt builder with no per-visitor API calls

This is pure client-side templating:

- The visitor picks one or more flyers ("use this style") and fills in short fields: event name, date, place, vibe, format (IG post 4:5, story 9:16, A3 poster).
- JS combines a fixed template with the chosen flyers' human-approved `prompt_descriptors`, then shows a copyable prompt for Claude or ChatGPT.
- Templates live in `flyers/data/templates.json`, so ChatGPT and Amina can edit the copy without code changes.
- Prompts describe style traits only. They never say "copy this flyer" and never include the original designer's name as a style instruction. This respects creators and keeps the archive credible.
- An optional "Copy prompt + get new drops" form posts to the existing Formspree endpoint with `source=flyer-archive`.

## 10. Estimate and blockers

| Work | Time |
|---|---|
| `ingest.py` + derivatives + `catalog.csv` | 1.5 h |
| `build.py` (grid, per-flyer pages, JSON, sitemap, JSON-LD) | 2.5 h |
| `/flyers` UI: grid, filters, search, detail view, responsive | 3 h |
| Prompt builder + templates + copy/signup | 1.5 h |
| Review contact sheet | 0.5 h |
| Tagging first batch with Claude Code + QA on the preview URL | 1–2 h |
| **Total engineering** | **≈ 10–11 h, so a lean MVP tomorrow is realistic** |

**Genuine blockers**

1. **Cleared content is the critical path.** Engineering can't produce flyers. A launch needs about 40–80 real flyers with documented permission by tomorrow morning. Fastest routes: Amina's own and friends' events, Kanpai host signups, designers submitting their own work via an X call, and CC0/public-domain collections (only with per-item license checks).
2. **Taxonomy from ChatGPT** (event types, style and palette vocabularies, template copy). Needed before tagging. Placeholders can be used until then.
3. **Formspree plan limits** are unknown. The free tier caps monthly submissions, and a viral page could hit it. Check the plan before launch.
4. **Deploy control.** Pushing `flyer-archive` creates a Vercel preview (not production). Merging to `main` is the only production step, and it's Amina's call. Add `.vercelignore` in the same merge.
5. *(Optional)* An Anthropic API key, only if we choose automated tagging (Option B) over tagging in Claude Code.

Out of scope for now: accounts, user uploads, a CMS, a database, scraping, paid services, and changes to existing pages.
