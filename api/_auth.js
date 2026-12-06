// Shared helpers for sponsor sessions. Files starting with "_" are not exposed as routes on Vercel.
const crypto = require("crypto");

const COOKIE = "kanpai_sponsor";
const MAX_AGE = 60 * 60 * 24 * 30; // 30 days

function secret() {
  const s = process.env.SESSION_SECRET;
  if (!s || s.length < 16) throw new Error("SESSION_SECRET is missing or too short");
  return s;
}

// SPONSOR_LOGINS is JSON: {"sponsor@company.com": "their-password", ...}
function logins() {
  try { return JSON.parse(process.env.SPONSOR_LOGINS || "{}"); } catch { return {}; }
}

function safeEqual(a, b) {
  const x = Buffer.from(String(a)), y = Buffer.from(String(b));
  return x.length === y.length && crypto.timingSafeEqual(x, y);
}

function checkLogin(email, password) {
  const e = String(email || "").trim().toLowerCase();
  const table = logins();
  const key = Object.keys(table).find(k => k.trim().toLowerCase() === e);
  return key ? safeEqual(table[key], password || "") : false;
}

function sign(value) {
  return crypto.createHmac("sha256", secret()).update(value).digest("base64url");
}

function makeSession(email) {
  const body = Buffer.from(JSON.stringify({ e: email.toLowerCase(), x: Math.floor(Date.now() / 1000) + MAX_AGE })).toString("base64url");
  return body + "." + sign(body);
}

function readSession(req) {
  const raw = (req.headers.cookie || "").split(/;\s*/).find(c => c.startsWith(COOKIE + "="));
  if (!raw) return null;
  const [body, sig] = raw.slice(COOKIE.length + 1).split(".");
  if (!body || !sig || !safeEqual(sig, sign(body))) return null;
  try {
    const data = JSON.parse(Buffer.from(body, "base64url").toString());
    if (data.x < Math.floor(Date.now() / 1000)) return null;
    if (!logins()[Object.keys(logins()).find(k => k.toLowerCase() === data.e)]) return null; // revoked
    return data;
  } catch { return null; }
}

function cookie(value, maxAge) {
  return `${COOKIE}=${value}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=${maxAge}`;
}

async function readJson(req) {
  if (req.body && typeof req.body === "object") return req.body;
  if (typeof req.body === "string") { try { return JSON.parse(req.body); } catch { return {}; } }
  const chunks = []; for await (const c of req) chunks.push(c);
  try { return JSON.parse(Buffer.concat(chunks).toString() || "{}"); } catch { return {}; }
}

module.exports = { COOKIE, MAX_AGE, checkLogin, makeSession, readSession, cookie, readJson };
