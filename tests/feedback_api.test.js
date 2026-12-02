// node --test tests/feedback_api.test.js
const test = require("node:test");
const assert = require("node:assert");
const handler = require("../site/api/feedback.js");

function fakeRedis() {
  const hash = {};
  global.fetch = async (url, opts) => {
    if (String(url).endsWith("branch_directory.json")) {
      return {ok: true, json: async () => ({countries: {ES: {name: "Spain", branches: ["AGS Madrid"]}}})};
    }
    const cmd = JSON.parse(opts.body);
    let result = null;
    if (cmd[0] === "HSET") { hash[cmd[2]] = cmd[3]; result = 1; }
    else if (cmd[0] === "HGET") result = hash[cmd[2]] || null;
    else if (cmd[0] === "HGETALL") result = Object.entries(hash).flat();
    return {ok: true, json: async () => ({result})};
  };
}
function call(method, {body, query} = {}) {
  return new Promise((resolve) => {
    const res = {headers: {}, setHeader(k, v) { this.headers[k] = v; }, status(c) { this.code = c; return this; }, json(o) { resolve({code: this.code, body: o}); return this; }};
    handler({method, body, query, headers: {host: "x.test"}}, res);
  });
}

test("503 without storage", async () => {
  delete process.env.KV_REST_API_URL; delete process.env.KV_REST_API_TOKEN;
  assert.strictEqual((await call("GET", {query: {summary: "1"}})).code, 503);
});

test("post, comment keeps status, summary and admin", async () => {
  process.env.KV_REST_API_URL = "https://r.test"; process.env.KV_REST_API_TOKEN = "t"; process.env.FEEDBACK_ADMIN_KEY = "secret-key";
  fakeRedis();
  const ok = await call("POST", {body: {kind: "tender", id: "u1", title: "T", branch: "AGS Madrid", status: "interested"}});
  assert.strictEqual(ok.code, 200);
  await call("POST", {body: {kind: "tender", id: "u1", branch: "AGS Madrid", status: "comment", comment: "We bid last year"}});
  const sum = await call("GET", {query: {summary: "1"}});
  assert.deepStrictEqual(sum.body["tender|u1"].interested, ["AGS Madrid"]);
  assert.ok(!JSON.stringify(sum.body).includes("bid last year"));
  assert.strictEqual((await call("GET", {query: {admin: "nope"}})).code, 401);
  const adm = await call("GET", {query: {admin: "secret-key"}});
  assert.strictEqual(adm.body.rows[0].comment, "We bid last year");
  assert.strictEqual(adm.body.rows[0].status, "interested");
});

test("rejects unknown branch and bad status", async () => {
  fakeRedis();
  assert.strictEqual((await call("POST", {body: {kind: "tender", id: "u", branch: "Nobody", status: "interested"}})).code, 400);
  assert.strictEqual((await call("POST", {body: {kind: "tender", id: "u", branch: "AGS Madrid", status: "hack"}})).code, 400);
});
