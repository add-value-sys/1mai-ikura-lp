// node --test test/ で実行（Node 20 以上）。LINE と KV は差し替える
import { test, beforeEach } from "node:test";
import assert from "node:assert/strict";
import worker, { cleanItems, verifySignature } from "../src/index.js";

const SECRET = "channel-secret";
const ORIGIN = "https://add-value-sys.github.io";

function memoryKV() {
  const m = new Map();
  return {
    m,
    async getWithMetadata(k) { return m.has(k) ? { value: m.get(k).value, metadata: m.get(k).metadata } : { value: null, metadata: null }; },
    async put(k, value, opts = {}) { m.set(k, { value, metadata: opts.metadata ?? null }); },
    async delete(k) { m.delete(k); },
    async list({ prefix = "", cursor } = {}) {
      const all = [...m.keys()].filter((k) => k.startsWith(prefix)).sort();
      const start = cursor ? Number(cursor) : 0, page = all.slice(start, start + 2); // 2件ずつ返して、続きの読み込みも確かめる
      const done = start + 2 >= all.length;
      return { keys: page.map((name) => ({ name, metadata: m.get(name).metadata })), list_complete: done, cursor: done ? undefined : String(start + 2) };
    },
  };
}

let env;
beforeEach(() => {
  env = { PREFS: memoryKV(), LINE_CHANNEL_SECRET: SECRET, LINE_LOGIN_CHANNEL_ID: "12345", API_TOKEN: "api-token", ALLOWED_ORIGIN: ORIGIN };
  // LINE の IDトークン確認：トークン "tok-<ユーザー>" を本物として扱う
  globalThis.fetch = async (url, init) => {
    assert.equal(url, "https://api.line.me/oauth2/v2.1/verify");
    const p = new URLSearchParams(init.body);
    assert.equal(p.get("client_id"), "12345");
    const t = p.get("id_token");
    return t.startsWith("tok-") ? new Response(JSON.stringify({ sub: t.slice(4) })) : new Response("{}", { status: 400 });
  };
});

async function sign(body) {
  const k = await crypto.subtle.importKey("raw", new TextEncoder().encode(SECRET), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const mac = new Uint8Array(await crypto.subtle.sign("HMAC", k, new TextEncoder().encode(body)));
  return btoa(String.fromCharCode(...mac));
}

async function hook(events, signature) {
  const body = JSON.stringify({ events });
  return worker.fetch(new Request("https://w/webhook", { method: "POST", body, headers: { "x-line-signature": signature ?? await sign(body) } }), env);
}

const prefsReq = (method, token, body) => worker.fetch(new Request("https://w/prefs", {
  method, headers: { origin: ORIGIN, authorization: `Bearer ${token}`, "content-type": "application/json" },
  body: body === undefined ? undefined : JSON.stringify(body),
}), env);

const subs = (token = "api-token") => worker.fetch(new Request("https://w/subscriptions", { headers: { authorization: `Bearer ${token}` } }), env);

test("署名が正しい Webhook だけ受け付ける", async () => {
  assert.equal(await verifySignature("abc", await sign("abc"), SECRET), true);
  assert.equal(await verifySignature("abc", await sign("abd"), SECRET), false);
  assert.equal((await hook([{ type: "follow", source: { type: "user", userId: "U1" } }], "bad")).status, 401);
  assert.equal(env.PREFS.m.size, 0);
});

test("友だち追加で「全部」として登録、ブロックで消える", async () => {
  assert.equal((await hook([{ type: "follow", source: { type: "user", userId: "U1" } }])).status, 200);
  assert.deepEqual(env.PREFS.m.get("u:U1").metadata.items, "all");
  await hook([{ type: "unfollow", source: { type: "user", userId: "U1" } }]);
  assert.equal(env.PREFS.m.has("u:U1"), false);
});

test("ブロック解除で戻っても、前の登録が残っていれば上書きしない", async () => {
  env.PREFS.m.set("u:U1", { value: "x", metadata: { items: ["goon_pants_m"] } });
  await hook([{ type: "follow", source: { type: "user", userId: "U1" } }]);
  assert.deepEqual(env.PREFS.m.get("u:U1").metadata.items, ["goon_pants_m"]);
});

test("選択画面：読む・保存する（並べ替えと重複の除去）", async () => {
  let r = await prefsReq("GET", "tok-U2");
  assert.deepEqual(await r.json(), { items: "all" });
  assert.equal(r.headers.get("access-control-allow-origin"), ORIGIN);
  r = await prefsReq("PUT", "tok-U2", { items: ["pampers_pants_l", "goon_tape_nb", "pampers_pants_l"] });
  assert.equal(r.status, 200);
  assert.deepEqual((await (await prefsReq("GET", "tok-U2")).json()).items, ["goon_tape_nb", "pampers_pants_l"]);
});

test("選択画面：IDトークンがだめなら 401、品目IDがおかしければ 400", async () => {
  assert.equal((await prefsReq("GET", "fake")).status, 401);
  assert.equal((await prefsReq("PUT", "tok-U3", { items: ["<script>"] })).status, 400);
  assert.equal((await prefsReq("PUT", "tok-U3", { items: "everything" })).status, 400);
  assert.equal(env.PREFS.m.size, 0);
});

test("ほかのサイトからは CORS を許さない", async () => {
  const r = await worker.fetch(new Request("https://w/prefs", { method: "OPTIONS", headers: { origin: "https://evil.example" } }), env);
  assert.equal(r.headers.get("access-control-allow-origin"), null);
});

test("全員の登録：合言葉が必要で、ページが分かれていても全員分そろう", async () => {
  assert.equal((await subs("wrong")).status, 401);
  for (const [u, items] of [["U1", "all"], ["U2", ["goon_pants_m"]], ["U3", []], ["U4", "all"], ["U5", ["merries_tape_s"]]]) {
    env.PREFS.m.set(`u:${u}`, { value: "x", metadata: { items } });
  }
  const { users } = await (await subs()).json();
  assert.equal(users.length, 5);
  assert.deepEqual(users.find((u) => u.user === "U2").items, ["goon_pants_m"]);
});

test("品目IDの検査", () => {
  assert.equal(cleanItems("all"), "all");
  assert.deepEqual(cleanItems([]), []);
  assert.equal(cleanItems(Array.from({ length: 41 }, (_, i) => `a_tape_${"x".repeat(i % 5 + 1)}`)), null);
  assert.equal(cleanItems(["pampers_pants_l", 1]), null);
});

test("メタデータは KV の上限（1024バイト）に収まる", () => {
  const ids = ["pampers", "merries", "moony", "goon"].flatMap((b) => ["tape_nb", "tape_s", "tape_m", "tape_l", "pants_m", "pants_l", "pants_big"].map((s) => `${b}_${s}`));
  const meta = { items: cleanItems(ids.slice(0, 28)), at: new Date().toISOString() };
  assert.ok(JSON.stringify(meta).length < 1024, JSON.stringify(meta).length);
});
