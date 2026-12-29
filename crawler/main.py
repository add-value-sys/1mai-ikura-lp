"""
毎日1回実行するバッチ（GitHub Actions で1日3回予約し、その日の分が取れていれば何もしない）。
  1. 全対象商品を Yahoo!ショッピングと楽天市場（RAKUTEN_APP_ID があるとき）で検索
  2. 1枚あたりの値段を計算してDBに保存
  3. その日の最安値が「いつもの最安値」（過去30日の毎日の最安値の中央値）より
     NOTIFY_THRESHOLD 以上安ければ、通知候補にする
  4. 通知候補を1通にまとめて LINE で友だち全員に送る（notify.py。NOTIFY_MODE=dry なら送らずログだけ）
"""
import logging
import os
import sys
from datetime import date

from dotenv import load_dotenv
load_dotenv()

import db
import notify
import rakuten_client
import yahoo_client
from items import ITEMS
from parser import extract_count, matches_item

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

# 「いつもの最安値」より何%安ければ通知するか
NOTIFY_THRESHOLD = float(os.environ.get("NOTIFY_THRESHOLD", "0.90"))  # デフォルト10%安
# 「いつも」を決めるのに必要な日数。これより少ないうちは判断しない
MIN_HISTORY_DAYS = int(os.environ.get("MIN_HISTORY_DAYS", "7"))


def judge(best_per_unit: float, usual: float | None, days: int) -> float | None:
    """安い日なら「いつもより何%安いか」を返す。安い日でない・判断できないなら None。"""
    if usual is None or days < MIN_HISTORY_DAYS:
        return None
    if best_per_unit <= usual * NOTIFY_THRESHOLD:
        return round((1 - best_per_unit / usual) * 100, 1)
    return None


def run():
    db.init()
    fixed = db.recount(extract_count, {i["id"]: (i["count_min"], i["count_max"]) for i in ITEMS})
    if fixed:
        log.info("過去の記録のうち %d 件の枚数を、今の数え方で直しました", fixed)
    today = date.today().isoformat()
    if db.has_prices(today) and os.environ.get("FORCE_CRAWL", "").lower() != "true":
        log.info("%s の値段は取得済みのため、何もしません（取り直すときは FORCE_CRAWL=true）", today)
        return 0, False
    log.info("クロール開始: %s", today)

    notify_candidates = []
    failed = 0
    notify_error = False

    sources = [("Yahoo!", yahoo_client.search, "query_yahoo")]
    if rakuten_client.enabled():
        sources.append(("楽天", rakuten_client.search, "query_rakuten"))
    else:
        log.info("RAKUTEN_APP_ID がないため、楽天市場は取得しません")

    for item in ITEMS:
        log.info("[%s] 検索中...", item["label"])
        rows = []
        errors = 0
        for source_name, search, query_key in sources:
            try:
                found = search(item[query_key])
                rows += found
                log.info("[%s] %s: %d件", item["label"], source_name, len(found))
            except Exception as e:
                log.error("[%s] %s API エラー: %s", item["label"], source_name, e)
                errors += 1
        # どの取得先からも取れなかった品目だけを「失敗」と数える
        if errors == len(sources):
            failed += 1
            continue

        # 品目に合う商品だけ残す（他ブランド・別サイズ・テープとパンツの混入を除き、枚数の範囲で異常値も除く）
        rows = [r for r in rows
                if matches_item(r["name"], item) and item["count_min"] <= r["count"] <= item["count_max"]]

        if not rows:
            log.warning("[%s] 該当商品なし", item["label"])
            continue

        db.save_prices(today, item["id"], rows)

        best = min(rows, key=lambda r: r["per_unit"])
        usual, days = db.get_usual_best(item["id"], today)
        log.info(
            "[%s] 最安値 %.1f円/枚（%s・%s）| いつもの最安値 %s",
            item["label"],
            best["per_unit"],
            best["seller"],
            "楽天" if best["source"] == "rakuten" else "Yahoo!",
            f"{usual:.1f}円（過去{days}日）" if usual else "データなし",
        )
        if days < MIN_HISTORY_DAYS:
            log.info("[%s] 過去のデータが%d日分なので、安い日かどうかはまだ判断しません（%d日分から判断）",
                     item["label"], days, MIN_HISTORY_DAYS)

        discount = judge(best["per_unit"], usual, days)
        if discount is not None:
            notify_candidates.append({
                "item": item,
                "best": best,
                "usual": usual,
                "discount_pct": discount,
            })

    if notify_candidates:
        log.info("=== 通知候補 %d件 ===", len(notify_candidates))
        for c in notify_candidates:
            log.info(
                "  %s: %.1f円/枚（いつもの最安値より%.1f%%安）%s",
                c["item"]["label"],
                c["best"]["per_unit"],
                c["discount_pct"],
                c["best"]["url"],
            )
        try:
            mode = "send" if notify.MODE == "send" else "dry"
            sent = notify.notify(
                today, notify_candidates,
                already_sent_today=db.notified_on(today, mode),
                recent_item_ids=db.recently_notified_items(today, mode, notify.REPEAT_DAYS),
            )
            if sent:
                db.record_notification(today, sent["mode"], sent["item_ids"], sent["recipients"])
        except Exception as e:
            log.error("LINE のお知らせでエラー: %s", e)
            notify_error = True
    else:
        log.info("通知候補なし")

    log.info("クロール完了（取得できなかった品目: %d / %d）", failed, len(ITEMS))
    return failed, notify_error


if __name__ == "__main__":
    failed, notify_error = run()
    # 全品目で取得できなかったら失敗として終わる（GitHub Actions で赤くなり、メールで気づける）
    if failed == len(ITEMS):
        log.error("全品目で価格を取得できませんでした。YAHOO_APP_ID・RAKUTEN_APP_ID と API の状態を確認してください")
        sys.exit(1)
    # お知らせの送信に失敗したときも気づけるように失敗で終わる（値段は保存済み）
    if notify_error:
        sys.exit(1)
