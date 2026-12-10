/* Flyer Archive: discovery, element sampling, creative tray, Remix Studio, forms, analytics.
   No dependencies, no AI calls. Pages are server-rendered; this enhances them.
   Selections live in localStorage only (key STORE_KEY); nothing about a visitor's event is sent anywhere. */
(() => {
  "use strict";
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const isLocal = /^(localhost|127\.0\.0\.1|\[::1\])$/.test(location.hostname);
  const ROOT = new URL(".", document.currentScript ? document.currentScript.src : location.href); // …/flyers/
  const STORE_KEY = "kanpai-remix-v1";
  const CATS = [["color", "Colour"], ["typography", "Typography"], ["composition", "Composition"], ["aesthetic", "Aesthetic"],
    ["texture", "Texture & material"], ["imagery", "Imagery"], ["format", "Format"]];
  const CAT_LABEL = Object.fromEntries(CATS);
  const reduceMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------- analytics: Vercel Web Analytics if enabled, else a no-op queue. Never event text. ---------- */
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
  async function copyText(text, statusEl, okMsg = "Copied") {
    let ok = false;
    try { await navigator.clipboard.writeText(text); ok = true; } catch (_) {
      const ta = document.createElement("textarea");
      ta.value = text; ta.setAttribute("readonly", ""); ta.style.position = "fixed"; ta.style.opacity = "0";
      document.body.appendChild(ta); ta.select();
      try { ok = document.execCommand("copy"); } catch (_) { ok = false; }
      ta.remove();
    }
    if (statusEl) { statusEl.textContent = ok ? okMsg : "Select the text and copy it manually"; clearTimeout(statusEl._t); statusEl._t = setTimeout(() => (statusEl.textContent = ""), 2400); }
    return ok;
  }

  /* =====================================================================================
     STORE: selected design elements, with provenance. Equivalent selections (same category
     and same normalised value) are merged into one item that remembers every source flyer.
     ===================================================================================== */
  const norm = (s) => String(s).toLowerCase().replace(/[^a-z0-9#]+/g, " ").trim();
  const keyOf = (el) => `${el.cat}|${el.kind === "swatch" ? "hex" : el.kind === "palette" ? "pal" : "t"}|${norm(el.value)}`;
  const blank = () => ({ v: 1, items: [], hist: [], event: {}, platforms: [], custom: [], colorLead: "", generated: false });
  let S = blank();
  try { S = Object.assign(blank(), JSON.parse(localStorage.getItem(STORE_KEY) || "{}")); } catch (_) { S = blank(); }
  const listeners = [];
  function save() {
    try { localStorage.setItem(STORE_KEY, JSON.stringify(S)); } catch (_) {}
    listeners.forEach((f) => f());
  }
  function snapshot(label) { S.hist.push({ label, items: JSON.parse(JSON.stringify(S.items)) }); S.hist = S.hist.slice(-15); }
  const has = (el, slug) => { const it = S.items.find((i) => i.key === keyOf(el)); return !!(it && it.sources.some((s) => s.slug === slug)); };
  function addEl(el, flyer) {
    const key = keyOf(el);
    snapshot("add");
    let it = S.items.find((i) => i.key === key);
    const src = { slug: flyer.slug, title: flyer.title, img: flyer.img, no: flyer.no, el: el.id };
    if (it) { if (!it.sources.some((s) => s.slug === flyer.slug)) it.sources.push(src); }
    else {
      it = { key, cat: el.cat, kind: el.kind, value: el.value, label: el.label, note: el.note || "", sources: [src], lead: false, added: Date.now() };
      if (!S.items.some((i) => i.cat === el.cat)) it.lead = true;
      S.items.push(it);
    }
    track("element_select", { category: el.cat, kind: el.kind });
    save();
  }
  function removeSource(el, slug) {
    const key = keyOf(el);
    const it = S.items.find((i) => i.key === key);
    if (!it) return;
    snapshot("remove");
    it.sources = it.sources.filter((s) => s.slug !== slug);
    if (!it.sources.length) dropItem(key, true);
    save();
  }
  function dropItem(key, noSnap) {
    if (!noSnap) snapshot("remove");
    const it = S.items.find((i) => i.key === key);
    S.items = S.items.filter((i) => i.key !== key);
    if (it && it.lead) { const nx = S.items.find((i) => i.cat === it.cat); if (nx) nx.lead = true; }
    if (!noSnap) save();
  }
  function undo() { const h = S.hist.pop(); if (h) { S.items = h.items; save(); } }
  function clearAll() { snapshot("clear"); S.items = []; S.colorLead = ""; justCleared = true; save(); }
  const sourcesOf = () => { const m = new Map(); S.items.forEach((i) => i.sources.forEach((s) => m.set(s.slug, s))); return [...m.values()]; };

  /* =====================================================================================
     TRAY: compact bar that appears after the first selection; expands into a panel.
     ===================================================================================== */
  const isStudio = !!$(".fa-studio");
  let justCleared = false;
  function mountTray() {
    const bar = document.createElement("div");
    bar.className = "fa-traybar"; bar.hidden = true;
    bar.innerHTML = `<button type="button" class="fa-tb-open" aria-expanded="false" aria-controls="fa-tray-panel"><span class="fa-tb-thumbs" aria-hidden="true"></span><span class="fa-tb-count"></span></button>
      <button type="button" class="fa-tb-undo" hidden>Undo</button><span class="fa-tb-flash" role="status" aria-live="polite"></span>
      <a class="fa-tb-build" href="${ROOT}studio/#st-a" data-track="builder_start" data-track-where="tray">Build my flyer <span aria-hidden="true">→</span></a>`;
    const panel = document.createElement("section");
    panel.className = "fa-tray-panel"; panel.id = "fa-tray-panel"; panel.hidden = true;
    panel.setAttribute("aria-label", "Your collection");
    document.body.append(panel, bar);
    const openBtn = $(".fa-tb-open", bar);
    function setOpen(on) {
      panel.hidden = !on; openBtn.setAttribute("aria-expanded", on);
      if (on) { track("tray_open"); renderPanel(); $(".fa-tp-close", panel).focus(); }
    }
    openBtn.addEventListener("click", () => setOpen(panel.hidden));
    $(".fa-tb-undo", bar).addEventListener("click", () => undo());
    let flashT = 0;
    bar.flash = (msg) => { const f = $(".fa-tb-flash", bar); f.textContent = msg; f.classList.add("on"); clearTimeout(flashT); flashT = setTimeout(() => f.classList.remove("on"), 1800); };
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !panel.hidden) { setOpen(false); openBtn.focus(); } });
    panel.addEventListener("click", (e) => {
      const b = e.target.closest("button"); if (!b) return;
      if (b.matches(".fa-tp-close")) { setOpen(false); openBtn.focus(); }
      else if (b.matches("[data-drop]")) dropItem(b.dataset.drop);
      else if (b.matches(".fa-tp-undo")) undo();
      else if (b.matches(".fa-tp-clear")) clearAll();
    });
    function renderPanel() {
      if (panel.hidden) return;
      const groups = CATS.map(([c, l]) => {
        const its = S.items.filter((i) => i.cat === c);
        if (!its.length) return "";
        return `<div class="fa-tp-g"><h3>${l}</h3><ul>${its.map((i) => `<li>${i.kind === "swatch" ? `<i class="fa-dot" style="background:${esc(i.value)}"></i>` : ""}<span>${esc(i.kind === "palette" ? "Palette " + i.value : i.label)}</span><small>${i.sources.map((s) => "No. " + String(s.no).padStart(3, "0")).join(", ")}</small><button type="button" data-drop="${esc(i.key)}" aria-label="Remove ${esc(i.label)}">×</button></li>`).join("")}</ul></div>`;
      }).join("");
      panel.innerHTML = `<header><h2>Your collection</h2><button type="button" class="fa-tp-undo" ${S.hist.length ? "" : "disabled"}>Undo</button><button type="button" class="fa-tp-clear" ${S.items.length ? "" : "disabled"}>Clear</button><button type="button" class="fa-tp-close" aria-label="Close collection">×</button></header>
        <div class="fa-tp-body">${groups || '<p class="fa-tp-empty">Nothing collected yet. Open a flyer and tap + on any colour, typeface trait or texture.</p>'}</div>
        <footer><a class="btn primary" href="${ROOT}studio/#st-a" data-track="builder_start" data-track-where="tray_panel">Build my flyer →</a></footer>`;
    }
    function render() {
      const n = S.items.length;
      if (n > 0) justCleared = false;
      bar.hidden = isStudio || (n === 0 && !justCleared);
      bar.classList.toggle("fa-tb-empty", n === 0);
      document.body.classList.toggle("fa-has-tray", !bar.hidden);
      const src = sourcesOf();
      $(".fa-tb-thumbs", bar).innerHTML = src.slice(-4).map((s) => `<img src="${ROOT}${esc(s.img)}" alt="" width="26" height="34">`).join("");
      $(".fa-tb-count", bar).innerHTML = n === 0 ? `Collection cleared` : `<b>${n}</b> ${n === 1 ? "element" : "elements"}<span class="fa-tb-sub"> from ${src.length} ${src.length === 1 ? "flyer" : "flyers"}</span>`;
      $(".fa-tb-undo", bar).hidden = n !== 0;
      $(".fa-tb-build", bar).hidden = n === 0;
      renderPanel();
    }
    listeners.push(render); render();
    return bar;
  }
  const trayBar = mountTray();

  /* ---------- surprise me (any page) ---------- */
  let ALL = null;
  const loadAll = () => ALL ? Promise.resolve(ALL) : fetch(ROOT + "data/flyers.json").then((r) => r.json()).then((d) => (ALL = d.flyers));
  document.addEventListener("click", async (e) => {
    const b = e.target.closest(".fa-surprise"); if (!b) return;
    const visible = $$(".fa-card:not([hidden]) .fa-img");
    let href;
    if (visible.length) href = visible[Math.floor(Math.random() * visible.length)].getAttribute("href");
    else {
      const all = await loadAll(); const here = ($(".fa-detail") || {}).dataset?.slug;
      const pool = all.filter((f) => f.slug !== here);
      href = ROOT + pool[Math.floor(Math.random() * pool.length)].slug + "/";
    }
    track("surprise_me"); location.href = href;
  });

  /* =====================================================================================
     DETAIL PAGE
     ===================================================================================== */
  const detail = $(".fa-detail");
  if (detail) {
    const P = JSON.parse($("#fa-page").textContent);
    const byId = Object.fromEntries(P.elements.map((x) => [x.id, x]));
    track("flyer_view", { slug: P.slug });
    const sync = () => $$(".fa-add").forEach((b) => { const el = byId[b.dataset.el]; const on = has(el, P.slug); b.setAttribute("aria-pressed", on); b.closest(".fa-el").classList.toggle("is-on", on); });
    listeners.push(sync); sync();
    detail.addEventListener("click", (e) => {
      const b = e.target.closest(".fa-add");
      if (b) {
        const el = byId[b.dataset.el];
        const catName = (CATS.find(([c]) => c === el.cat) || [, "Trait"])[1];
        if (has(el, P.slug)) { removeSource(el, P.slug); trayBar.flash && trayBar.flash(`Removed from your brief`); }
        else {
          addEl(el, P);
          const n = S.items.length;
          trayBar.flash && trayBar.flash(`${catName} added · ${n} ${n === 1 ? "element" : "elements"} in your brief`);
          if (!reduceMotion()) { b.classList.remove("pop"); void b.offsetWidth; b.classList.add("pop"); trayBar.classList.remove("bump"); void trayBar.offsetWidth; trayBar.classList.add("bump"); }
        }
        return;
      }
      const h = e.target.closest(".fa-hex");
      if (h) copyText(h.dataset.copy, $(".fa-actions .fa-copied"), `Copied ${h.dataset.copy}`);
    });
    $$("[data-copy-from]").forEach((b) => b.addEventListener("click", async () => {
      if (await copyText(document.getElementById(b.dataset.copyFrom).value, $(".fa-actions .fa-copied"))) track("prompt_copy", { kind: "single_flyer" });
    }));
    const share = $(".fa-share");
    share && share.addEventListener("click", async () => {
      track("share", { slug: P.slug });
      if (navigator.share) { try { await navigator.share({ title: share.dataset.title + " · Kanpai Flyer Archive", url: share.dataset.url }); return; } catch (_) { return; } }
      copyText(share.dataset.url, $(".fa-actions .fa-copied"), "Link copied");
    });
    // zoom
    const dlg = $(".fa-lightbox"), zbtn = $(".fa-zoom");
    if (dlg && zbtn && dlg.showModal) {
      const img = $("img", dlg), stage = $(".fa-lb-stage", dlg);
      zbtn.addEventListener("click", () => { img.src = zbtn.dataset.full; stage.classList.remove("is-actual"); dlg.showModal(); track("flyer_zoom"); });
      stage.addEventListener("click", (e) => {
        const on = stage.classList.toggle("is-actual");
        if (on) { const r = img.getBoundingClientRect(); requestAnimationFrame(() => { stage.scrollLeft = (stage.scrollWidth - stage.clientWidth) * ((e.clientX - r.left) / r.width); stage.scrollTop = (stage.scrollHeight - stage.clientHeight) * ((e.clientY - r.top) / r.height); }); }
      });
      $(".fa-lb-close", dlg).addEventListener("click", () => dlg.close());
      dlg.addEventListener("click", (e) => { if (e.target === dlg) dlg.close(); });
      dlg.addEventListener("close", () => zbtn.focus());
    }
    // keyboard prev/next
    document.addEventListener("keydown", (e) => {
      if (e.target.closest("input,textarea,select,dialog[open]") || e.metaKey || e.ctrlKey || e.altKey) return;
      const a = e.key === "ArrowLeft" ? $('.fa-pn a[rel=prev]') : e.key === "ArrowRight" ? $('.fa-pn a[rel=next]') : null;
      if (a) location.href = a.href;
    });
  }

  /* =====================================================================================
     INDEX: filters mirrored in the URL; scroll position restored on return.
     ===================================================================================== */
  const grid = $("#fa-grid");
  if (grid) {
    const params = new URLSearchParams(location.search);
    if (params.get("add")) { location.replace(ROOT + encodeURIComponent(params.get("add")) + "/"); return; }
    track("archive_view");
    const cards = $$(".fa-card", grid);
    const q = $("#fa-q"), aes = $("#fa-aes"), cat = $("#fa-cat"), era = $("#fa-era"), status = $("#fa-status");
    const colours = new Set((params.get("colour") || "").split(",").filter(Boolean));
    const setSel = (sel, v) => { if (v && [...sel.options].some((o) => o.value === v)) sel.value = v; };
    q.value = params.get("q") || ""; setSel(aes, params.get("aes")); setSel(cat, params.get("cat")); setSel(era, params.get("era"));
    $$(".fa-sw").forEach((b) => b.setAttribute("aria-pressed", colours.has(b.dataset.colour)));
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
      status.innerHTML = filtered ? `${n} of ${cards.length} flyers${n ? "" : ' · <button type="button" class="fa-linkbtn" id="fa-clear2">clear filters</button>'}` : "";
      const p = new URLSearchParams();
      if (q.value.trim()) p.set("q", q.value.trim()); if (aes.value) p.set("aes", aes.value); if (cat.value) p.set("cat", cat.value);
      if (era.value) p.set("era", era.value); if (colours.size) p.set("colour", [...colours].join(","));
      const qs = p.toString();
      history.replaceState(history.state, "", location.pathname + (qs ? "?" + qs : "") + location.hash);
      if (fromUser) { clearTimeout(tId); tId = setTimeout(() => track("filter_use", { aes: aes.value, cat: cat.value, era: era.value, colours: [...colours].join(","), search: terms.length > 0 }), 800); }
    }
    [q, aes, cat, era].forEach((el) => el && el.addEventListener("input", () => apply(true)));
    $$(".fa-sw").forEach((b) => b.addEventListener("click", () => {
      const c = b.dataset.colour, on = b.getAttribute("aria-pressed") !== "true";
      b.setAttribute("aria-pressed", on); on ? colours.add(c) : colours.delete(c); apply(true);
    }));
    function reset() {
      q.value = ""; aes.value = ""; cat.value = ""; era.value = ""; colours.clear();
      $$(".fa-sw").forEach((b) => b.setAttribute("aria-pressed", "false")); apply(false);
    }
    $("#fa-reset").addEventListener("click", reset);
    status.addEventListener("click", (e) => { if (e.target.id === "fa-clear2") reset(); });
    apply(false);
    // scroll memory (per filter state) so "back" lands where you were
    const SK = "fa-scroll";
    grid.addEventListener("click", (e) => { if (e.target.closest("a")) sessionStorage.setItem(SK, JSON.stringify({ qs: location.search, y: scrollY })); });
    try {
      const s = JSON.parse(sessionStorage.getItem(SK) || "null");
      if (s && s.qs === location.search && !location.hash) { history.scrollRestoration = "manual"; requestAnimationFrame(() => scrollTo(0, s.y)); }
    } catch (_) {}
  }

  /* =====================================================================================
     REMIX STUDIO
     ===================================================================================== */
  const studio = $(".fa-studio");
  if (studio) {
    track("builder_start", { where: "studio_view", elements: S.items.length });
    let PL = null;
    const insp = $("#fa-insp"), evForm = $("#fa-ev"), platsEl = $("#fa-plats"), kitsEl = $("#fa-kits");

    /* ---- Stage A ---- */
    const colorSources = () => { const m = new Map(); S.items.filter((i) => i.cat === "color").forEach((i) => i.sources.forEach((s) => m.set(s.slug, s))); return [...m.values()]; };
    const hexesOf = (i) => i.kind === "palette" ? i.value.split(",").map((h) => h.trim()) : [i.value];

    /* Starter picks for visitors who arrive with nothing collected: real flyers, real traits. */
    let starterSeed = Math.floor(Math.random() * 1e6);
    function renderStarter() {
      const box = $("#fa-starter"); if (!box) return;
      loadAll().then((all) => {
        const box2 = $("#fa-starter"); if (!box2) return;
        const pool = all.filter((f) => f.img && (f.elements || []).length);
        const pick = []; let x = starterSeed;
        while (pick.length < 6 && pick.length < pool.length) { x = (x * 9301 + 49297) % 233280; const f = pool[x % pool.length]; if (!pick.includes(f)) pick.push(f); }
        const first = (f, test) => (f.elements || []).find(test);
        const styles = new Map();
        pool.forEach((f) => (f.elements || []).filter((el) => el.cat === "aesthetic" && el.note === "style family").forEach((el) => { const k = el.value; if (!styles.has(k)) styles.set(k, { el, f, n: 0 }); styles.get(k).n++; }));
        const topStyles = [...styles.values()].sort((a, b) => b.n - a.n).slice(0, 8);
        box2.innerHTML = `<ul class="fa-starter-list">${pick.map((f) => {
          const opts = [["Palette", first(f, (el) => el.kind === "palette")], ["Type", first(f, (el) => el.cat === "typography")], ["Layout", first(f, (el) => el.cat === "composition" && !el.note)], ["Texture", first(f, (el) => el.cat === "texture")]].filter(([, el]) => el);
          return `<li><a href="../${esc(f.slug)}/" class="fa-starter-img"><img src="../${esc(f.img)}" alt="${esc(f.title)}" loading="lazy"></a><div><b>${esc(f.title)}</b>${opts.map(([lab, el]) => `<button type="button" class="fa-qadd" data-slug="${esc(f.slug)}" data-el="${esc(el.id)}" title="${esc(el.label)}">+ ${lab}</button>`).join("")}</div></li>`;
        }).join("")}</ul>
        <p class="fa-starter-foot"><button type="button" class="fa-linkbtn" id="fa-shuffle">Show other flyers</button></p>
        ${topStyles.length ? `<p class="fa-starter-st"><span>Or start from a style:</span>${topStyles.map((t) => `<button type="button" class="fa-qadd" data-slug="${esc(t.f.slug)}" data-el="${esc(t.el.id)}">+ ${esc(t.el.label)}</button>`).join("")}</p>` : ""}`;
      }).catch(() => { const b = $("#fa-starter"); if (b) b.innerHTML = `<p class="fa-muted">Couldn't load flyers. <a href="../">Open the archive</a> instead.</p>`; });
    }
    insp.addEventListener("click", (e) => {
      if (e.target.closest("#fa-shuffle")) { starterSeed += 7919; renderStarter(); return; }
      const q = e.target.closest(".fa-qadd"); if (!q) return;
      const f = (ALL || []).find((x) => x.slug === q.dataset.slug); if (!f) return;
      const el = f.elements.find((x) => x.id === q.dataset.el); if (!el) return;
      addEl(el, { slug: f.slug, title: f.title, img: f.img, no: f.no });
      track("element_select", { category: el.cat, where: "studio_starter" });
    });
    let inspSig = "";
    function renderInsp() {
      const sig = JSON.stringify([S.items, S.colorLead, S.hist.length]);
      if (sig === inspSig) return;
      inspSig = sig;
      if (!S.items.length) {
        insp.innerHTML = `<div class="fa-empty-st"><p><b>Nothing collected yet.</b> Two ways to start:</p><p><a class="btn outline" href="../#fa-grid">Browse the archive</a> and press <b>+ Add</b> on any colour, type trait, layout or texture, or pick ingredients straight from the flyers below.</p><div id="fa-starter" class="fa-starter" aria-live="polite"><p class="fa-muted">Loading flyers…</p></div><p class="fa-muted">You can also skip this and write an exploratory prompt from your event details alone.</p></div>`;
        renderStarter();
        return;
      }
      const src = sourcesOf();
      let html = `<div class="fa-st-refs" aria-label="Contributing flyers">${src.map((s) => `<a href="../${esc(s.slug)}/" title="${esc(s.title)}"><img src="../${esc(s.img)}" alt="${esc(s.title)}" width="56" height="72"><span>No. ${String(s.no).padStart(3, "0")}</span></a>`).join("")}<p>${S.items.length} elements from ${src.length} ${src.length === 1 ? "flyer" : "flyers"} · <button type="button" class="fa-linkbtn" id="fa-undo" ${S.hist.length ? "" : "disabled"}>Undo</button> · <button type="button" class="fa-linkbtn" id="fa-clear">Clear all</button></p></div>`;
      CATS.forEach(([c, label]) => {
        const its = S.items.filter((i) => i.cat === c);
        if (!its.length) return;
        let extra = "";
        if (c === "color") {
          const cs = colorSources();
          const nHex = new Set(its.flatMap(hexesOf).map((h) => h.toUpperCase())).size;
          if (cs.length > 1) {
            if (!cs.some((s) => s.slug === S.colorLead)) S.colorLead = S.colorLead === "even" ? "even" : cs[0].slug;
            extra += `<fieldset class="fa-reconcile"><legend>Your colours come from ${cs.length} flyers. How should they combine?</legend>${cs.map((s) => `<label><input type="radio" name="colorLead" value="${esc(s.slug)}" ${S.colorLead === s.slug ? "checked" : ""}> Lead with <b>No. ${String(s.no).padStart(3, "0")} ${esc(s.title)}</b>; the rest become small accents</label>`).join("")}<label><input type="radio" name="colorLead" value="even" ${S.colorLead === "even" ? "checked" : ""}> Treat them as one palette (the <i>lead</i> colour below sets the background)</label></fieldset>`;
          }
          if (nHex > 6) extra += `<p class="fa-warn">${nHex} colours selected. Flyers rarely hold more than 4–5 without turning muddy: consider removing some.</p>`;
        }
        if (its.length > 1 && c !== "color") extra += `<p class="fa-hint">The <b>lead</b> trait drives the design; the others support it.</p>`;
        html += `<div class="fa-ig" data-cat="${c}"><h3>${label} <small>${its.length}</small></h3>${extra}<ul>${its.map((i) => {
          const sw = i.kind === "swatch" ? `<i class="fa-dot" style="background:${esc(i.value)}"></i>` : i.kind === "palette" ? `<span class="fa-strip">${hexesOf(i).map((h) => `<i style="background:${esc(h)}"></i>`).join("")}</span>` : "";
          return `<li class="${i.lead ? "is-lead" : ""}" data-key="${esc(i.key)}">${sw}<span class="fa-iv"><span class="fa-iv-t">${esc(i.kind === "palette" ? i.value : i.value)}</span><small>${i.sources.map((s) => `from No. ${String(s.no).padStart(3, "0")}`).join(" · ")}${i.edited ? " · edited" : ""}</small></span>
            <span class="fa-ia"><button type="button" class="fa-lead" aria-pressed="${i.lead}" title="Make this the lead ${label.toLowerCase()} trait">${i.lead ? "Lead" : "Make lead"}</button>${i.kind === "swatch" || i.kind === "palette" ? "" : `<button type="button" class="fa-edit" aria-label="Edit wording">Edit</button>`}<button type="button" class="fa-x" aria-label="Remove ${esc(i.label)}">×</button></span></li>`;
        }).join("")}</ul></div>`;
      });
      insp.innerHTML = html;
    }
    insp.addEventListener("click", (e) => {
      const b = e.target.closest("button"); if (!b) return;
      if (b.id === "fa-undo") return undo();
      if (b.id === "fa-clear") return clearAll();
      const li = b.closest("li[data-key]"); if (!li) return;
      const it = S.items.find((i) => i.key === li.dataset.key);
      if (b.matches(".fa-x")) dropItem(it.key);
      else if (b.matches(".fa-lead")) { S.items.filter((i) => i.cat === it.cat).forEach((i) => (i.lead = i === it)); save(); }
      else if (b.matches(".fa-edit")) {
        const t = $(".fa-iv-t", li);
        const inp = document.createElement("input"); inp.value = it.value; inp.className = "fa-iv-in"; inp.setAttribute("aria-label", "Edit wording");
        t.replaceWith(inp); inp.focus(); inp.select();
        const done = (ok) => { if (ok && inp.value.trim() && inp.value.trim() !== it.value) { snapshot("edit"); it.value = inp.value.trim(); it.label = it.value; it.edited = true; } save(); };
        inp.addEventListener("keydown", (ev) => { if (ev.key === "Enter") { ev.preventDefault(); inp.blur(); } if (ev.key === "Escape") { inp.value = it.value; inp.blur(); } });
        inp.addEventListener("blur", () => done(true), { once: true });
      }
    });
    insp.addEventListener("change", (e) => { if (e.target.name === "colorLead") { S.colorLead = e.target.value; save(); } });

    /* ---- Stage B ---- */
    Object.entries(S.event || {}).forEach(([k, v]) => { if (evForm.elements[k]) evForm.elements[k].value = v; });
    evForm.addEventListener("input", () => { S.event = Object.fromEntries([...new FormData(evForm)].map(([k, v]) => [k, String(v)])); save(); });
    evForm.addEventListener("submit", (e) => e.preventDefault());

    /* ---- Stage C ---- */
    const allPlats = () => [...PL.platforms, ...S.custom];
    function shape(p) {
      const r = p.w / p.h, max = 46;
      const w = r >= 1 ? max : Math.round(max * r), h = r >= 1 ? Math.round(max / r) : max;
      return `<span class="fa-pshape" style="width:${w}px;height:${h}px" aria-hidden="true"></span>`;
    }
    const dims = (p) => `${p.w}×${p.h} ${p.unit}`;
    let platSig = "";
    function renderPlats() {
      if (!PL) return;
      const sig = allPlats().map((p) => p.id).join("|");
      if (sig === platSig) {
        $$("[data-plat]", platsEl).forEach((b) => b.setAttribute("aria-pressed", S.platforms.includes(b.dataset.plat)));
        $$("[data-kit]", kitsEl).forEach((b) => { const k = PL.kits.find((x) => x.id === b.dataset.kit); b.setAttribute("aria-pressed", k.platforms.every((id) => S.platforms.includes(id))); });
        return;
      }
      platSig = sig;
      kitsEl.innerHTML = PL.kits.map((k) => {
        const on = k.platforms.every((id) => S.platforms.includes(id));
        return `<button type="button" class="fa-kit" data-kit="${k.id}" aria-pressed="${on}"><b>${esc(k.name)}</b><small>${k.platforms.map((id) => PL.platforms.find((p) => p.id === id).name).join(" · ")}</small></button>`;
      }).join("");
      const groups = [...new Set(allPlats().map((p) => p.group))];
      platsEl.innerHTML = groups.map((g) => `<div class="fa-pg"><h3>${esc(g)}</h3><div class="fa-pg-row">${allPlats().filter((p) => p.group === g).map((p) => {
        const on = S.platforms.includes(p.id);
        return `<button type="button" class="fa-plat" data-plat="${esc(p.id)}" aria-pressed="${on}">${shape(p)}<span class="fa-pn-n">${esc(p.name)}</span><small>${esc(p.ratio)} · ${dims(p)}${p.mandatory ? " · <i>required</i>" : p.status === "official" ? " · <i>official</i>" : ""}</small>${p.custom ? `<span class="fa-pdel" data-del="${esc(p.id)}" role="button" tabindex="0" aria-label="Delete custom size">×</span>` : ""}</button>`;
      }).join("")}</div></div>`).join("");
      $("#fa-checked").textContent = PL.checked;
    }
    function togglePlat(id, force) {
      const on = force ?? !S.platforms.includes(id);
      S.platforms = on ? [...new Set([...S.platforms, id])] : S.platforms.filter((x) => x !== id);
      if (on) track("platform_select", { platform: id.startsWith("custom") ? "custom" : id });
    }
    platsEl.addEventListener("click", (e) => {
      const d = e.target.closest("[data-del]");
      if (d) { S.custom = S.custom.filter((c) => c.id !== d.dataset.del); S.platforms = S.platforms.filter((x) => x !== d.dataset.del); save(); return; }
      const b = e.target.closest("[data-plat]"); if (!b) return;
      togglePlat(b.dataset.plat); save();
    });
    kitsEl.addEventListener("click", (e) => {
      const b = e.target.closest("[data-kit]"); if (!b) return;
      const k = PL.kits.find((x) => x.id === b.dataset.kit);
      const on = !k.platforms.every((id) => S.platforms.includes(id));
      k.platforms.forEach((id) => togglePlat(id, on)); track("kit_select", { kit: k.id, on }); save();
    });
    $("#fa-cadd").addEventListener("click", () => {
      const w = parseFloat($("#fa-cw").value), h = parseFloat($("#fa-ch").value), unit = $("#fa-cu").value;
      if (!(w > 0 && h > 0)) { $("#fa-cw").focus(); return; }
      const id = `custom-${w}x${h}${unit}`;
      if (!S.custom.some((c) => c.id === id)) {
        const r = w / h, gen = Math.abs(r - 1) < .12 ? "1:1" : r < 1 ? "2:3" : "3:2";
        S.custom.push({ id, name: `Custom ${w}×${h}`, group: "Custom", w, h, unit, ratio: ratioStr(w, h), gen, status: "custom", mandatory: false, use: "custom format", safe: "Keep text at least 5% inside every edge.", custom: true });
      }
      togglePlat(id, true); $("#fa-cw").value = $("#fa-ch").value = ""; save();
    });
    function ratioStr(w, h) { const g = (a, b) => (b ? g(b, a % b) : a); const k = g(Math.round(w * 100), Math.round(h * 100)); const a = Math.round(w * 100) / k, b = Math.round(h * 100) / k; return a <= 40 && b <= 40 ? `${a}:${b}` : `${(w / h).toFixed(2)}:1`; }

    /* ---- Stage D: prompt generation (structured template, client-side) ---- */
    const pad = (n) => String(n).padStart(3, "0");
    const lead = (its) => its.find((i) => i.lead) || its[0];
    function colourSection() {
      const its = S.items.filter((i) => i.cat === "color");
      if (!its.length) return null;
      const hexOf = (i) => hexesOf(i).map((h) => h.toUpperCase());
      const cs = colorSources();
      let base = [], accents = [];
      if (cs.length > 1 && S.colorLead && S.colorLead !== "even") {
        its.forEach((i) => (i.sources.some((s) => s.slug === S.colorLead) ? base : accents).push(...hexOf(i)));
      } else {
        const l = lead(its); base = hexOf(l); its.filter((i) => i !== l).forEach((i) => accents.push(...hexOf(i)));
      }
      base = [...new Set(base)]; accents = [...new Set(accents)].filter((h) => !base.includes(h));
      const lines = [`Main palette: ${base.join(", ")}${base.length > 1 ? ` (use ${base[0]} as the dominant field colour)` : " (dominant colour)"}.`];
      if (accents.length) lines.push(`Accents, used sparingly for small details only: ${accents.join(", ")}.`);
      lines.push("Use only these colours. If text needs more contrast, use the darkest or lightest of them, not a new colour. Flat colour: no gradients unless a selected texture calls for one.");
      return lines.join("\n");
    }
    function traitSection(cat) {
      const its = S.items.filter((i) => i.cat === cat);
      if (!its.length) return null;
      const l = lead(its), rest = its.filter((i) => i !== l);
      return `Lead: ${l.value}.` + (rest.length ? `\nSupporting: ${rest.map((i) => i.value).join("; ")}.` : "");
    }
    function eventLines() {
      const ev = S.event || {};
      const T = (k) => (ev[k] || "").trim();
      const rows = [["Event name", T("name")], ["Date and time", T("when")], ["Venue", T("where")], ["Call to action", T("cta")], ["Hosted by", T("org")], ["Additional text", T("extra")]].filter((r) => r[1]);
      return { rows, type: T("type"), desc: T("desc"), mood: T("mood"), notes: T("notes") };
    }
    function orientation(p) { const r = p.w / p.h; return Math.abs(r - 1) < .03 ? "square" : r < 0.62 ? "tall" : r < 1 ? "portrait" : r > 1.6 ? "wide" : "landscape"; }
    const RECOMPOSE = {
      tall: "Tall vertical canvas. Stack the design: headline in the upper-middle third, details in the middle third, image or graphic carrying the space between. Larger type than the poster version; nothing important in the top 13% or bottom 18%.",
      portrait: "Portrait poster proportions. The classic arrangement: dominant headline, supporting graphic, details grouped in one clear block.",
      square: "Square canvas. Centre-weighted composition with the headline large and the details in one compact group; it must still read as a small thumbnail.",
      landscape: "Landscape canvas. Spread the composition horizontally: headline and graphic side by side, details in a tidy column.",
      wide: "Wide banner canvas. Headline across the centre or left two-thirds, details to one side; the centre 80% must still work if the edges are cropped. Keep text minimal and large.",
    };
    const GEN_NAME = { "1:1": "square (1:1)", "2:3": "portrait (2:3)", "3:2": "landscape (3:2)" };
    function platformBlock(p, i, n) {
      const sizeKind = p.mandatory ? (p.status === "standard" ? "Print standard size." : "Required ratio for this platform.") : p.custom ? "Custom size." : p.status === "official" ? `Ratio recommended by ${p.name}.` : "Recommended design preset (not a platform requirement).";
      return [
        `FORMAT ${i} OF ${n}: ${p.name}${p.use ? ` (${p.use})` : ""}`,
        `Final size: ${p.w}×${p.h} ${p.unit}, aspect ratio ${p.ratio}. ${sizeKind}`,
        `Generate at the closest supported ratio, ${GEN_NAME[p.gen] || p.gen}, with the essential content composed inside a ${p.ratio} frame so it can be cropped or extended to the exact size afterwards.`,
        `Composition: ${RECOMPOSE[orientation(p)]}`,
        `Safe area: ${p.safe}`,
        "Recompose for this format: do not stretch, squash or simply crop another version.",
      ].join("\n");
    }
    function build() {
      const ev = eventLines();
      const plats = S.platforms.map((id) => allPlats().find((p) => p.id === id)).filter(Boolean);
      const what = ev.type ? (/^[aeiou]/i.test(ev.type) ? "an " : "a ") + ev.type : "an event";
      const s = [];
      s.push(`Design original promotional graphics for ${what}${ev.rows.find((r) => r[0] === "Event name") ? ` called "${ev.rows.find((r) => r[0] === "Event name")[1]}"` : ""}, in ${plats.length > 1 ? plats.length + " formats that share one visual identity" : "the format described below"}. Make it feel human-made, specific and confident, like work by an independent graphic designer.`);
      // 1 event
      const sec1 = ["1. EVENT"];
      if (ev.rows.length || ev.desc) {
        ev.rows.forEach((r) => sec1.push(`${r[0]}: ${r[1]}`));
        if (ev.type) sec1.push(`Event type: ${ev.type}`);
        if (ev.desc) sec1.push(`About (for context only, do not set as text unless listed below): ${ev.desc}`);
      } else {
        sec1.push("Exploratory brief: no event details are final yet.");
        if (ev.type) sec1.push(`Event type: ${ev.type}`);
      }
      s.push(sec1.join("\n"));
      // 2 direction
      const aes = traitSection("aesthetic");
      const dir = ["2. CREATIVE DIRECTION"];
      if (aes) dir.push(aes);
      if (ev.mood) dir.push(`Desired mood: ${ev.mood}.`);
      if (ev.notes) dir.push(`Client notes: ${ev.notes}.`);
      if (dir.length === 1) dir.push("Not specified: choose one strong, simple idea that suits the event.");
      s.push(dir.join("\n"));
      // 3-6
      s.push("3. COLOUR PALETTE\n" + (colourSection() || "Not specified: use a restrained palette of no more than four flat colours."));
      s.push("4. TYPOGRAPHY\n" + (traitSection("typography") ? traitSection("typography") + "\nDescribe these letterform qualities in an original setting; do not copy any existing lettering, logo or wordmark." : "Not specified: one expressive display face for the headline and one plain, highly legible face for details."));
      const comp = traitSection("composition"), fmt = traitSection("format");
      s.push("5. COMPOSITION\n" + (comp || "Not specified: one dominant focal point, generous margins, details grouped together.") + (fmt ? `\nFraming and format cues: ${fmt.replace(/\n/g, " ")}` : ""));
      const tex = traitSection("texture"), img = traitSection("imagery");
      s.push("6. TEXTURE AND IMAGERY\n" + [tex ? "Texture and production: " + tex.replace(/\n/g, " ") : "Texture: not specified; keep surfaces clean and print-like.", img ? "Imagery and motifs: " + img.replace(/\n/g, " ") : "Imagery: not specified; typography can carry the design on its own."].join("\n"));
      // 7-8 text
      const hier = ["7. INFORMATION HIERARCHY"], txt = ["8. EXACT TEXT"];
      if (ev.rows.length) {
        ev.rows.forEach((r, k) => hier.push(`${k + 1}. ${r[0]}${k === 0 ? " (largest, read first)" : ""}`));
        txt.push("Set only the following text, spelled exactly as written, and nothing else:");
        ev.rows.forEach((r) => txt.push(`"${r[1]}"`));
        txt.push("Do not add any other words, dates, prices, names, URLs, logos, QR codes or sponsor marks. Do not invent missing details.");
      } else {
        hier.push("1. Event name (largest)\n2. Date and time\n3. Venue\n4. Call to action");
        txt.push('No final text yet. Use these plain placeholder labels exactly, so they can be replaced later: "EVENT NAME", "DATE · TIME", "VENUE", "RSVP". Do not invent a real-looking name, date, venue, URL or any other text.');
      }
      s.push(hier.join("\n")); s.push(txt.join("\n"));
      // 9 deliverables
      s.push("9. DELIVERABLES\n" + (plats.length ? plats.map((p, k) => `${k + 1}. ${p.name}: ${p.w}×${p.h} ${p.unit} (${p.ratio})`).join("\n") + "\nEach format is specified in detail after this art direction." : "One portrait poster (4:5). No platforms chosen yet."));
      s.push("10. SAFE AREAS AND LEGIBILITY\nKeep all text inside each format's safe area. Text must be readable on a phone screen at thumbnail size: strong contrast against its background, no text over busy detail, nothing smaller than needed.");
      s.push("11. CONSISTENT IDENTITY\n" + (plats.length > 1 ? "Every format must clearly be the same campaign: same palette, typography, texture and key graphic. Rebuild the layout for each format's proportions rather than stretching or blindly cropping one image." : "If you make more formats later, keep this palette, typography and texture and recompose for each size."));
      s.push("12. ORIGINALITY\nThe traits above were sampled from real human-made flyers and are principles only. Do not reproduce any existing poster, its composition, artwork, photographs, illustrations or lettering. Avoid generic AI aesthetics: no unnecessary gradients, glow, lens flare, meaningless decoration, fake 3D, invented or gibberish text, or stacked effects.");
      const master = s.join("\n\n");
      const blocks = plats.map((p, k) => ({ p, text: platformBlock(p, k + 1, plats.length) }));
      const tail = plats.length > 1 ? `\n\nStart with format 1 and generate one image per format, in order. After each image, continue with the next format.` : "";
      const full = master + (blocks.length ? "\n\n" + blocks.map((b) => b.text).join("\n\n") : "") + tail;
      return { master, blocks, full };
    }
    let OUT = null;
    function renderOut() {
      if (!S.generated || !PL) { $("#fa-result").hidden = true; return; }
      OUT = build();
      $("#fa-result").hidden = false;
      $("#fa-master").textContent = OUT.master;
      $("#fa-per").innerHTML = OUT.blocks.length ? `<h3>Per platform</h3>` + OUT.blocks.map((b, k) => `<div class="fa-pb">${shape(b.p)}<div><b>${esc(b.p.name)}</b><small>${esc(b.p.w + "×" + b.p.h + " " + b.p.unit)} · ${esc(b.p.ratio)}</small><pre class="fa-pre fa-pre-s" tabindex="0">${esc(b.text)}</pre></div><button type="button" class="btn outline fa-copy-one" data-i="${k}">Copy ${esc(b.p.name)} prompt</button></div>`).join("") : "";
      $("#fa-gen-status").textContent = `Updated · ${S.items.length} elements · ${OUT.blocks.length} ${OUT.blocks.length === 1 ? "format" : "formats"}`;
    }
    $("#fa-gen").addEventListener("click", () => {
      S.generated = true; save();
      track("prompt_generate", { elements: S.items.length, platforms: S.platforms.length, categories: [...new Set(S.items.map((i) => i.cat))].join(","), has_event: eventLines().rows.length > 0 });
      $("#fa-result").scrollIntoView({ behavior: reduceMotion() ? "auto" : "smooth", block: "start" });
    });
    const after = () => { $("#fa-cta").hidden = false; };
    $("#fa-copy-all").addEventListener("click", async () => { if (await copyText(OUT.full, $("#fa-copied"))) { track("prompt_copy", { kind: "complete", platforms: S.platforms.length }); after(); } });
    $("#fa-copy-master").addEventListener("click", async () => { if (await copyText(OUT.master, $("#fa-copied"))) { track("prompt_copy", { kind: "master" }); after(); } });
    $("#fa-per").addEventListener("click", async (e) => {
      const b = e.target.closest(".fa-copy-one"); if (!b) return;
      const bl = OUT.blocks[+b.dataset.i];
      if (await copyText(OUT.master + "\n\n" + bl.text.replace(/^FORMAT \d+ OF \d+/, "FORMAT"), $("#fa-copied"), `Copied ${bl.p.name} prompt`)) { track("prompt_copy", { kind: "platform", platform: bl.p.custom ? "custom" : bl.p.id }); after(); }
    });
    $("#fa-open-gpt").addEventListener("click", async () => {
      await copyText(OUT.full, $("#fa-copied"), "Prompt copied · paste it into ChatGPT");
      track("chatgpt_open"); after();
      window.open("https://chatgpt.com/", "_blank", "noopener");
    });
    $("#fa-download").addEventListener("click", () => {
      const blob = new Blob([OUT.full + "\n\n—\nMade with the Kanpai Flyer Archive Remix Studio · kanpai.events/flyers/studio/\n"], { type: "text/plain" });
      const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "flyer-brief.txt"; a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000); track("prompt_download"); after();
    });
    $("#fa-reset-all").addEventListener("click", () => {
      S = blank(); save(); evForm.reset(); $("#fa-cta").hidden = true;
      $("#fa-gen-status").textContent = "Cleared. Start again from the archive.";
    });

    listeners.push(renderInsp, renderPlats, renderOut);
    renderInsp();
    fetch(ROOT + "data/platforms.json").then((r) => r.json()).then((d) => { PL = d; renderPlats(); renderOut(); })
      .catch(() => { platsEl.textContent = "Platform list failed to load. Refresh to try again."; });
  }

  /* ---------- keep tabs in sync ---------- */
  window.addEventListener("storage", (e) => { if (e.key === STORE_KEY) { try { S = Object.assign(blank(), JSON.parse(e.newValue || "{}")); } catch (_) {} listeners.forEach((f) => f()); } });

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

/* Flyer motion: cards deal in as they scroll into view; opening a flyer flips it
   over and the detail page flips the artwork back in. Off for reduced motion. */
(function () {
  if (!document.body.classList.contains("fa")) return;
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!still && "IntersectionObserver" in window) {
    const cards = [...document.querySelectorAll(".fa-card")];
    const io = new IntersectionObserver((ents) => {
      let n = 0;
      ents.forEach((en) => {
        if (!en.isIntersecting) return;
        const c = en.target;
        io.unobserve(c);
        c.style.setProperty("--d", (n++ * 0.07).toFixed(2) + "s");
        c.classList.add("fa-dealt");
        requestAnimationFrame(() => c.classList.remove("fa-pre"));
        setTimeout(() => { c.classList.remove("fa-dealt"); c.style.removeProperty("--d"); }, 1600);
      });
    }, { rootMargin: "0px 0px -6% 0px" });
    cards.forEach((c, i) => {
      if (c.getBoundingClientRect().top < innerHeight * 0.9 && i > 11) return;
      c.style.setProperty("--tilt", ((i * 37) % 7 - 3) * 0.6 + "deg");
      c.classList.add("fa-pre");
      io.observe(c);
    });
  }
  document.addEventListener("click", (ev) => {
    if (still || ev.defaultPrevented || ev.button !== 0 || ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) return;
    const a = ev.target.closest("a.fa-img[href], .fa-rel a[href]");
    if (!a || a.target === "_blank") return;
    ev.preventDefault();
    a.classList.add("fa-flip");
    setTimeout(() => { location.href = a.href; }, 300);
  });
  addEventListener("pageshow", () => document.querySelectorAll(".fa-flip").forEach((x) => x.classList.remove("fa-flip")));
})();
