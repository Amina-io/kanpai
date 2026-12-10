/* Flyer Archive: search, filters, prompt builder, copy, forms, analytics.
   No dependencies. The grid is server-rendered HTML; this only enhances it. */
(() => {
  "use strict";
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const MAX_PICKS = 3;
  const LS_KEY = "kanpai-flyer-picks";
  const isLocal = /^(localhost|127\.0\.0\.1|\[::1\])$/.test(location.hostname);

  /* ---------- analytics: uses Vercel Web Analytics if enabled, else a no-op queue ---------- */
  window.va = window.va || function () { (window.vaq = window.vaq || []).push(arguments); };
  function track(name, data) {
    try {
      window.va("event", { name, data: data || {} });
      (window.dataLayer = window.dataLayer || []).push({ event: name, ...(data || {}) });
      document.dispatchEvent(new CustomEvent("kanpai:track", { detail: { name, data } }));
      if (isLocal) console.debug("[track]", name, data || {});
    } catch (_) { /* never break the page for analytics */ }
  }
  document.addEventListener("click", (e) => {
    const a = e.target.closest("[data-track]");
    if (a) track(a.dataset.track, { where: a.dataset.trackWhere || "" });
  });

  /* ---------- copy helper ---------- */
  async function copyText(text, statusEl) {
    let ok = false;
    try { await navigator.clipboard.writeText(text); ok = true; } catch (_) {
      const ta = document.createElement("textarea");
      ta.value = text; ta.setAttribute("readonly", ""); ta.style.position = "fixed"; ta.style.opacity = "0";
      document.body.appendChild(ta); ta.select();
      try { ok = document.execCommand("copy"); } catch (_) { ok = false; }
      ta.remove();
    }
    if (statusEl) { statusEl.textContent = ok ? "Copied" : "Select the text and copy it manually"; setTimeout(() => (statusEl.textContent = ""), 2200); }
    return ok;
  }

  /* ---------- detail page ---------- */
  const detail = $(".fa-detail");
  if (detail) {
    track("flyer_view", { slug: detail.dataset.slug });
    $$("[data-copy-from]").forEach((b) => b.addEventListener("click", async () => {
      const src = document.getElementById(b.dataset.copyFrom);
      if (await copyText(src.value, $(".fa-copied"))) track("prompt_copy", { slug: detail.dataset.slug, kind: "single" });
    }));
    $$(".fa-swatch").forEach((b) => b.addEventListener("click", () => copyText(b.dataset.copy, $(".fa-copied"))));
  }

  /* ---------- index: filters ---------- */
  const grid = $("#fa-grid");
  if (grid) {
    track("archive_view");
    const cards = $$(".fa-card", grid);
    const q = $("#fa-q"), aes = $("#fa-aes"), cat = $("#fa-cat"), era = $("#fa-era"), status = $("#fa-status");
    const colours = new Set();
    const params = new URLSearchParams(location.search);
    if (params.get("q")) q.value = params.get("q");
    let tId;
    function apply(fromUser) {
      const terms = q.value.toLowerCase().trim().split(/\s+/).filter(Boolean);
      let n = 0;
      cards.forEach((c) => {
        const d = c.dataset;
        const ok = terms.every((t) => d.q.includes(t))
          && (!aes.value || d.aes.split("|").includes(aes.value))
          && (!cat.value || d.cat === cat.value)
          && (!era.value || d.era === era.value)
          && [...colours].every((col) => d.col.split("|").includes(col));
        c.hidden = !ok; if (ok) n++;
      });
      const filtered = terms.length || aes.value || cat.value || era.value || colours.size;
      status.textContent = filtered ? `${n} of ${cards.length} flyers` : "";
      if (fromUser) { clearTimeout(tId); tId = setTimeout(() => track("filter_use", { q: q.value, aes: aes.value, cat: cat.value, era: era.value, colours: [...colours].join(",") }), 800); }
    }
    [q, aes, cat, era].forEach((el) => el && el.addEventListener("input", () => apply(true)));
    $$(".fa-sw").forEach((b) => b.addEventListener("click", () => {
      const c = b.dataset.colour, on = b.getAttribute("aria-pressed") !== "true";
      b.setAttribute("aria-pressed", on); on ? colours.add(c) : colours.delete(c); apply(true);
    }));
    $("#fa-reset").addEventListener("click", () => {
      q.value = ""; aes.value = ""; cat.value = ""; era.value = ""; colours.clear();
      $$(".fa-sw").forEach((b) => b.setAttribute("aria-pressed", "false")); apply(false);
    });
    apply(false);
  }

  /* ---------- index: prompt builder ---------- */
  const builder = $("#builder");
  if (builder) {
    let DATA = null, TPL = null, mode = "image";
    let picks = [];
    try { picks = JSON.parse(localStorage.getItem(LS_KEY) || "[]"); } catch (_) { picks = []; }
    const add = new URLSearchParams(location.search).get("add");
    const form = $("#fa-bform"), out = $("#fa-prompt"), tray = $("#fa-tray");

    function save() { try { localStorage.setItem(LS_KEY, JSON.stringify(picks)); } catch (_) {} }
    const bySlug = (s) => DATA && DATA.find((f) => f.slug === s);
    const uniq = (arr) => [...new Set(arr.filter(Boolean))];
    const take = (arrs, n) => uniq(arrs.flat()).slice(0, n);

    function togglePick(slug, force) {
      const has = picks.includes(slug);
      if (force === true && has) return;
      if (has && force !== true) picks = picks.filter((p) => p !== slug);
      else if (!has) {
        if (picks.length >= MAX_PICKS) { tray.dataset.full = "1"; $("#fa-copied").textContent = `Up to ${MAX_PICKS} flyers. Remove one first.`; return; }
        picks.push(slug);
      }
      save(); render();
    }

    function compose() {
      const fs = picks.map(bySlug).filter(Boolean);
      const f = Object.fromEntries(new FormData(form));
      const palettes = { mono: "one strong ink colour on warm off-white paper", duo: "two flat spot colours plus paper white", bright: "saturated, high-contrast brights", muted: "muted, sun-faded tones" };
      const pal = f.palette ? palettes[f.palette] : (take(fs.map((x) => x.palette.slice(0, 3)), 6).join(", ") || "a confident, limited palette");
      const fields = {
        format: TPL.formats[f.format].spec,
        event: (/^[aeiou]/i.test(f.event) ? "an " : "a ") + f.event,
        direction: fs.length ? fs.map((x) => (x.direction || "").replace(/\.$/, "")).filter(Boolean).join(". Blend with this: ") : "a confident, human-made graphic with one strong idea",
        typography: f.typography || take(fs.map((x) => x.typography), 4).join(", ") || "expressive display type with a clear secondary face",
        palette: pal,
        texture: f.texture || take(fs.map((x) => x.texture), 4).join(", ") || "tactile print texture",
        mood: f.mood || take(fs.map((x) => x.mood), 4).join(", ") || "inviting",
        layout: take(fs.map((x) => [x.density ? `${x.density} density` : "", x.hierarchy]), 3).join("; ") || "one dominant headline, details grouped and easy to scan",
        text: f.text || TPL.default_text,
        references: fs.length ? fs.map((x) => `No. ${String(x.no).padStart(3, "0")} ${x.title || ""}`).join("; ") : "none",
        guardrail: TPL.guardrail,
      };
      const tpl = mode === "image" ? TPL.image_prompt : TPL.designer_brief;
      return tpl.replace(/\{(\w+)\}/g, (_, k) => fields[k] ?? "");
    }

    function render() {
      $$(".fa-pick").forEach((b) => b.setAttribute("aria-pressed", picks.includes(b.dataset.pick)));
      if (!DATA) return;
      picks = picks.filter(bySlug);
      tray.innerHTML = picks.length ? picks.map((s) => {
        const f = bySlug(s);
        return `<div class="fa-chipf">${f.img ? `<img src="${f.img}" alt="">` : `<i class="fa-chip-sw" style="background:${(f.palette || ["#ddd"])[0]}"></i>`}<span>${(f.title || "Untitled").replace(/</g, "&lt;")}</span><button type="button" aria-label="Remove ${(f.title || "").replace(/"/g, "")}" data-unpick="${s}">×</button></div>`;
      }).join("") : '<p class="fa-tray-empty">No flyers picked yet. Use <b>+ Brief</b> on any flyer above.</p>';
      out.value = compose();
    }

    grid && grid.addEventListener("click", (e) => { const b = e.target.closest(".fa-pick"); if (b) togglePick(b.dataset.pick); });
    tray.addEventListener("click", (e) => { const b = e.target.closest("[data-unpick]"); if (b) togglePick(b.dataset.unpick); });
    form.addEventListener("input", render);
    $$(".fa-tabs [data-mode]").forEach((t) => t.addEventListener("click", () => {
      mode = t.dataset.mode; $$(".fa-tabs [data-mode]").forEach((x) => x.setAttribute("aria-selected", x === t)); render();
    }));
    $("#fa-copy").addEventListener("click", async () => {
      if (await copyText(out.value, $("#fa-copied"))) track("prompt_copy", { kind: mode, picks: picks.join(",") });
    });

    Promise.all([fetch("data/flyers.json").then((r) => r.json()), fetch("data/templates.json").then((r) => r.json())])
      .then(([d, t]) => { DATA = d.flyers; TPL = t; if (add) togglePick(add, true); render(); })
      .catch(() => { out.value = "The prompt builder could not load its data. Refresh to try again."; });
  }

  /* ---------- forms (Formspree; mocked on localhost) ---------- */
  $$(".fa-form").forEach((form) => form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const msg = $(".fa-form-msg", form), btn = $("button[type=submit]", form);
    const kind = form.dataset.form;
    btn.disabled = true; msg.textContent = "Sending…";
    const body = new FormData(form);
    try {
      let ok;
      if (isLocal || window.KANPAI_FORM_MOCK) {
        console.info("[mock formspree]", kind, Object.fromEntries(body));
        (window.__mockSubmissions = window.__mockSubmissions || []).push({ kind, data: Object.fromEntries(body) });
        ok = true;
      } else {
        const r = await fetch(window.KANPAI_FORM, { method: "POST", body, headers: { Accept: "application/json" } });
        ok = r.ok;
      }
      if (!ok) throw new Error("send failed");
      msg.textContent = kind === "newsletter_signup" ? "You're on the list." : "Thank you. We'll be in touch before anything is published.";
      form.reset(); track(kind);
    } catch (_) {
      msg.textContent = "That didn't send. Please try again in a moment.";
    } finally { btn.disabled = false; }
  }));
})();
