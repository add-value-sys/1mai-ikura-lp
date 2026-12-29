"""過去の記録の数え直し（db.recount）の確認。python test_recount.py で実行し、NG があれば終了コード1。"""
import sys
import tempfile
from pathlib import Path

import db
from parser import extract_count

ng = 0


def check(label, ok):
    global ng
    print("OK" if ok else "NG", label)
    ng += not ok


with tempfile.TemporaryDirectory() as d:
    db.DB_PATH = Path(d) / "test.db"  # 本物の prices.db は触らない
    db.init()

    def row(name, price, count):
        return {"source": "yahoo", "name": name, "price": price, "count": count,
                "per_unit": round(price / count, 2), "url": "", "seller": "", "image": ""}

    twice = "パンパース テープ 新生児用 144枚 57542 72枚 2P"
    db.save_prices("2026-12-28", "nb", [row(twice, 4590, 288), row("パンパース テープ 新生児 70枚", 2100, 70)])
    db.save_prices("2026-12-29", "nb", [row(twice, 4590, 288)])
    db.save_prices("2026-12-28", "narrow", [row(twice, 4590, 288)])
    ranges = {"nb": (50, 400), "narrow": (200, 400)}

    check("違っていた3件を直す", db.recount(extract_count, ranges) == 3)
    best = db.get_today_best("2026-12-29", "nb")
    check("枚数と1枚の値段が正しくなる", (best["count"], best["per_unit"]) == (144, 31.88))
    check("いつもの最安値にも反映される", db.get_usual_best("nb", "2026-12-29") == (30.0, 1))
    check("範囲の外になった行は消す", db.get_today_best("2026-12-28", "narrow") is None)
    check("2回目は何も変えない", db.recount(extract_count, ranges) == 0)

sys.exit(1 if ng else 0)
