// Returns host profiles to logged-in sponsors only. Host data lives in Notion, never in this public repo.
// Env: NOTION_TOKEN, NOTION_HOSTS_DB (the "Kanpai signups" database id).
// Shows rows where Role = Host. Set "Hide from sponsors" via Status if you add such an option later.
const { readSession } = require("./_auth");

const text = p => (p && (p.title || p.rich_text) || []).map(t => t.plain_text).join("").trim();
const select = p => (p && p.select && p.select.name) || "";
const multi = p => (p && p.multi_select || []).map(o => o.name);
const slug = (s, id) => (s || "host").toLowerCase().normalize("NFKD").replace(/[^\w\s-]/g, "").trim().replace(/\s+/g, "-").slice(0, 40) + "-" + id.replace(/-/g, "").slice(0, 6);

function toHost(page) {
  const p = page.properties || {};
  let name = text(p["Name"]);
  if (/@/.test(name)) name = ""; // older rows used the email as the title; never show emails
  const org = text(p["Organization"]);
  const display = org || name || select(p["Event type"]) || "Community host";
  return {
    id: slug(display, page.id),
    name,
    organization: org,
    title: display,
    eventType: select(p["Event type"]),
    city: select(p["City"]),
    about: text(p["Notes"]),
    link: (p["Past events link"] && p["Past events link"].url) || "",
    cadence: select(p["Cadence"]),
    offers: multi(p["Offer type"]),
    status: select(p["Status"])
  };
}

async function fetchHosts() {
  if (process.env.HOSTS_JSON) return JSON.parse(process.env.HOSTS_JSON); // local testing only
  const token = process.env.NOTION_TOKEN, db = process.env.NOTION_HOSTS_DB;
  if (!token || !db) throw new Error("Notion is not connected");
  const out = []; let cursor;
  do {
    const r = await fetch(`https://api.notion.com/v1/databases/${db}/query`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}`, "Notion-Version": "2022-06-28", "Content-Type": "application/json" },
      body: JSON.stringify({
        filter: { and: [
          { property: "Role", select: { equals: "Host" } },
          { property: "City", select: { equals: "San Francisco" } }
        ] },
        page_size: 100, start_cursor: cursor
      })
    });
    if (!r.ok) throw new Error("Notion error " + r.status);
    const j = await r.json();
    out.push(...j.results.map(toHost));
    cursor = j.has_more ? j.next_cursor : undefined;
  } while (cursor);
  // skip test rows and rows with nothing to show
  return out.filter(h => h.name || h.organization || h.about || h.link);
}

module.exports = async (req, res) => {
  res.setHeader("Cache-Control", "private, no-store");
  let session;
  try { session = readSession(req); } catch { return res.status(500).json({ error: "Login isn't set up yet." }); }
  if (!session) return res.status(401).json({ error: "Please log in." });
  try {
    const hosts = await fetchHosts();
    return res.status(200).json({ sponsor: session.e, hosts });
  } catch (e) {
    return res.status(502).json({ error: "Couldn't load hosts right now." });
  }
};
