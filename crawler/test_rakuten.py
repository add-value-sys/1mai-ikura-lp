"""楽天クライアントの動作確認（楽天には接続しない）。python test_rakuten.py で実行し、NG があれば終了コード1。

楽天の応答（formatVersion=2）の形をまねたデータで、読み取りとエラー処理を確かめる。
"""
import sys

import rakuten_client


class FakeResp:
    def __init__(self, status, data):
        self.status_code = status
        self._data = data
        self.text = str(data)

    def json(self):
        return self._data


PAGE = {
    "count": 3, "page": 1, "pageCount": 1, "hits": 3,
    "Items": [
        {"itemName": "パンパース パンツ Lサイズ 44枚×4パック", "itemPrice": 6600,
         "itemUrl": "https://item.rakuten.co.jp/shop/a/", "affiliateUrl": "https://hb.afl.rakuten.co.jp/a",
         "shopName": "おむつの店", "postageFlag": 0, "pointRate": 1,
         "mediumImageUrls": ["https://thumbnail.image.rakuten.co.jp/a.jpg"]},
        {"itemName": "ふるさと納税 パンパース パンツ L 44枚×4", "itemPrice": 20000,
         "itemUrl": "https://item.rakuten.co.jp/furusato/b/", "shopName": "ふるさと", "mediumImageUrls": []},
        {"itemName": "おむつ 詰め合わせ", "itemPrice": 3000,
         "itemUrl": "https://item.rakuten.co.jp/shop/c/", "shopName": "店", "mediumImageUrls": []},
    ],
}

ng = 0


def check(label, got, expected):
    global ng
    ok = got == expected
    ng += not ok
    print(f"{'OK' if ok else 'NG'}  {label}: {got}（期待 {expected}）")


calls = []
rakuten_client.APP_ID = "test-app"
rakuten_client.ACCESS_KEY = "pk_test"


def fake_get(url, params, headers, timeout):
    calls.append((url, params, headers))
    return FakeResp(200, PAGE)


rakuten_client.requests.get = fake_get

rows = rakuten_client.search("パンパース パンツ L")
check("取れた件数（ふるさと納税と枚数なしは除く）", len(rows), 1)
r = rows[0]
check("枚数", r["count"], 176)
check("1枚あたり", r["per_unit"], 37.5)
check("リンクはアフィリエイトURLを優先", r["url"], "https://hb.afl.rakuten.co.jp/a")
check("取得先", r["source"], "rakuten")
check("新しいドメインを使う", calls[0][0].startswith("https://openapi.rakuten.co.jp/"), True)
check("送料込みだけに絞っている", calls[0][1]["postageFlag"], 1)
check("1ページ30件", calls[0][1]["hits"], 30)
check("アクセスキーはヘッダーで送る（URLに入れない）", ("accessKey" in calls[0][1], calls[0][2]["accessKey"]), (False, "pk_test"))
check("Referer を送る", calls[0][2]["Referer"].startswith("https://"), True)
check("pageCount=1 なら1回だけ呼ぶ", len(calls), 1)

for label, status, body, expected in [
    ("新方式のエラー形式", 403, {"errors": {"errorCode": 403, "errorMessage": "Invalid Access Key"}},
     "HTTP 403: 403: Invalid Access Key"),
    ("ドキュメントのエラー形式", 400, {"error": "wrong_parameter", "error_description": "specify valid applicationId"},
     "HTTP 400: wrong_parameter: specify valid applicationId"),
]:
    rakuten_client.requests.get = lambda url, params, headers, timeout, s=status, b=body: FakeResp(s, b)
    try:
        rakuten_client.search("x")
        check(label, "例外なし", "RuntimeError")
    except RuntimeError as e:
        check(f"{label}の理由を出す（キーは出さない）", str(e), expected)

rakuten_client.ACCESS_KEY = ""
check("アクセスキーなしなら無効", rakuten_client.enabled(), False)

print(f"\nNG: {ng}件")
sys.exit(1 if ng else 0)
