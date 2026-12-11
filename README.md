# 1枚いくら（LP）

おむつを1枚あたりの値段で比べて、いつもより安い日にお知らせするサービスの先行登録ページです。
元の原稿は非公開リポジトリ unit-price-alert の `lp/index.html`。

## 気になるおむつの登録

LINE のメニュー「おむつを選ぶ」（`choose.html`・LIFF）で選んだおむつが安くなった人にだけ、お知らせを送るしくみ。
登録の保存は Cloudflare Workers（`worker/`）。使い始める手順は [worker/README.md](worker/README.md)。
