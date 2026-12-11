// 「1枚いくら」の気になるおむつの登録（Cloudflare Workers）
//
//   POST /webhook        LINE の Webhook。友だち追加で「全部のおむつ」として登録し、ブロックで消す
//   GET  /prefs          選択画面（choose.html・LIFF）から、自分の登録を読む
//   PUT  /prefs          選択画面から、自分の登録を保存する
//   GET  /subscriptions  毎朝の値段集め（GitHub Actions）が、全員の登録を読む
//
// 保存先は KV（PREFS）。キーは "u:<LINE のユーザーID>"、メタデータに {items, at} を入れ、
// 一覧（list）だけで全員分を読めるようにする（1人ずつ get しない）。
//   items: "all"（全部のおむつ）または 品目IDの配列（例 ["pampers_pants_l", "goon_tape_s"]）
//
// 環境変数（wrangler secret）：
//   LINE_CHANNEL_SECRET   Messaging API チャネルのチャネルシークレット（Webhook の署名の確認）
//   LINE_LOGIN_CHANNEL_ID LIFF を作った LINE ログインチャネルのチャネルID（IDトークンの確認）
//   API_TOKEN             /subscriptions 用の合言葉（GitHub Actions の PREFS_API_TOKEN と同じ値）
//   ALLOWED_ORIGIN        選択画面のオリジン（wrangler.toml の vars）

const ITEM_ID = /^[a-z]+_(tape|pants)_[a-z]+$/;
const MAX_ITEMS = 40; // KV のメタデータは1024バイトまで（品目ID 40個で約900バイト）

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    try {
      if (url.pathname === "/webhook" && request.method === "POST") return await webhook(request, env);
      if (url.pathname === "/prefs") return await prefs(request, env);
      if (url.pathname === "/subscriptions" && request.method === "GET") return await subscriptions(request, env);
      return json({ error: "not found" }, 404);
    } catch (e) {
      console.error(e);
      return json({ error: "server error" }, 500);
    }
  },
};

// ---------- LINE の Webhook ----------

async function webhook(request, env) {
  const body = await request.text();
  const ok = await verifySignature(body, request.headers.get("x-line-signature") || "", env.LINE_CHANNEL_SECRET);
  if (!ok) return json({ error: "bad signature" }, 401);
  const { events = [] } = JSON.parse(body || "{}");
  for (const ev of events) {
    const user = ev.source && ev.source.type === "user" ? ev.source.userId : null;
    if (!user) continue;
    if (ev.type === "follow") {
      // ブロックを解除して戻ってきた人も、前の登録が残っていればそのまま使う
      const old = await env.PREFS.getWithMetadata(key(user));
      if (!old || old.value === null) await save(env, user, "all");
    } else if (ev.type === "unfollow") {
      await env.PREFS.delete(key(user));
    }
  }
  return json({ ok: true });
}

export async function verifySignature(body, signature, secret) {
  if (!secret || !signature) return false;
  const k = await crypto.subtle.importKey("raw", enc(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const mac = new Uint8Array(await crypto.subtle.sign("HMAC", k, enc(body)));
  return safeEqual(btoa(String.fromCharCode(...mac)), signature);
}

// ---------- 選択画面（LIFF） ----------

async function prefs(request, env) {
  const cors = corsHeaders(request, env);
  if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
  const user = await userFromIdToken(request, env);
  if (!user) return json({ error: "unauthorized" }, 401, cors);

  if (request.method === "GET") {
    const got = await env.PREFS.getWithMetadata(key(user));
    const items = got && got.metadata ? got.metadata.items : "all";
    return json({ items }, 200, cors);
  }
  if (request.method === "PUT") {
    let data;
    try {
      data = await request.json();
    } catch {
      return json({ error: "bad json" }, 400, cors);
    }
    const items = cleanItems(data && data.items);
    if (items === null) return json({ error: "bad items" }, 400, cors);
    await save(env, user, items);
    return json({ items }, 200, cors);
  }
  return json({ error: "method not allowed" }, 405, cors);
}

export function cleanItems(items) {
  if (items === "all") return "all";
  if (!Array.isArray(items) || items.length > MAX_ITEMS) return null;
  if (!items.every((i) => typeof i === "string" && ITEM_ID.test(i))) return null;
  return [...new Set(items)].sort();
}

// LIFF の IDトークンを LINE に確かめてもらい、ユーザーIDを返す。だめなら null
async function userFromIdToken(request, env) {
  const auth = request.headers.get("authorization") || "";
  const token = auth.startsWith("Bearer ") ? auth.slice(7) : "";
  if (!token || !env.LINE_LOGIN_CHANNEL_ID) return null;
  const resp = await fetch("https://api.line.me/oauth2/v2.1/verify", {
    method: "POST",
    headers: { "content-type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ id_token: token, client_id: env.LINE_LOGIN_CHANNEL_ID }),
  });
  if (!resp.ok) return null;
  const claims = await resp.json();
  return typeof claims.sub === "string" ? claims.sub : null;
}

function corsHeaders(request, env) {
  const origin = request.headers.get("origin") || "";
  const allowed = (env.ALLOWED_ORIGIN || "").split(",").map((s) => s.trim()).filter(Boolean);
  const h = { "access-control-allow-methods": "GET, PUT, OPTIONS", "access-control-allow-headers": "authorization, content-type",
              "access-control-max-age": "86400", vary: "origin" };
  if (allowed.includes(origin)) h["access-control-allow-origin"] = origin;
  return h;
}

// ---------- 毎朝の値段集めから ----------

async function subscriptions(request, env) {
  const auth = request.headers.get("authorization") || "";
  if (!env.API_TOKEN || !safeEqual(auth, `Bearer ${env.API_TOKEN}`)) return json({ error: "unauthorized" }, 401);
  const users = [];
  let cursor;
  do {
    const page = await env.PREFS.list({ prefix: "u:", cursor });
    for (const k of page.keys) users.push({ user: k.name.slice(2), items: k.metadata ? k.metadata.items : "all" });
    cursor = page.list_complete ? undefined : page.cursor;
  } while (cursor);
  return json({ users });
}

// ---------- 共通 ----------

const key = (user) => `u:${user}`;
const enc = (s) => new TextEncoder().encode(s);

async function save(env, user, items) {
  const meta = { items, at: new Date().toISOString() };
  await env.PREFS.put(key(user), JSON.stringify(meta), { metadata: meta });
}

function safeEqual(a, b) {
  if (typeof a !== "string" || typeof b !== "string" || a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

function json(data, status = 200, headers = {}) {
  return new Response(JSON.stringify(data), { status, headers: { "content-type": "application/json; charset=utf-8", ...headers } });
}
