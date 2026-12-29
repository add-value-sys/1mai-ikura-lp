"""SQLite による価格データの保存・集計。"""
import sqlite3
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path

DB_PATH = Path(__file__).parent / "prices.db"


@contextmanager
def conn():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    finally:
        c.close()


def init():
    with conn() as c:
        c.execute("""
            CREATE TABLE IF NOT EXISTS prices (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                date        TEXT NOT NULL,
                item_id     TEXT NOT NULL,
                source      TEXT NOT NULL,
                name        TEXT NOT NULL,
                price       INTEGER NOT NULL,
                count       INTEGER NOT NULL,
                per_unit    REAL NOT NULL,
                url         TEXT,
                seller      TEXT,
                image       TEXT,
                created_at  TEXT DEFAULT (datetime('now','localtime'))
            )
        """)
        c.execute("CREATE INDEX IF NOT EXISTS idx_date_item ON prices(date, item_id)")
        # LINE のお知らせの記録（mode: send=本当に送った / dry=送るはずだった）
        c.execute("""
            CREATE TABLE IF NOT EXISTS notifications (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                date        TEXT NOT NULL,
                mode        TEXT NOT NULL,
                item_ids    TEXT NOT NULL,
                recipients  INTEGER,
                created_at  TEXT DEFAULT (datetime('now','localtime'))
            )
        """)


def save_prices(today: str, item_id: str, rows: list[dict]):
    # 同じ日・同じ item_id は洗い替え
    with conn() as c:
        c.execute("DELETE FROM prices WHERE date=? AND item_id=?", (today, item_id))
        c.executemany(
            """INSERT INTO prices (date, item_id, source, name, price, count, per_unit, url, seller, image)
               VALUES (:date, :item_id, :source, :name, :price, :count, :per_unit, :url, :seller, :image)""",
            [{"date": today, "item_id": item_id, **r} for r in rows],
        )


def recount(count_of, ranges: dict[str, tuple[int, int]]) -> int:
    """保存済みの商品名から枚数を数え直し、違っていれば枚数と1枚あたりの値段を直す。直した件数を返す。
    枚数の数え方（parser.py）を直したときに、過去の「いつもの最安値」にも反映するため。
    count_of(商品名) → 枚数。ranges は品目ごとの枚数の範囲で、数え直して範囲の外になった行は消す。
    """
    changed = 0
    with conn() as c:
        for r in c.execute("SELECT id, item_id, name, price, count FROM prices").fetchall():
            n = count_of(r["name"])
            if not n or n == r["count"]:
                continue
            lo, hi = ranges.get(r["item_id"], (0, float("inf")))
            if lo <= n <= hi:
                c.execute("UPDATE prices SET count=?, per_unit=? WHERE id=?", (n, round(r["price"] / n, 2), r["id"]))
            else:
                c.execute("DELETE FROM prices WHERE id=?", (r["id"],))
            changed += 1
    return changed


def record_notification(today: str, mode: str, item_ids: list[str], recipients: int | None):
    with conn() as c:
        c.execute("INSERT INTO notifications (date, mode, item_ids, recipients) VALUES (?, ?, ?, ?)",
                  (today, mode, ",".join(item_ids), recipients))


def notified_on(today: str, mode: str) -> bool:
    """その日に、同じ mode のお知らせをもう出したか。"""
    with conn() as c:
        return c.execute("SELECT 1 FROM notifications WHERE date=? AND mode=? LIMIT 1",
                         (today, mode)).fetchone() is not None


def recently_notified_items(today: str, mode: str, days: int) -> set[str]:
    """今日より前の days 日間に、同じ mode で知らせた品目の id。"""
    since = (date.fromisoformat(today) - timedelta(days=days)).isoformat()
    with conn() as c:
        rows = c.execute("SELECT item_ids FROM notifications WHERE mode=? AND date>=? AND date<?",
                         (mode, since, today)).fetchall()
    return {i for r in rows for i in r["item_ids"].split(",") if i}


def has_prices(today: str) -> bool:
    """その日の値段がもう保存されているか。"""
    with conn() as c:
        return c.execute("SELECT 1 FROM prices WHERE date=? LIMIT 1", (today,)).fetchone() is not None


def get_percentile(item_id: str, pct: float, days: int = 30) -> float | None:
    """過去 days 日の per_unit の下から pct% 目の値を返す（安い基準の計算に使う）。"""
    since = (date.today() - timedelta(days=days)).isoformat()
    with conn() as c:
        rows = c.execute(
            "SELECT per_unit FROM prices WHERE item_id=? AND date>=? ORDER BY per_unit",
            (item_id, since),
        ).fetchall()
    if not rows:
        return None
    idx = max(0, int(len(rows) * pct / 100) - 1)
    return rows[idx]["per_unit"]


def get_today_best(today: str, item_id: str) -> dict | None:
    """今日の最安値1件を返す。"""
    with conn() as c:
        row = c.execute(
            "SELECT * FROM prices WHERE date=? AND item_id=? ORDER BY per_unit LIMIT 1",
            (today, item_id),
        ).fetchone()
    return dict(row) if row else None


def get_usual_best(item_id: str, today: str, days: int = 30) -> tuple[float | None, int]:
    """「いつもの最安値」を返す: 今日より前の days 日間について、毎日の最安値（1枚あたり）の中央値。

    戻り値は (中央値, データのある日数)。データが1日もなければ (None, 0)。
    以前は「過去30日の全出品の中央値」と比べていたため、その日の最安値は毎日2〜3割安く見え、
    全品目が毎日「安い日」になっていた。
    """
    since = (date.fromisoformat(today) - timedelta(days=days)).isoformat()
    with conn() as c:
        rows = c.execute(
            """SELECT MIN(per_unit) AS best FROM prices
               WHERE item_id=? AND date>=? AND date<?
               GROUP BY date ORDER BY best""",
            (item_id, since, today),
        ).fetchall()
    if not rows:
        return None, 0
    bests = [r["best"] for r in rows]
    mid = len(bests) // 2
    median = bests[mid] if len(bests) % 2 else (bests[mid - 1] + bests[mid]) / 2
    return median, len(bests)
