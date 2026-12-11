# 気になるおむつの登録（Cloudflare Workers）

LINE の友だちが「おむつを選ぶ」で選んだおむつを保存し、毎朝の値段集めが **選んだおむつが安くなった人にだけ** お知らせを送るための小さなサーバーです。

```
友だち追加・ブロック ──(LINE の Webhook)──▶ /webhook ─┐
LINE のメニュー「おむつを選ぶ」                         │
  └ choose.html（LIFF）──(IDトークン)──▶ /prefs ───────┤  KV（PREFS）
毎朝の値段集め（GitHub Actions）──(合言葉)─▶ /subscriptions ┘
   └ 選んだ品目が同じ人ごとに LINE の multicast で送る
```

- 友だち追加した人は「すべてのおむつ」で登録されます（今までと同じお知らせが届く）。ブロックすると登録は消えます。
- GitHub の `PREFS_API_URL` が空のあいだは、今までどおり友だち全員に送ります（`crawler/notify.py`）。下の手順の最後で入れると切り替わります。
- 保存するのは LINE のユーザーIDと、選んだ品目ID・日時だけです（表示名やプロフィール画像は保存しない）。

## 動作確認（テスト）

```
cd worker
node --test test/
```

## 使い始める手順

### 1. Cloudflare の準備

1. https://dash.cloudflare.com/sign-up でアカウントを作る（無料プランで足ります）
2. ターミナルで：
   ```
   cd worker
   npm install
   npx wrangler login
   npx wrangler kv namespace create PREFS
   ```
3. 最後のコマンドで出た `id` を、`wrangler.toml` の `REPLACE_WITH_KV_NAMESPACE_ID` に書く

### 2. LINE の選択画面（LIFF）を作る

LINE Developers（https://developers.line.biz/console/）で：

1. **今の Messaging API チャネルと同じプロバイダー** を開く（違うプロバイダーだとユーザーIDが合わず、お知らせが届きません）
2. 「新規チャネル作成」→「LINEログイン」。アプリタイプは「ウェブアプリ」
3. 作ったチャネルの「LIFF」タブ →「追加」
   - サイズ：Full
   - エンドポイントURL：`https://add-value-sys.github.io/1mai-ikura-lp/choose.html`
   - Scope：`openid` だけ（profile・chat_message.write は要らない）
   - 友だち追加オプション：On (Normal)
4. 出てきた **LIFF ID**（`1234567890-abcdefgh` の形）と、チャネル基本設定の **チャネルID** を控える
5. チャネルの状態を「開発中」から **「公開済み」** にする（開発中のままだと、運営者しか開けません）

### 3. Worker に設定を入れて公開する

```
npx wrangler secret put LINE_CHANNEL_SECRET     # Messaging API チャネルの「チャネルシークレット」
npx wrangler secret put LINE_LOGIN_CHANNEL_ID   # 手順2で控えた LINE ログインチャネルのチャネルID
npx wrangler secret put API_TOKEN               # 合言葉。ランダムな長い文字列（例：python -c "import secrets;print(secrets.token_hex(32))"）
npx wrangler deploy
```

最後に出る URL（`https://1mai-ikura-prefs.<名前>.workers.dev`）を控える。

### 4. 選択画面に値を入れる

`choose.html` の `LIFF_ID` と `API_URL` を、手順2・3で控えた値にして push する（Claude に頼めます）。

### 5. LINE の Webhook をつなぐ

1. LINE Developers の **Messaging API チャネル** →「Messaging API設定」
   - Webhook URL：`<手順3のURL>/webhook` →「検証」で「成功」になること
   - 「Webhookの利用」をオン
2. LINE Official Account Manager →「設定」→「応答設定」で Webhook がオンになっていること（あいさつメッセージはオンのまま）

### 6. 今の友だちを登録する

Webhook をつなぐ前に友だちになった人は、まだ登録がありません。**このまま次の手順に進むと、その人たちにはお知らせが届かなくなります。**

- 運営者は、手順7のメニューから「おむつを選ぶ」を開いて一度保存する
- 管理画面の友だちの数と、登録の数（次のコマンドの `users` の数）がそろっていることを確かめる
  ```
  curl -s -H "Authorization: Bearer <API_TOKEN>" <手順3のURL>/subscriptions
  ```
- そろわないときは、LINE で全員に「メニューの『おむつを選ぶ』から、気になるおむつを選んでください」と送ってから進む

### 7. リッチメニューを替える

LINE Official Account Manager →「リッチメニュー」で新しいメニューを作る：

- 画像：`marketing/line/richmenu_choose.png`（小・3分割）
- 左：今と同じ（しくみ）
- 真ん中：リンク `https://liff.line.me/<LIFF ID>`
- 右：今と同じ（友だちに教える）

あいさつメッセージにも「メニューの『おむつを選ぶ』で、気になるおむつだけのお知らせにできます」と足すと伝わりやすいです。

### 8. 毎朝のお知らせを切り替える

GitHub のリポジトリ →「Settings」→「Secrets and variables」→「Actions」に：

- `PREFS_API_URL`：手順3のURL（最後の `/` なし）
- `PREFS_API_TOKEN`：手順3の API_TOKEN と同じ値

次の朝から、選んだおむつが安くなった人にだけ届きます。登録の読み込みに失敗した日は、お知らせを送らずに GitHub Actions が失敗（赤）になります。
