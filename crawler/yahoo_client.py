"""Yahoo! Shopping Item Search API クライアント。

環境変数:
  YAHOO_APP_ID   アプリID（必須）
  YAHOO_VC_SID   バリューコマースのサイトID（任意）
  YAHOO_VC_PID   バリューコマースの広告ID（pid、任意）
                 sid と pid が両方あると、返ってくる商品URLが報酬の付くリンクになる
"""
import os
import time
from urllib.parse import quote

import requests
from parser import extract_count, is_excluded

ENDPOINT = "https://shopping.yahooapis.jp/ShoppingWebService/V3/itemSearch"
APP_ID = os.environ.get("YAHOO_APP_ID", "")
VC_SID = os.environ.get("YAHOO_VC_SID", "")
VC_PID = os.environ.get("YAHOO_VC_PID", "")


def _affiliate_params() -> dict:
    """バリューコマースの sid と pid が両方あるときだけ、アフィリエイト用のパラメータを返す。"""
    if not (VC_SID and VC_PID):
        return {}
    return {
        "affiliate_type": "vc",
        "affiliate_id": f"https://ck.jp.ap.valuecommerce.com/servlet/referral?sid={VC_SID}&pid={VC_PID}&vc_url=",
    }


VC_REFERRAL = "https://ck.jp.ap.valuecommerce.com/servlet/referral"


def _affiliate_url(url: str) -> str:
    """
    API が報酬の付くリンクに変えなかったURL（LOHACO の lohaco.yahoo.co.jp など）を、
    バリューコマースのリンクで包む。sid・pid がないときや、もう包まれているときはそのまま返す。
    """
    if not (VC_SID and VC_PID and url) or url.startswith(VC_REFERRAL):
        return url
    return f"{VC_REFERRAL}?sid={VC_SID}&pid={VC_PID}&vc_url={quote(url, safe='')}"


def _error_message(resp) -> str:
    try:
        return resp.json()["Error"]["Message"]
    except (ValueError, KeyError, TypeError):
        return resp.text[:200]


PER_PAGE = 100   # V3 の件数指定は results（最大100）。hits は無視されて20件になる
MAX_PAGES = 3    # 関連度の高い順に最大300件


def search(query: str) -> list[dict]:
    """
    商品を検索して価格・枚数・URLのリストを返す。
    関連度の高い順（-score）に1ページ100件、最大300件を取得する。
    （以前の -price は「値段の高い順」で、ふるさと納税やギフトばかりが返っていた）
    """
    if not APP_ID:
        raise EnvironmentError("YAHOO_APP_ID が設定されていません")

    results = []
    start = 1

    for _ in range(MAX_PAGES):
        params = {
            "appid": APP_ID,
            "query": query,
            "results": PER_PAGE,
            "start": start,
            "sort": "-score",
            **_affiliate_params(),
        }
        resp = requests.get(ENDPOINT, params=params, timeout=15)
        if resp.status_code != 200:
            # URL には appid が入るので出さず、Yahoo! が返した理由だけを出す
            raise RuntimeError(f"HTTP {resp.status_code}: {_error_message(resp)}")
        data = resp.json()

        batch = data.get("hits", [])
        if not batch:
            break

        for item in batch:
            if is_excluded(item.get("name", "")):
                continue
            count = extract_count(item.get("name", ""))
            if count is None:
                continue
            price = item.get("price")
            if not price:
                continue
            results.append({
                "name": item["name"],
                "price": int(price),
                "count": count,
                "per_unit": round(int(price) / count, 2),
                "url": _affiliate_url(item.get("url", "")),
                "seller": item.get("seller", {}).get("name", ""),
                "image": item.get("image", {}).get("small", ""),
                "source": "yahoo",
            })

        total = data.get("totalResultsAvailable", 0)
        if start + PER_PAGE > total:
            break
        start += PER_PAGE
        time.sleep(2)  # API レートリミット対策

    return results
