"""LINE のお知らせの動作確認。python test_notify.py で実行し、NG があれば終了コード1。

LINE には接続しない（送信と残り通数の問い合わせは差し替える）。一時フォルダの DB を使う。
"""
import sys
import tempfile
from pathlib import Path

import db
import notify

tmp = tempfile.TemporaryDirectory()
db.DB_PATH = Path(tmp.name) / "test.db"
db.init()

ng = 0


def check(name, ok):
    global ng
    print(("OK  " if ok else "NG  ") + name)
    ng += 0 if ok else 1


def cand(item_id, label, per_unit, pct):
    return {"item": {"id": item_id, "label": label},
            "best": {"per_unit": per_unit, "source": "yahoo", "url": f"https://example.com/{item_id}"},
            "usual": per_unit / (1 - pct / 100), "discount_pct": pct}


C = [cand("goon_pants_m", "グーン パンツ M", 22.0, 12), cand("merries_pants_l", "メリーズ パンツ L", 33.0, 18)]

# 文の組み立て：安い割合が大きい順・注記とブロックの案内入り
text = notify.build_message(C)
check("1通にまとまり、安い割合が大きい順", text.index("メリーズ") < text.index("グーン"))
check("1枚の値段と割合が入る", "1枚 33.0円（いつもより約18%安い" in text)
check("止め方の案内が入る", "ブロック" in text)
check("最初の行に「広告」の表示が入る", text.splitlines()[0].startswith("【広告】"))
check("アフィリエイトリンクである説明が入る", "アフィリエイトリンク" in text)
check("友だち紹介のリンクが入る", notify.RECOMMEND_URL in text)
check("LINE の上限 5000 文字以内", len(text) < 5000)

# 25品目が一度に安くなっても、1通に載せるのは MAX_ITEMS 品目まで。残りは値段のページへ
URL = "https://ck.jp.ap.valuecommerce.com/servlet/referral?sid=3791006&pid=892768317&vc_url=" + "x" * 150
MANY = [cand(f"item{i}", f"品目{i}", 30.0, 10 + i) for i in range(25)]
for c in MANY:
    c["best"]["url"] = URL
many = notify.build_message(MANY)
check("品目が多い日も LINE の上限 5000 文字以内", len(many) < 5000)
check("載せるのは安い割合が大きい順に MAX_ITEMS 品目", many.count("■ ") == notify.MAX_ITEMS and "■ 品目24" in many)
check("残りの数と値段のページを案内する", f"ほかに{25 - notify.MAX_ITEMS}品目" in many and notify.PRICES_URL in many)
check("少ない日は案内を出さない", "ほかに" not in text)

# 残り通数の判断
notify.QUOTA_RESERVE = 20
check("足りるなら送る", notify.can_send({"limit": 200, "used": 100, "recipients": 50})[0])
check("足りないなら送らない", not notify.can_send({"limit": 200, "used": 150, "recipients": 50})[0])
check("人数が分からないなら送らない", not notify.can_send({"limit": 200, "used": 0, "recipients": None})[0])
check("上限なしのプランなら送る", notify.can_send({"limit": None, "used": 999, "recipients": 50})[0])

# 送信の流れ（LINE は差し替え）
sent_texts = []
notify.broadcast = lambda t: sent_texts.append(t)
notify.quota_status = lambda today: {"limit": 200, "used": 0, "recipients": 10}
notify._token = lambda: "dummy"

notify.MODE = "dry"
r = notify.notify("2026-12-10", C, already_sent_today=False, recent_item_ids=set())
check("dry は送らずに記録用の結果を返す", r and r["mode"] == "dry" and not sent_texts)

notify.MODE = "send"
r = notify.notify("2026-12-10", C, already_sent_today=False, recent_item_ids=set())
check("send は1通だけ送る", r and r["mode"] == "send" and len(sent_texts) == 1)
db.record_notification("2026-12-10", r["mode"], r["item_ids"], r["recipients"])

check("同じ日の2回目は送らない", notify.notify("2026-12-10", C, db.notified_on("2026-12-10", "send"),
                                       db.recently_notified_items("2026-12-10", "send", 7)) is None)
recent = db.recently_notified_items("2026-12-12", "send", 7)
check("7日以内に知らせた品目は外す", notify.notify("2026-12-12", C, False, recent) is None)
check("8日後はまた知らせる", "goon_pants_m" not in db.recently_notified_items("2026-12-18", "send", 7))
check("dry の記録は send の判断に使わない", not db.notified_on("2026-12-10", "dry"))

notify.quota_status = lambda today: {"limit": 200, "used": 190, "recipients": 10}
before = len(sent_texts)
check("残りが足りない日は送らない", notify.notify("2026-12-20", C, False, set()) is None and len(sent_texts) == before)

notify.MODE = "off"
check("off は何もしない", notify.notify("2026-12-21", C, False, set()) is None)

print(f"\nNG: {ng}件")
sys.exit(1 if ng else 0)
