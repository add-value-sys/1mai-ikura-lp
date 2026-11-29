"""「安い日」の判断の動作確認。python test_judge.py で実行し、NG があれば終了コード1。

一時フォルダの DB を使うので、本物の prices.db には触らない。
"""
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

import db
import main

tmp = tempfile.TemporaryDirectory()
db.DB_PATH = Path(tmp.name) / "test.db"
db.init()

TODAY = "2026-12-20"
ITEM = "goon_pants_m"


def row(per_unit, name="グーン パンツ M 66枚"):
    return {"source": "yahoo", "name": name, "price": int(per_unit * 66), "count": 66,
            "per_unit": per_unit, "url": "", "seller": "", "image": ""}


def put(days_ago, per_units):
    d = (date.fromisoformat(TODAY) - timedelta(days=days_ago)).isoformat()
    db.save_prices(d, ITEM, [row(p) for p in per_units])


ng = 0


def check(label, got, expected):
    global ng
    ok = got == expected
    ng += not ok
    print(f"{'OK' if ok else 'NG'}  {label}: {got}（期待 {expected}）")


# データなし
check("データなし", db.get_usual_best(ITEM, TODAY), (None, 0))

# 過去10日：毎日の最安値は 30円前後、高い出品もたくさんある（全出品の中央値は 45円くらい）
for i, best in enumerate([30.0, 31.0, 29.0, 30.0, 32.0, 30.0, 31.0, 30.0, 29.0, 30.0], start=1):
    put(i, [best, 40.0, 45.0, 50.0, 60.0])
# 31日以上前の安い日は数えない
put(31, [10.0])
# 今日のデータは「いつも」に含めない
put(0, [26.0, 45.0])

usual, days = db.get_usual_best(ITEM, TODAY)
check("いつもの最安値（毎日の最安値の中央値）", usual, 30.0)
check("データのある日数", days, 10)

# 判断：いつもの最安値 30円、10%安い = 27円以下で安い日
check("26円 → 安い日（13.3%安）", main.judge(26.0, usual, days), 13.3)
check("27円 → ちょうど10%安で安い日", main.judge(27.0, usual, days), 10.0)
check("28円 → 安い日ではない", main.judge(28.0, usual, days), None)
check("30円（いつもどおり）→ 安い日ではない", main.judge(30.0, usual, days), None)
# 以前の基準（全出品の中央値 45円）なら 30円でも「33%安い」になっていた
check("データが6日分 → まだ判断しない", main.judge(20.0, usual, 6), None)
check("データなし → 判断しない", main.judge(20.0, None, 0), None)

tmp.cleanup()
print(f"\nNG: {ng}件")
sys.exit(1 if ng else 0)
