/* Branch feedback endpoint (Vercel serverless function).
 *
 * Storage: Upstash Redis through its REST API. Add the "Upstash Redis" integration
 * to the Vercel project (Storage tab) and it injects KV_REST_API_URL / KV_REST_API_TOKEN.
 * Set FEEDBACK_ADMIN_KEY (any long random string) to be able to read the comments.
 * Without storage the endpoint answers 503 and the page keeps the answer locally.
 *
 *   POST /api/feedback            {kind, id, title, branch, status, comment}
 *   GET  /api/feedback?summary=1  public: who is interested / not relevant per item (no comments)
 *   GET  /api/feedback?admin=KEY  everything (comments included)
 */
"use strict";
const crypto = require("crypto");

const HASH = "tr:feedback";
const KINDS = new Set(["tender", "event", "suggestion"]);
const STATUSES = new Set(["interested", "not_relevant", "known", "comment", "applied", "won", "lost"]);
const USAGE = "tr:usage";
const SEEN = "tr:usage:seen";
const ACTIONS = /^(visit:[\/\w.\-]{0,60}|open_link)$/;
let directory = null;

function creds() {
  const e = process.env;
  let url = e.KV_REST_API_URL || e.UPSTASH_REDIS_REST_URL;
  let token = e.KV_REST_API_TOKEN || e.UPSTASH_REDIS_REST_TOKEN;
  if (!url || !token) {
    // The Vercel integration can use a custom prefix (e.g. STORAGE_REST_API_URL): look for any matching pair.
    const names = Object.keys(e);
    const u = names.find((n) => /_REST_(API_)?URL$/.test(n) && !/READ_ONLY/.test(n) && /^https?:\/\//.test(e[n] || ""));
    if (u) {
      const base = u.replace(/_REST_(API_)?URL$/, "");
      const t = names.find((n) => n.indexOf(base) === 0 && /_REST_(API_)?TOKEN$/.test(n) && !/READ_ONLY/.test(n));
      if (t) { url = e[u]; token = e[t]; }
    }
  }
  return url && token ? {url, token} : null;
}

async function redis(c, cmd) {
  const r = await fetch(c.url, {method: "POST", headers: {Authorization: "Bearer " + c.token, "Content-Type": "application/json"}, body: JSON.stringify(cmd)});
  if (!r.ok) throw new Error("storage " + r.status);
  return (await r.json()).result;
}

function clean(v, max) {
  return String(v == null ? "" : v).replace(/[\u0000-\u001f\u007f]/g, " ").trim().slice(0, max);
}

async function knownBranches(req) {
  if (directory) return directory;
  const host = req.headers["x-forwarded-host"] || req.headers.host;
  const r = await fetch("https://" + host + "/branch_directory.json");
  const d = await r.json();
  const set = new Set();
  Object.values(d.countries || {}).forEach((c) => c.branches.forEach((b) => set.add(b.toLowerCase())));
  directory = set;
  return set;
}

function safeEqual(a, b) {
  const x = Buffer.from(String(a)), y = Buffer.from(String(b));
  return x.length === y.length && crypto.timingSafeEqual(x, y);
}

async function all(c) {
  const flat = (await redis(c, ["HGETALL", HASH])) || [];
  const rows = [];
  for (let i = 1; i < flat.length; i += 2) { try { rows.push(JSON.parse(flat[i])); } catch (e) { /* skip */ } }
  return rows;
}

module.exports = async function handler(req, res) {
  res.setHeader("Cache-Control", "no-store");
  const c = creds();
  try {
    if (req.method === "GET") {
      if (!c) return res.status(503).json({error: "storage_not_configured"});
      const q = req.query || {};
      const rows = await all(c);
      if (q.admin !== undefined) {
        const key = process.env.FEEDBACK_ADMIN_KEY;
        if (!key || !safeEqual(q.admin, key)) return res.status(401).json({error: "unauthorized"});
        const uf = (await redis(c, ["HGETALL", USAGE])) || [];
        const counts = {};
        for (let i = 0; i < uf.length; i += 2) counts[uf[i]] = Number(uf[i + 1]);
        const sf = (await redis(c, ["HGETALL", SEEN])) || [];
        const seen = [];
        for (let i = 1; i < sf.length; i += 2) { try { seen.push(JSON.parse(sf[i])); } catch (e) { /* skip */ } }
        return res.status(200).json({rows, usage: counts, seen});
      }
      const sum = {};
      rows.forEach((r) => {
        if (r.kind === "suggestion") return;
        const k = r.kind + "|" + r.id;
        const s = sum[k] || (sum[k] = {interested: [], not_relevant: 0, known: [], applied: [], won: [], lost: []});
        if (r.status === "interested") s.interested.push(r.branch);
        else if (r.status === "known") s.known.push(r.branch);
        else if (r.status === "not_relevant") s.not_relevant += 1;
        else if (s[r.status] && Array.isArray(s[r.status])) s[r.status].push(r.branch);
      });
      return res.status(200).json(sum);
    }
    if (req.method === "POST" && req.query && req.query.usage !== undefined) {
      if (!c) return res.status(503).json({error: "storage_not_configured"});
      const b = typeof req.body === "string" ? JSON.parse(req.body || "{}") : (req.body || {});
      const branch = clean(b.branch, 120), action = clean(b.action, 70);
      if (!ACTIONS.test(action) || !branch || !(await knownBranches(req)).has(branch.toLowerCase())) return res.status(400).json({error: "bad_request"});
      const now = new Date().toISOString(), key = branch.toLowerCase();
      const day = now.slice(0, 10);
      await redis(c, ["HINCRBY", USAGE, key + "|" + (action.indexOf("visit:") === 0 ? "visit" : action), 1]);
      await redis(c, ["HINCRBY", USAGE, key + "|day|" + day, 1]);
      const prev = await redis(c, ["HGET", SEEN, key]);
      let first = now;
      if (prev) { try { first = JSON.parse(prev).first || now; } catch (e) { /* ignore */ } }
      await redis(c, ["HSET", SEEN, key, JSON.stringify({branch, country: clean(b.country, 60), first, last: now})]);
      return res.status(200).json({ok: true});
    }
    if (req.method === "POST") {
      if (!c) return res.status(503).json({error: "storage_not_configured"});
      const b = typeof req.body === "string" ? JSON.parse(req.body || "{}") : (req.body || {});
      const row = {
        kind: clean(b.kind, 10), id: clean(b.id, 200), title: clean(b.title, 200),
        branch: clean(b.branch, 120), country: clean(b.country, 60), status: clean(b.status, 20),
        comment: clean(b.comment, 500), ts: new Date().toISOString(),
      };
      if (!KINDS.has(row.kind) || !row.id || !STATUSES.has(row.status)) return res.status(400).json({error: "bad_request"});
      if (!row.branch || !(await knownBranches(req)).has(row.branch.toLowerCase())) return res.status(400).json({error: "unknown_branch"});
      // a comment alone keeps the previous status of that branch for the item
      const field = row.kind + "|" + row.id + "|" + row.branch.toLowerCase();
      if (row.status === "comment") {
        const prev = await redis(c, ["HGET", HASH, field]);
        if (prev) { try { row.status = JSON.parse(prev).status || "comment"; } catch (e) { /* ignore */ } }
      }
      await redis(c, ["HSET", HASH, field, JSON.stringify(row)]);
      return res.status(200).json({ok: true});
    }
    res.setHeader("Allow", "GET, POST");
    return res.status(405).json({error: "method_not_allowed"});
  } catch (e) {
    return res.status(500).json({error: "server_error"});
  }
};
