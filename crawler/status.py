"""管理画面（admin.html）が読む状況ファイル status.json を作る。

python status.py
GitHub Actions では取得のあとに実行し、status ブランチに置く（crawl.yml）。
LINE_CHANNEL_TOKEN があれば、友だちの人数と今月の通数も入れる。
"""
import json
import logging
import os
from datetime import date, datetime, timedelta
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

import db
import main
import notify
from items import ITEMS

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

OUT = Path(__file__).parent / "status.json"
HISTORY_DAYS = 60


def percentile(sorted_vals: list[float], p: float) -> float | None:
    """下から p%（0〜100）の値。間は直線で補う（LP の表と同じ計算）。"""
    if not sorted_vals:
        return None
    k = (len(sorted_vals) - 1) * p / 100
    lo = int(k)
    hi = min(lo + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (k - lo)


def r1(v):
    return None if v is None else round(v, 1)


def item_status(item: dict, latest: str) -> dict:
    with db.conn() as c:
        rows = c.execute(
            "SELECT * FROM prices WHERE date=? AND item_id=? ORDER BY per_unit", (latest, item["id"])
        ).fetchall()
        since = (date.fromisoformat(latest) - timedelta(days=HISTORY_DAYS)).isoformat()
        hist = c.execute(
            """SELECT date, MIN(per_unit) AS best, COUNT(*) AS n FROM prices
               WHERE item_id=? AND date>=? GROUP BY date ORDER BY date""",
            (item["id"], since),
        ).fetchall()
    vals = [r["per_unit"] for r in rows]
    best = rows[0] if rows else None
    usual, days = db.get_usual_best(item["id"], latest)
    return {
        "id": item["id"],
        "label": item["label"],
        "listings": len(rows),
        "best": None if best is None else {
            "per_unit": r1(best["per_unit"]), "price": best["price"], "count": best["count"],
            "seller": best["seller"], "source": best["source"], "url": best["url"], "name": best["name"],
        },
        "p10": r1(percentile(vals, 10)),
        "median": r1(percentile(vals, 50)),
        "usual_best": r1(usual),
        "history_days": days,
        "history": [{"date": h["date"], "best": r1(h["best"]), "listings": h["n"]} for h in hist],
    }


def line_status(today: str) -> dict | None:
    if not notify._token():
        return None
    try:
        quota = notify._get("/message/quota")
        used = notify._get("/message/quota/consumption")["totalUsage"]
        yesterday = (date.fromisoformat(today) - timedelta(days=1)).strftime("%Y%m%d")
        f = notify._get(f"/insight/followers?date={yesterday}")
        return {
            "limit": quota.get("value") if quota.get("type") == "limited" else None,
            "used": used,
            "followers_date": yesterday,
            "followers_status": f.get("status"),
            "followers": f.get("followers"),
            "targeted_reaches": f.get("targetedReaches"),
            "blocks": f.get("blocks"),
        }
    except Exception as e:
        # status.json は公開されるので、エラーの本文（鍵の中身が入ることがある）は書かず、種類だけ残す
        code = getattr(getattr(e, "response", None), "status_code", None)
        kind = f"HTTP {code}" if code else type(e).__name__
        log.error("LINE の状況を取得できませんでした: %s", kind)
        if code == 401:
            # 鍵の中身は出さず、長さだけ出す（長期のチャネルアクセストークンは170文字前後、チャネルシークレットは32文字）
            log.error("LINE_CHANNEL_TOKEN の長さ: %d 文字", len(notify._token()))
        return {"error": kind}


def build() -> dict:
    db.init()
    with db.conn() as c:
        latest = c.execute("SELECT MAX(date) AS d FROM prices").fetchone()["d"]
        notes = c.execute(
            "SELECT date, mode, item_ids, recipients, created_at FROM notifications ORDER BY id DESC LIMIT 30"
        ).fetchall()
    labels = {i["id"]: i["label"] for i in ITEMS}
    today = date.today().isoformat()
    return {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "latest_date": latest,
        "settings": {
            "notify_mode": notify.MODE,
            "notify_threshold_pct": round((1 - main.NOTIFY_THRESHOLD) * 100),
            "min_history_days": main.MIN_HISTORY_DAYS,
            "repeat_days": notify.REPEAT_DAYS,
            "quota_reserve": notify.QUOTA_RESERVE,
        },
        "items": [item_status(i, latest) for i in ITEMS] if latest else [],
        "notifications": [
            {"date": n["date"], "mode": n["mode"], "recipients": n["recipients"], "created_at": n["created_at"],
             "items": [labels.get(i, i) for i in n["item_ids"].split(",") if i]}
            for n in notes
        ],
        "line": line_status(today),
    }


if __name__ == "__main__":
    status = build()
    OUT.write_text(json.dumps(status, ensure_ascii=False, indent=1), encoding="utf-8")
    log.info("%s を書き出しました（最新の値段: %s）", OUT.name, status["latest_date"])
