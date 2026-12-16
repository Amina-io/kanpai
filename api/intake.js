// Copies a host page or sponsor brief into Notion as Status "New", so Amina can approve it there.
// Formspree stays the source of truth: the forms send there first, and nothing depends on this succeeding.
// It can only add new, unapproved rows. It never reads back or changes existing ones.
const { configured, saveIntake } = require("./_notion");
const { readJson } = require("./_auth");
const FIELDS = {
  host: ["name", "email", "community", "description", "event_type", "frequency", "headcount", "location", "audience", "next_event", "needs", "sponsorship_type", "cash_amount", "sponsor_gets", "sponsor_fit", "wont_accept", "photos", "no_photos_note", "links", "sponsor_ok", "submission_id"],
  sponsor: ["name", "email", "company", "goals", "event_type", "audience", "location", "offers", "cash_amount", "sponsorship_type", "wants", "timing", "wont_accept", "links", "submission_id"]
};
const ORIGIN = /^https:\/\/(www\.)?kanpai\.events$/;

module.exports = async (req, res) => {
  res.setHeader("Cache-Control", "no-store");
  if (req.method !== "POST") return res.status(405).json({ error: "Method not allowed" });
  if (!ORIGIN.test(req.headers.origin || "")) return res.status(403).json({ error: "Not allowed" });
  if (!configured()) return res.status(202).json({ ok: true, saved: false });
  const body = (await readJson(req)) || {};
  const kind = body.source === "Host page form" ? "host" : body.source === "Sponsor brief form" ? "sponsor" : "";
  if (!kind) return res.status(400).json({ error: "Unknown form" });
  const b = {};
  for (const k of FIELDS[kind]) b[k] = typeof body[k] === "string" ? body[k].trim() : "";
  if (!b.name || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(b.email) || !/^K[HS]-[A-Z0-9]{5,12}$/.test(b.submission_id)) return res.status(400).json({ error: "Missing details" });
  try { const r = await saveIntake(kind, b); return res.status(200).json({ ok: true, saved: r === "saved" }); }
  catch (e) { console.error("intake:", e.message); return res.status(502).json({ ok: false }); }
};
