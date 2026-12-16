// Approved host pages, for logged-in sponsors only. Host data lives in Notion, never in this public repo.
const { readSession } = require("./_auth");
const { configured, approvedHosts, sponsorBrief } = require("./_notion");
const { rank } = require("./_match");

module.exports = async (req, res) => {
  res.setHeader("Cache-Control", "private, no-store");
  let session;
  try { session = readSession(req); } catch { return res.status(500).json({ error: "Login isn't set up yet." }); }
  if (!session) return res.status(401).json({ error: "Please log in." });
  if (!configured()) return res.status(500).json({ error: "Host pages aren't connected yet." });
  try {
    const hosts = await approvedHosts();
    const brief = await sponsorBrief(session.e).catch(() => null); // no brief just means no suggestions
    return res.status(200).json({ sponsor: session.e, hasBrief: !!brief, hosts: rank(brief, hosts) });
  } catch (e) {
    console.error("hosts:", e.message);
    return res.status(502).json({ error: "Couldn't load hosts right now." });
  }
};
