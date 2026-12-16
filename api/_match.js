// First-pass matching: compares what a sponsor offers with what a host asked for, and says why.
// It only suggests. Amina makes every introduction, and the host approves every sponsor.
const BANDS = ["Under $250", "$250–$500", "$500–$1k", "$1k–$5k", "$5k+"];
const STOP = new Set("about after also anyone around been community communities from have into like local more mostly other people really some than that their them they this very want what where which will with work working your".split(" "));
const words = s => new Set((String(s).toLowerCase().match(/[a-z]{4,}/g) || []).map(w => w.replace(/s$/, "")).filter(w => !STOP.has(w) && !STOP.has(w + "s")));
const both = (a, b) => a.filter(x => x !== "Other" && b.includes(x));
const city = s => /san francisco|\bsf\b/i.test(s) ? "san francisco" : /los angeles|\bla\b/i.test(s) ? "los angeles" : /new york|\bnyc\b|brooklyn/i.test(s) ? "new york" : "";

function match(brief, host) {
  const reasons = [], cautions = [];
  let score = 0;
  const shared = both(brief.offers, host.needs);
  const want = BANDS.indexOf(host.cash), have = BANDS.indexOf(brief.cash);
  if (shared.length) { score += 3 * Math.min(shared.length, 3); reasons.push("They need " + shared.map(s => /^AI/.test(s) ? s : s.toLowerCase()).join(" and ") + ", which you offer"); }
  if (shared.includes("Cash") && want >= 0 && have >= 0) {
    if (have >= want) { score += 2; reasons.push("Their cash ask fits your budget"); }
    else { score -= 2; cautions.push("Their cash ask is above your budget"); }
  }
  const types = both(brief.types, host.types);
  if (types.length) { score += 2; reasons.push("You're interested in: " + types.join(", ").toLowerCase()); }
  const a = city(brief.location), b = city(host.location);
  if (a && a === b) { score += 1; reasons.push("Same city"); }
  const hw = words(host.audience + " " + host.description);
  const overlap = [...words(brief.audience)].filter(w => hw.has(w)).slice(0, 3);
  if (overlap.length) { score += overlap.length; reasons.push("Similar crowd: " + overlap.join(", ")); }
  const st = [brief.sponsorshipType, host.sponsorshipType];
  if (st[0] && st[1] && (st.includes("Open to either") || st[0] === st[1])) score += 1;
  if (/alcohol|liquor|booze/i.test(brief.avoid) && host.needs.includes("Alcoholic drinks")) { score -= 3; cautions.push("They're also asking for alcoholic drinks"); }
  // no overlap between the ask and the offer is never a suggestion, however similar the crowd
  return { score, suggested: shared.length > 0 && score >= 4, reasons, cautions };
}

function rank(brief, hosts) {
  if (!brief) return hosts;
  return hosts.map(h => { const { score, ...fit } = match(brief, h); return { s: score, h: { ...h, fit } }; })
    .sort((x, y) => (y.h.fit.suggested - x.h.fit.suggested) || y.s - x.s).map(x => x.h);
}
module.exports = { match, rank };
