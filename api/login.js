const { checkLogin, makeSession, cookie, MAX_AGE, readJson } = require("./_auth");

module.exports = async (req, res) => {
  res.setHeader("Cache-Control", "no-store");
  if (req.method === "DELETE") { // log out
    res.setHeader("Set-Cookie", cookie("", 0));
    return res.status(200).json({ ok: true });
  }
  if (req.method !== "POST") return res.status(405).json({ error: "Method not allowed" });
  const { email, password } = await readJson(req);
  // small delay blunts password guessing
  await new Promise(r => setTimeout(r, 400));
  try {
    if (!checkLogin(email, password)) return res.status(401).json({ error: "That email and password don't match." });
    res.setHeader("Set-Cookie", cookie(makeSession(String(email).trim()), MAX_AGE));
    return res.status(200).json({ ok: true });
  } catch (e) {
    return res.status(500).json({ error: "Login isn't set up yet." });
  }
};
