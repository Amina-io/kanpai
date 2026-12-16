// Reads and writes the private "Kanpai signups" Notion database. Env: NOTION_TOKEN, NOTION_HOSTS_DB.
// Default deny: sponsors only ever receive what toHost() returns. Name, Email, Notes, "Sponsor fit" and
// "Won't accept" are for Kanpai and must never be added to it.
const API = "https://api.notion.com/v1";
const APPROVED = ["Approved", "Listed"]; // set Status to one of these in Notion to show a host to sponsors

const configured = () => !!(process.env.NOTION_TOKEN && process.env.NOTION_HOSTS_DB);

async function call(path, body) {
  const r = await fetch(API + path, {
    method: "POST",
    headers: { Authorization: `Bearer ${process.env.NOTION_TOKEN}`, "Notion-Version": "2022-06-28", "Content-Type": "application/json" },
    body: JSON.stringify(body)
  });
  if (!r.ok) throw new Error("Notion error " + r.status);
  return r.json();
}

async function query(filter, sorts) {
  const out = []; let cursor;
  do {
    const j = await call(`/databases/${process.env.NOTION_HOSTS_DB}/query`, { filter, sorts, page_size: 100, start_cursor: cursor });
    out.push(...j.results); cursor = j.has_more ? j.next_cursor : undefined;
  } while (cursor);
  return out;
}

const text = p => ((p && (p.title || p.rich_text)) || []).map(t => t.plain_text).join("").trim();
const select = p => (p && p.select && p.select.name) || "";
const list = s => String(s || "").split(",").map(x => x.trim()).filter(Boolean);
const httpUrl = s => { try { const u = new URL(s); return /^https?:$/.test(u.protocol) ? u.href : ""; } catch { return ""; } };

function toHost(page) {
  const p = page.properties || {};
  const title = text(p["Organization"]) || "Community host";
  const slug = title.toLowerCase().normalize("NFKD").replace(/[^\w\s-]/g, "").trim().replace(/\s+/g, "-").slice(0, 40) || "host";
  return {
    id: slug + "-" + page.id.replace(/-/g, "").slice(-8),
    title,
    description: text(p["Description"]),
    types: list(text(p["Gathering types"])),
    frequency: text(p["Frequency"]),
    headcount: text(p["Headcount"]),
    location: text(p["Location"]),
    audience: text(p["Audience"]),
    nextEvent: text(p["Next event"]),
    needs: list(text(p["Needs"])),
    sponsorshipType: text(p["Sponsorship type"]),
    cash: text(p["Cash per event"]),
    gets: list(text(p["Sponsor gets"])),
    photos: httpUrl(text(p["Photos"])),
    plan: text(p["Plan for the night"]),
    links: text(p["Links"]).split(/\n/).map(x => x.trim()).filter(Boolean)
  };
}

async function approvedHosts() {
  const rows = await query({ and: [
    { property: "Role", select: { equals: "Host" } },
    { property: "Sponsor consent", checkbox: { equals: true } },
    { or: APPROVED.map(s => ({ property: "Status", select: { equals: s } })) }
  ] });
  // Checked again here so a changed filter can never expose a host who wasn't approved.
  return rows.filter(r => {
    const p = r.properties || {};
    return select(p["Role"]) === "Host" && APPROVED.includes(select(p["Status"])) && !!(p["Sponsor consent"] && p["Sponsor consent"].checkbox);
  }).map(toHost);
}

async function sponsorBrief(email) {
  const rows = await query({ and: [
    { property: "Role", select: { equals: "Sponsor" } },
    { property: "Email", email: { equals: email } }
  ] }, [{ timestamp: "created_time", direction: "descending" }]);
  for (const r of rows) {
    const p = r.properties || {};
    const brief = {
      offers: list(text(p["Needs"])), types: list(text(p["Gathering types"])), cash: text(p["Cash per event"]),
      sponsorshipType: text(p["Sponsorship type"]), location: text(p["Location"]), audience: text(p["Audience"]), avoid: text(p["Won't accept"])
    };
    if (brief.offers.length) return brief;
  }
  return null;
}

const MAX = 1900; // Notion allows 2,000 characters per text block
const rt = v => ({ rich_text: v ? [{ text: { content: String(v).slice(0, MAX) } }] : [] });
const cityOf = s => /san francisco|\bsf\b/i.test(s) ? "San Francisco" : /los angeles|\bla\b/i.test(s) ? "Los Angeles" : /new york|\bnyc\b|brooklyn/i.test(s) ? "New York" : "Somewhere else";

async function saveIntake(kind, b) {
  const host = kind === "host";
  const seen = await query({ property: "Submission ID", rich_text: { equals: b.submission_id } });
  if (seen.length) return "duplicate";
  const props = {
    "Name": { title: [{ text: { content: b.name.slice(0, 200) } }] },
    "Email": { email: b.email.toLowerCase() },
    "Role": { select: { name: host ? "Host" : "Sponsor" } },
    "Status": { select: { name: "New" } },
    "City": { select: { name: cityOf(b.location || "") } },
    "Submission ID": rt(b.submission_id),
    "Organization": rt(host ? b.community : b.company),
    "Gathering types": rt(b.event_type),
    "Location": rt(b.location),
    "Audience": rt(b.audience),
    "Needs": rt(host ? b.needs : b.offers),
    "Sponsorship type": rt(b.sponsorship_type),
    "Cash per event": rt(b.cash_amount),
    "Sponsor gets": rt(host ? b.sponsor_gets : b.wants),
    "Won't accept": rt(b.wont_accept),
    "Links": rt(b.links)
  };
  if (host) Object.assign(props, {
    "Description": rt(b.description), "Frequency": rt(b.frequency), "Headcount": rt(b.headcount), "Next event": rt(b.next_event),
    "Photos": rt(b.photos), "Plan for the night": rt(b.no_photos_note), "Sponsor fit": rt(b.sponsor_fit),
    "Sponsor consent": { checkbox: b.sponsor_ok === "Yes" }
  }); else Object.assign(props, { "Description": rt(b.goals), "Next event": rt(b.timing) });
  await call("/pages", { parent: { database_id: process.env.NOTION_HOSTS_DB }, properties: props });
  return "saved";
}

module.exports = { configured, approvedHosts, sponsorBrief, saveIntake, toHost, cityOf };
