"""楽天市場 商品検索API クライアント。

必要な設定（.env または GitHub の Secrets）:
  RAKUTEN_APP_ID        楽天ウェブサービスで発行したアプリID（必須。なければ楽天は取得しない）
  RAKUTEN_AFFILIATE_ID  楽天アフィリエイトID（任意。あると紹介報酬の付くリンクが返る）
  RAKUTEN_ACCESS_KEY    アクセスキー（任意。新しい形式のアプリで求められる場合だけ）
  RAKUTEN_ENDPOINT      APIのURL（任意。楽天側でURLが変わったときに上書きする）
"""
import os
import time

import requests

from parser import extract_count, is_excluded

ENDPOINT = os.environ.get(
    "RAKUTEN_ENDPOINT", "https://app.rakuten.co.jp/services/api/IchibaItem/Search/20220601")
APP_ID = os.environ.get("RAKUTEN_APP_ID", "")
AFFILIATE_ID = os.environ.get("RAKUTEN_AFFILIATE_ID", "")
ACCESS_KEY = os.environ.get("RAKUTEN_ACCESS_KEY", "")

PER_PAGE = 30    # 楽天の1ページの上限
MAX_PAGES = 4    # 関連度の高い順に最大120件


def enabled() -> bool:
    return bool(APP_ID)


def _error_message(resp) -> str:
    try:
        d = resp.json()
        return f'{d.get("error", "")}: {d.get("error_description", "")}'.strip(": ")
    except ValueError:
        return resp.text[:200]


def search(query: str) -> list[dict]:
    """商品を検索して価格・枚数・URLのリストを返す（yahoo_client.search と同じ形）。

    送料込みの商品だけに絞る（postageFlag=1）ので、送料で1枚あたりの値段がずれない。
    """
    if not APP_ID:
        raise EnvironmentError("RAKUTEN_APP_ID が設定されていません")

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
        if ACCESS_KEY:
            params["accessKey"] = ACCESS_KEY
        resp = requests.get(ENDPOINT, params=params, timeout=15)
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
