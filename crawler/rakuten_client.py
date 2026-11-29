"""楽天市場 商品検索API クライアント（2026年の新方式）。

楽天ウェブサービスは 2026/5/14 に旧方式（app.rakuten.co.jp・アプリIDだけ）を止め、
openapi.rakuten.co.jp ＋ アプリID（UUID形式）＋ アクセスキー（pk_ で始まる）に変わった。
Referer ヘッダーがないと REQUEST_CONTEXT_BODY_HTTP_REFERRER_MISSING で断られるという報告があるので、
アプリに登録したサイトのURLを Referer として送る。

必要な設定（.env または GitHub の Secrets）:
  RAKUTEN_APP_ID        アプリID（必須。なければ楽天は取得しない）
  RAKUTEN_ACCESS_KEY    アクセスキー（必須）
  RAKUTEN_AFFILIATE_ID  楽天アフィリエイトID（任意。あると紹介報酬の付くリンクが返る）
  RAKUTEN_REFERER       アプリに登録したサイトのURL（任意。既定はLPのURL）
  RAKUTEN_ENDPOINT      APIのURL（任意。楽天側でバージョンが変わったときに上書きする）
"""
import os
import time

import requests

from parser import extract_count, is_excluded

ENDPOINT = os.environ.get(
    "RAKUTEN_ENDPOINT", "https://openapi.rakuten.co.jp/ichibams/api/IchibaItem/Search/20260701")
APP_ID = os.environ.get("RAKUTEN_APP_ID", "")
ACCESS_KEY = os.environ.get("RAKUTEN_ACCESS_KEY", "")
AFFILIATE_ID = os.environ.get("RAKUTEN_AFFILIATE_ID", "")
REFERER = os.environ.get("RAKUTEN_REFERER", "https://add-value-sys.github.io/1mai-ikura-lp/")

PER_PAGE = 30    # 楽天の1ページの上限
MAX_PAGES = 4    # 関連度の高い順に最大120件


def enabled() -> bool:
    return bool(APP_ID and ACCESS_KEY)


def _error_message(resp) -> str:
    """楽天のエラーの理由。新方式は {"errors": {"errorCode", "errorMessage"}}、
    ドキュメント上は {"error", "error_description"} なので両方に対応する。"""
    try:
        d = resp.json()
    except ValueError:
        return resp.text[:200]
    e = d.get("errors")
    if isinstance(e, dict):
        return f'{e.get("errorCode", "")}: {e.get("errorMessage", "")}'.strip(": ")
    if isinstance(e, list) and e and isinstance(e[0], dict):
        return f'{e[0].get("errorCode", "")}: {e[0].get("errorMessage", "")}'.strip(": ")
    return f'{d.get("error", "")}: {d.get("error_description", "")}'.strip(": ") or resp.text[:200]


def search(query: str) -> list[dict]:
    """商品を検索して価格・枚数・URLのリストを返す（yahoo_client.search と同じ形）。

    送料込みの商品だけに絞る（postageFlag=1）ので、送料で1枚あたりの値段がずれない。
    """
    if not enabled():
        raise EnvironmentError("RAKUTEN_APP_ID と RAKUTEN_ACCESS_KEY が設定されていません")
    # アクセスキーはURLに残らないようヘッダーで送る
    headers = {"accessKey": ACCESS_KEY, "Referer": REFERER}

    results = []
    for page in range(1, MAX_PAGES + 1):
        params = {
            "applicationId": APP_ID,
            "keyword": query,
            "hits": PER_PAGE,
            "page": page,
            "sort": "standard",
            "availability": 1,      # 在庫ありのみ
            "postageFlag": 1,       # 送料込みのみ
            "formatVersion": 2,
        }
        if AFFILIATE_ID:
            params["affiliateId"] = AFFILIATE_ID
        resp = requests.get(ENDPOINT, params=params, headers=headers, timeout=15)
        if resp.status_code != 200:
            # URL にはアプリIDが入るので出さず、楽天が返した理由だけを出す
            raise RuntimeError(f"HTTP {resp.status_code}: {_error_message(resp)}")
        data = resp.json()

        for item in data.get("Items", []):
            name = item.get("itemName", "")
            if is_excluded(name):
                continue
            count = extract_count(name)
            price = item.get("itemPrice")
            if count is None or not price:
                continue
            images = item.get("mediumImageUrls") or []
            image = images[0] if images and isinstance(images[0], str) else ""
            results.append({
                "name": name,
                "price": int(price),
                "count": count,
                "per_unit": round(int(price) / count, 2),
                "url": item.get("affiliateUrl") or item.get("itemUrl", ""),
                "seller": item.get("shopName", ""),
                "image": image,
                "source": "rakuten",
            })

        if page >= data.get("pageCount", 0):
            break
        time.sleep(1.2)  # 1秒に1回までの制限に合わせる

    return results
