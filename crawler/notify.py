"""LINE Messaging API で、安くなった品目を友だち全員に1日1通でお知らせする。

NOTIFY_MODE で送るかどうかを切り替える。
  dry  : 送らずに、送るはずだった文と人数・残り通数をログに出す（初期値）
  send : 本当に送る
  off  : 何もしない

LINE は「1回の配信 × 友だちの人数」で通数を数えるので、送る前に今月の残り通数を確かめ、
足りないときは送らない（NOTIFY_QUOTA_RESERVE 通はほかの用途のために残す）。

気になるおむつの登録（PREFS_API_URL があるとき）：
  Cloudflare Workers（worker/）から全員の登録を読み、選んだ品目が安くなった人にだけ送る。
  選んだ品目が同じ人どうしは1回の multicast（500人ずつ）にまとめる。
  PREFS_API_URL がなければ、今までどおり友だち全員に broadcast する。
"""
import logging
import os
from datetime import date, timedelta

import requests

log = logging.getLogger(__name__)

LINE_API = "https://api.line.me/v2/bot"
LP_URL = "https://add-value-sys.github.io/1mai-ikura-lp/?utm_source=line&utm_medium=alert"
# 友だちに「1枚いくら」を紹介する画面（LINE の公式の紹介リンク）
RECOMMEND_URL = "https://line.me/R/nv/recommendOA/@667eogtp"
PRICES_URL = "https://add-value-sys.github.io/1mai-ikura-lp/prices.html?utm_source=line&utm_medium=alert"
# 1通に載せる品目の数。品目が多い日でも LINE の上限（5000文字）を超えないように、残りは値段のページへ案内する
MAX_ITEMS = 8
# 気になるおむつの登録（worker/）。URL がなければ全員に送る
PREFS_API_URL = os.environ.get("PREFS_API_URL", "").rstrip("/")
PREFS_API_TOKEN = os.environ.get("PREFS_API_TOKEN", "")
MULTICAST_MAX = 500  # LINE の multicast の1回の上限

MODE = os.environ.get("NOTIFY_MODE", "dry").lower()
# ほかの用途（手動のお知らせなど）のために残しておく通数
QUOTA_RESERVE = int(os.environ.get("NOTIFY_QUOTA_RESERVE", "20"))
# 同じ品目を続けて知らせない日数（安い日が何日も続いても、通数を使いすぎないように）
REPEAT_DAYS = int(os.environ.get("NOTIFY_REPEAT_DAYS", "7"))


def _token() -> str:
    # 貼り付けたときに紛れ込む前後の空白・改行・BOM を除く
    return os.environ.get("LINE_CHANNEL_TOKEN", "").strip().lstrip("﻿").strip()


def _get(path: str) -> dict:
    resp = requests.get(f"{LINE_API}{path}",
                        headers={"Authorization": f"Bearer {_token()}"}, timeout=10)
    resp.raise_for_status()
    return resp.json()


def build_message(candidates: list[dict]) -> str:
    """安くなった品目をまとめた1通の文を作る。安い割合が大きい順に並べる。"""
    lines = ["【広告】🏷️ 今日、いつもより安いおむつがあります", ""]
    ordered = sorted(candidates, key=lambda c: -c["discount_pct"])
    for c in ordered[:MAX_ITEMS]:
        source = "楽天市場" if c["best"]["source"] == "rakuten" else "Yahoo!ショッピング"
        lines += [
            f"■ {c['item']['label']}",
            f"1枚 {c['best']['per_unit']:.1f}円（いつもより約{c['discount_pct']:.0f}%安い・{source}）",
            c["best"]["url"],
            "",
        ]
    if len(ordered) > MAX_ITEMS:
        lines += [f"ほかに{len(ordered) - MAX_ITEMS}品目が安くなっています。今日の値段はこちら", PRICES_URL, ""]
    lines += [
        "※ 送料無料・ポイントを差し引いた1枚の値段です。値段は調べた時点のもので、売り切れや値上がりすることがあります。",
        "※ 商品のリンクはアフィリエイトリンクです。リンクから買われると、お店から紹介料を受け取ります（商品の値段は変わりません）。",
        *(["お知らせを受け取るおむつは、メニューの「おむつを選ぶ」から変えられます。"] if PREFS_API_URL else []),
        "お知らせが不要になったら、このアカウントをブロックすると止まります。",
        "",
        "しくみはこちら",
        LP_URL,
        "",
        "おむつを買うご家族やお友だちにも教える",
        RECOMMEND_URL,
    ]
    return "\n".join(lines)


def quota_status(today: str) -> dict:
    """今月の上限・使った通数・配信が届く人数を返す。分からない値は None。"""
    status = {"limit": None, "used": None, "recipients": None}
    quota = _get("/message/quota")
    if quota.get("type") == "limited":
        status["limit"] = int(quota["value"])
    status["used"] = int(_get("/message/quota/consumption")["totalUsage"])
    # 友だちの人数は前の日の集計を使う（当日分はまだ出ない）
    yesterday = (date.fromisoformat(today) - timedelta(days=1)).strftime("%Y%m%d")
    followers = _get(f"/insight/followers?date={yesterday}")
    if followers.get("status") == "ready":
        # targetedReaches = ブロックした人などを除いた、配信が届く人数
        status["recipients"] = int(followers.get("targetedReaches") or followers.get("followers") or 0)
    return status


def can_send(status: dict) -> tuple[bool, str]:
    """今月の残り通数で、友だち全員に送れるかを判断する。"""
    if status["recipients"] is None:
        return False, "配信が届く人数が分からない"
    if status["limit"] is None:
        return True, "通数の上限なし"
    left = status["limit"] - status["used"] - QUOTA_RESERVE
    if status["recipients"] > left:
        return False, (f"今月の残りが足りない（上限{status['limit']}・使用{status['used']}・"
                       f"予備{QUOTA_RESERVE}・必要{status['recipients']}）")
    return True, f"残り{left}通・必要{status['recipients']}通"


def broadcast(text: str):
    resp = requests.post(
        f"{LINE_API}/message/broadcast",
        headers={"Authorization": f"Bearer {_token()}", "Content-Type": "application/json"},
        json={"messages": [{"type": "text", "text": text}]},
        timeout=10,
    )
    resp.raise_for_status()


def fetch_subscriptions() -> list[dict] | None:
    """全員の登録 [{"user": ユーザーID, "items": "all" か 品目IDの配列}] を返す。登録の仕組みを使わないなら None。"""
    if not PREFS_API_URL:
        return None
    resp = requests.get(f"{PREFS_API_URL}/subscriptions",
                        headers={"Authorization": f"Bearer {PREFS_API_TOKEN}"}, timeout=15)
    resp.raise_for_status()
    return resp.json()["users"]


def plan(targets: list[dict], users: list[dict]) -> list[tuple[list[dict], list[str]]]:
    """[(その人たちに知らせる品目, ユーザーIDの一覧)] を返す。選んだ品目が同じ人どうしをまとめる。
    選んだ品目がどれも安くなっていない人には送らない。"""
    groups: dict[tuple, tuple[list[dict], list[str]]] = {}
    for u in users:
        chosen = targets if u["items"] == "all" else [c for c in targets if c["item"]["id"] in set(u["items"])]
        if not chosen:
            continue
        k = tuple(sorted(c["item"]["id"] for c in chosen))
        groups.setdefault(k, (chosen, []))[1].append(u["user"])
    return list(groups.values())


def multicast(text: str, user_ids: list[str]):
    for i in range(0, len(user_ids), MULTICAST_MAX):
        resp = requests.post(
            f"{LINE_API}/message/multicast",
            headers={"Authorization": f"Bearer {_token()}", "Content-Type": "application/json"},
            json={"to": user_ids[i:i + MULTICAST_MAX], "messages": [{"type": "text", "text": text}]},
            timeout=10,
        )
        resp.raise_for_status()


def notify(today: str, candidates: list[dict], already_sent_today: bool,
           recent_item_ids: set[str]) -> dict | None:
    """お知らせを1通にまとめて送る（dry なら送らずにログに出す）。

    送った（dry なら送るはずだった）ときは記録用の dict を返す。送らなかったときは None。
    LINE への送信が失敗したときは例外をそのまま投げる。
    """
    if MODE == "off":
        log.info("NOTIFY_MODE=off のため、お知らせは送りません")
        return None
    if already_sent_today:
        log.info("%s のお知らせは送信済みのため、送りません", today)
        return None

    targets = [c for c in candidates if c["item"]["id"] not in recent_item_ids]
    skipped = [c["item"]["label"] for c in candidates if c["item"]["id"] in recent_item_ids]
    if skipped:
        log.info("過去%d日に知らせた品目は送りません: %s", REPEAT_DAYS, "、".join(skipped))
    if not targets:
        return None

    users = fetch_subscriptions()
    if users is not None:
        return _notify_chosen(today, targets, users)

    text = build_message(targets)
    status = {"limit": None, "used": None, "recipients": None}
    if _token():
        status = quota_status(today)
        ok, reason = can_send(status)
    else:
        ok, reason = False, "LINE_CHANNEL_TOKEN がない"

    if MODE != "send":
        log.info("【dry】送るはずだったお知らせ（%s）：\n%s", reason, text)
        return {"mode": "dry", "item_ids": [c["item"]["id"] for c in targets],
                "recipients": status["recipients"]}

    if not ok:
        log.warning("お知らせを送りません: %s", reason)
        return None
    broadcast(text)
    log.info("お知らせを %s 人に送りました（%s）", status["recipients"], reason)
    return {"mode": "send", "item_ids": [c["item"]["id"] for c in targets],
            "recipients": status["recipients"]}


def _notify_chosen(today: str, targets: list[dict], users: list[dict]) -> dict | None:
    """気になるおむつの登録に合わせて、選んだ品目が安くなった人にだけ送る。"""
    groups = plan(targets, users)
    recipients = sum(len(ids) for _, ids in groups)
    item_ids = sorted({c["item"]["id"] for chosen, _ in groups for c in chosen})
    log.info("登録 %d人のうち、知らせる相手は %d人（%dとおりの組み合わせ）", len(users), recipients, len(groups))
    if not recipients:
        return None

    status = {"limit": None, "used": None, "recipients": None}
    if _token():
        status = quota_status(today)
        status["recipients"] = recipients  # 送るのは選んだ人だけなので、友だち全員ではなくこの人数で数える
        ok, reason = can_send(status)
    else:
        ok, reason = False, "LINE_CHANNEL_TOKEN がない"

    if MODE != "send":
        for chosen, ids in groups:
            log.info("【dry】%d人に送るはずだったお知らせ（%s）：\n%s", len(ids), reason, build_message(chosen))
        return {"mode": "dry", "item_ids": item_ids, "recipients": recipients}

    if not ok:
        log.warning("お知らせを送りません: %s", reason)
        return None
    for chosen, ids in groups:
        multicast(build_message(chosen), ids)
    log.info("お知らせを %d 人に送りました（%s）", recipients, reason)
    return {"mode": "send", "item_ids": item_ids, "recipients": recipients}
