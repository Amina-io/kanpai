// node --test tests/api.test.js   (Notion is faked; nothing leaves the machine)
const test = require("node:test"), assert = require("node:assert");
process.env.SESSION_SECRET = "test-secret-test-secret"; process.env.SPONSOR_LOGINS = JSON.stringify({ "Sam@Example.test": "pw-123456" });
const hostsApi = require("../api/hosts"), login = require("../api/login"), intake = require("../api/intake");
const { match } = require("../api/_match");

const rt = s => ({ rich_text: s ? [{ plain_text: s }] : [] }), sel = s => ({ select: s ? { name: s } : null });
const host = (id, over = {}) => ({ id, properties: Object.assign({
  "Name": { title: [{ plain_text: "SECRET-NAME" }] }, "Email": { email: "SECRET@x.test" }, "Notes": rt("SECRET-NOTE"), "Sponsor fit": rt("SECRET-FIT"), "Won't accept": rt("SECRET-AVOID"),
  "Role": sel("Host"), "Status": sel("Approved"), "Sponsor consent": { checkbox: true }, "Organization": rt("Long Table"), "Description": rt("A monthly dinner for founders"),
  "Gathering types": rt("Dinner, Salon"), "Needs": rt("Cash, Food"), "Cash per event": rt("$500–$1k"), "Location": rt("Mission, San Francisco"), "Audience": rt("Founders and designers"),
  "Sponsorship type": rt("Open to either"), "Photos": rt("javascript:alert(1)"), "Links": rt("lu.ma/x\n@x") }, over) });
const sponsorRow = { id: "s1", properties: { "Role": sel("Sponsor"), "Needs": rt("Cash"), "Gathering types": rt("Dinner"), "Cash per event": rt("$1k–$5k"), "Location": rt("San Francisco"), "Audience": rt("early founders"), "Won't accept": rt("") } };

let calls = [], rows = [], sponsorRows = [], existing = [];
global.fetch = async (url, o) => { const b = JSON.parse(o.body); calls.push([url, b]);
  const f = JSON.stringify(b.filter || {});
  const results = /pages$/.test(url) ? undefined : f.includes("Submission ID") ? existing : f.includes('"Sponsor"') ? sponsorRows : rows;
  return { ok: true, json: async () => ({ results, has_more: false }) }; };
const run = async (fn, req) => { const out = { headers: {} }; const res = { setHeader: (k, v) => out.headers[k] = v, status: c => (out.code = c, res), json: j => (out.body = j, out) };
  await fn({ headers: {}, method: "GET", ...req }, res); return out; };
const connect = on => { process.env.NOTION_TOKEN = on ? "t" : ""; process.env.NOTION_HOSTS_DB = on ? "db" : ""; };
const cookie = async () => (await run(login, { method: "POST", body: { email: "sam@example.test", password: "pw-123456" } })).headers["Set-Cookie"].split(";")[0];

test("hosts need a valid login", async () => {
  connect(true); rows = [host("a")];
  assert.equal((await run(hostsApi, {})).code, 401);
  assert.equal((await run(hostsApi, { headers: { cookie: "kanpai_sponsor=abc.def" } })).code, 401);
  assert.equal((await run(login, { method: "POST", body: { email: "sam@example.test", password: "nope" } })).code, 401);
  assert.equal((await run(login, { method: "POST", body: { email: "x@example.test", password: "" } })).code, 401);
});
test("only approved, consenting hosts appear, with no private fields", async () => {
  connect(true); sponsorRows = [];
  rows = [host("aaaaaaaa1"), host("b", { Status: sel("New") }), host("c", { Status: sel("Declined") }), host("d", { "Sponsor consent": { checkbox: false } }), host("e", { Role: sel("Sponsor") })];
  const r = await run(hostsApi, { headers: { cookie: await cookie() } });
  assert.equal(r.code, 200); assert.equal(r.body.hosts.length, 1);
  const json = JSON.stringify(r.body.hosts); assert.ok(!json.includes("SECRET"), json); assert.ok(!json.includes("javascript:"));
  assert.equal(r.headers["Cache-Control"], "private, no-store");
});
test("suggestions rank by fit and explain themselves", async () => {
  connect(true); sponsorRows = [sponsorRow];
  rows = [host("no", { Organization: rt("Space only"), Needs: rt("Space") }), host("yes")];
  const r = await run(hostsApi, { headers: { cookie: await cookie() } });
  assert.deepEqual(r.body.hosts.map(h => [h.title, h.fit.suggested]), [["Long Table", true], ["Space only", false]]);
  assert.ok(r.body.hosts[0].fit.reasons.some(x => x.includes("budget")));
});
test("match flags alcohol and over-budget asks", () => {
  const h = { needs: ["Cash", "Alcoholic drinks"], types: ["Party"], cash: "$5k+", location: "SF", audience: "", description: "", sponsorshipType: "One event" };
  const m = match({ offers: ["Cash"], types: ["Party"], cash: "Under $250", sponsorshipType: "One event", location: "San Francisco", audience: "", avoid: "no alcohol" }, h);
  assert.equal(m.cautions.length, 2); assert.equal(m.suggested, false);
  assert.equal(match({ offers: ["Other"], types: ["Other"], cash: "", sponsorshipType: "", location: "", audience: "", avoid: "" }, { ...h, needs: ["Other"], types: ["Other"] }).suggested, false);
});
const ok = { source: "Host page form", name: "A", email: "A@x.test", community: "C", submission_id: "KH-ABCDE1234", sponsor_ok: "Yes", needs: "Cash, Food", location: "Oakland", Status: "Approved", role: "Sponsor", description: "x".repeat(5000) };
const post = (body, origin = "https://www.kanpai.events") => run(intake, { method: "POST", headers: { origin }, body });
test("intake always saves as New and ignores unknown fields", async () => {
  connect(true); existing = []; calls = [];
  assert.equal((await post(ok)).code, 200);
  const p = calls.find(c => /pages$/.test(c[0]))[1].properties;
  assert.equal(p.Status.select.name, "New"); assert.equal(p.Role.select.name, "Host"); assert.equal(p.City.select.name, "Somewhere else"); assert.equal(p.Email.email, "a@x.test");
  assert.ok(p.Description.rich_text[0].text.content.length <= 2000); assert.equal(p["Sponsor consent"].checkbox, true);
});
test("intake property names all exist in the Notion database", async () => {
  connect(true); existing = []; calls = [];
  await post(ok); await post({ ...ok, source: "Sponsor brief form", submission_id: "KS-ABCDE1234", offers: "Cash", goals: "Hiring" });
  const schema = ["Name","Email","Role","Status","City","Submission ID","Organization","Gathering types","Location","Audience","Needs","Sponsorship type","Cash per event","Sponsor gets","Won't accept","Links","Description","Frequency","Headcount","Next event","Photos","Plan for the night","Sponsor fit","Sponsor consent"];
  const pages = calls.filter(c => /pages$/.test(c[0])); assert.equal(pages.length, 2);
  for (const c of pages) for (const k of Object.keys(c[1].properties)) assert.ok(schema.includes(k), k);
});
test("intake refuses other sites, bad data, duplicates, and is quiet before setup", async () => {
  connect(true); assert.equal((await post(ok, "https://evil.test")).code, 403);
  assert.equal((await post({ ...ok, email: "nope" })).code, 400); assert.equal((await post({ ...ok, source: "x" })).code, 400);
  existing = [{}]; calls = []; assert.equal((await post(ok)).body.saved, false); assert.ok(!calls.some(c => /pages$/.test(c[0])));
  connect(false); calls = []; assert.equal((await post(ok)).code, 202); assert.equal(calls.length, 0);
});
