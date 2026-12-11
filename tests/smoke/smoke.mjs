// Deployment smoke test for the Flyer Archive.
// Usage: BASE_URL=https://www.kanpai.events node tests/smoke/smoke.mjs
// Needs: npm i -D playwright && npx playwright install chromium webkit
//
// 1. HTTP: every published flyer URL (from flyers/sitemap.xml on the target),
//    with and without trailing slash, plus key assets. Non-2xx after redirects fails.
// 2. Browser (Chromium desktop + WebKit 390px): the full journey from the
//    no-slash entry URL /flyers -> filter -> detail -> collect colour/type/texture
//    from three flyers -> tray -> Build my flyer -> event form -> Partiful, Luma,
//    Instagram, X -> generate -> copy -> Open ChatGPT -> reload persistence.
//    Production form submissions (formspree) are blocked. Any uncaught page error fails.
import { chromium, webkit } from "playwright";

const BASE = (process.env.BASE_URL || "https://www.kanpai.events").replace(/\/$/, "");
const fails = [];
const fail = (m) => { fails.push(m); console.error("FAIL", m); };
const ok = (m) => console.log("ok  ", m);

async function httpChecks() {
  const sm = await fetch(`${BASE}/flyers/sitemap.xml`);
  if (!sm.ok) return fail(`sitemap ${sm.status}`);
  const urls = [...(await sm.text()).matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => new URL(m[1]).pathname);
  const paths = new Set(["/flyers", "/flyers/", "/flyers/studio", "/flyers/studio/", "/flyers/flyers.js",
    "/flyers/flyers.css", "/flyers/data/flyers.json", "/flyers/data/platforms.json", "/css/kanpai.css"]);
  for (const p of urls) { paths.add(p); paths.add(p.replace(/\/$/, "")); }
  const list = [...paths];
  let bad = 0;
  for (let i = 0; i < list.length; i += 16) {
    await Promise.all(list.slice(i, i + 16).map(async (p) => {
      const r = await fetch(BASE + p, { redirect: "follow" });
      if (!r.ok) { bad++; fail(`HTTP ${r.status} ${p}`); }
    }));
  }
  if (urls.length < 100) fail(`sitemap lists only ${urls.length} URLs`);
  ok(`HTTP: ${list.length} URLs checked (${urls.length} in sitemap), ${bad} bad`);
}

async function journey(browserType, name, ctxOpts) {
  const browser = await browserType.launch();
  const ctx = await browser.newContext(ctxOpts);
  const page = await ctx.newPage();
  const errs = [];
  page.on("pageerror", (e) => errs.push(e.message));
  page.on("response", (r) => { if (r.status() >= 400 && r.url().startsWith(BASE)) errs.push(`${r.status()} ${r.url()}`); });
  await ctx.route(/formspree\.io/, (r) => r.fulfill({ status: 200, body: "{}", contentType: "application/json" }));
  await ctx.route(/chatgpt\.com/, (r) => r.fulfill({ status: 200, body: "<title>stub</title>", contentType: "text/html" }));
  const step = async (label, fn) => { try { await fn(); ok(`${name}: ${label}`); } catch (e) { fail(`${name}: ${label}: ${e.message.split("\n")[0]}`); throw e; } };

  try {
    await step("gallery via no-slash /flyers", async () => {
      await page.goto(`${BASE}/flyers`);
      if (!new URL(page.url()).pathname.endsWith("/flyers/")) throw new Error(`not redirected: ${page.url()}`);
      await page.locator("#fa-grid a[href]").first().waitFor();
    });
    await step("filter", async () => {
      await page.locator('.fa-sw[data-colour="blue"]').click();
      await page.locator("#fa-status").filter({ hasText: /\d+ of \d+ flyers/ }).waitFor();
      if (!page.url().includes("colour=blue")) throw new Error("filter not mirrored in URL");
      const vis = await page.locator("#fa-grid .fa-card:not([hidden])").count();
      const all = await page.locator("#fa-grid .fa-card").count();
      if (!(vis > 0 && vis < all)) throw new Error(`filter shows ${vis}/${all}`);
    });
    const addFrom = async (prefix) => {
      const b = page.locator(`button.fa-add[aria-label^="${prefix}"]`).first();
      await b.scrollIntoViewIfNeeded(); await b.click();
      if ((await b.getAttribute("aria-pressed")) !== "true") throw new Error(`${prefix} not pressed`);
    };
    await step("open flyer 1 by clicking a card + collect palette", async () => {
      await page.locator("#fa-grid .fa-card:not([hidden]) a.fa-img").first().click();
      await page.waitForLoadState();
      if ((await page.title()).match(/404|not found/i)) throw new Error("404 page");
      await page.getByText("Visual DNA").first().waitFor();
      await addFrom("Add palette:");
    });
    await step("flyer 2 + collect typography", async () => {
      await page.goto(`${BASE}/flyers/1936-machine-age-revue-cog`); await addFrom("Add type:");
    });
    await step("flyer 3 + collect texture", async () => {
      await page.goto(`${BASE}/flyers/1936-art-centre-membership-arrows-radiating-from/`); await addFrom("Add texture:");
    });
    await step("tray shows 3 selections, Build my flyer", async () => {
      const n = await page.evaluate(() => JSON.parse(localStorage.getItem("kanpai-remix-v1") || "{}").items?.length || 0);
      if (n < 3) throw new Error(`store has ${n} items`);
      const build = page.locator("a.fa-tb-build, a[href$='studio/#st-a']").filter({ visible: true }).first();
      await build.click(); await page.waitForURL(/\/flyers\/studio\//);
      await page.locator("#fa-insp .fa-st-refs").waitFor();
    });
    await step("event info + formats", async () => {
      const f = { name: "Smoke Test Night", type: "supper club", when: "Sat 1 Jan · 8pm", where: "Test Hall", cta: "RSVP example.com", org: "QA" };
      for (const [k, v] of Object.entries(f)) await page.fill(`#fa-ev [name=${k}]`, v);
      await page.locator("#fa-plats .fa-plat").first().waitFor();
      for (const id of ["partiful", "luma", "ig_portrait", "x"]) {
        const b = page.locator(`.fa-plat[data-plat="${id}"]`);
        if ((await b.getAttribute("aria-pressed")) !== "true") await b.click();
        if ((await b.getAttribute("aria-pressed")) !== "true") throw new Error(`${id} not selected`);
      }
    });
    await step("generate + copy + open ChatGPT", async () => {
      await page.click("#fa-gen");
      await page.locator("#fa-result").waitFor({ state: "visible" });
      const txt = await page.locator("#fa-master").innerText();
      if (!txt.includes("Smoke Test Night") || txt.length < 300) throw new Error("prompt incomplete");
      await page.click("#fa-copy-all");
      await page.locator("#fa-copied").filter({ hasText: /\S/ }).waitFor();
      const [popup] = await Promise.all([page.waitForEvent("popup"), page.click("#fa-open-gpt")]);
      if (!popup.url().includes("chatgpt.com")) throw new Error(`popup ${popup.url()}`);
      await popup.close();
    });
    await step("reload keeps brief", async () => {
      await page.reload();
      if ((await page.inputValue("#fa-ev [name=name]")) !== "Smoke Test Night") throw new Error("event name lost");
      if (await page.locator('.fa-plat[data-plat="luma"][aria-pressed="true"]').count() !== 1) throw new Error("platforms lost");
      if (await page.locator("#fa-insp .fa-st-refs a").count() < 3) throw new Error("inspiration lost");
    });
    await step("direct no-slash studio URL loads JS", async () => {
      const p2 = await ctx.newPage(); await p2.goto(`${BASE}/flyers/studio`);
      await p2.locator("#fa-plats .fa-plat").first().waitFor(); await p2.close();
    });
  } catch (_) { /* recorded */ }
  for (const e of errs) fail(`${name}: ${e}`);
  await browser.close();
}

await httpChecks();
await journey(chromium, "chromium-desktop", { viewport: { width: 1366, height: 900 }, permissions: ["clipboard-read", "clipboard-write"] });
await journey(webkit, "webkit-390", { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
console.log(fails.length ? `\n${fails.length} FAILURE(S)` : "\nALL PASSED");
process.exit(fails.length ? 1 : 0);
