"""Yahoo! クライアントの動作確認（Yahoo! には接続しない）。python test_yahoo.py で実行し、NG があれば終了コード1。

バリューコマースの sid・pid があるときだけアフィリエイト用のパラメータを送ることを確かめる。
"""
import sys

import yahoo_client


class FakeResp:
    status_code = 200

    def __init__(self, data):
        self._data = data
        self.text = str(data)

    def json(self):
        return self._data


PAGE = {
    "totalResultsAvailable": 1,
    "hits": [
        {"name": "パンパース パンツ Lサイズ 44枚×4パック", "price": 6600,
         "url": "https://ck.jp.ap.valuecommerce.com/servlet/referral?sid=1&pid=2&vc_url=x",
         "seller": {"name": "おむつの店"}, "image": {"small": "https://example.com/a.jpg"}},
    ],
}

ng = 0


def check(label, got, expected):
    global ng
    ok = got == expected
    ng += not ok
    print(f"{'OK' if ok else 'NG'}  {label}: {got}（期待 {expected}）")


calls = []


def fake_get(url, params, timeout):
    calls.append(params)
    return FakeResp(PAGE)


yahoo_client.requests.get = fake_get
yahoo_client.APP_ID = "test-app"

# sid・pid がないとき：アフィリエイトのパラメータは送らない
yahoo_client.VC_SID, yahoo_client.VC_PID = "", ""
items = yahoo_client.search("パンパース パンツ L")
check("sid・pid なし：affiliate_type を送らない", "affiliate_type" in calls[-1], False)
check("sid・pid なし：商品を読み取れる", len(items), 1)

# 片方だけのとき：送らない
yahoo_client.VC_SID, yahoo_client.VC_PID = "3791006", ""
yahoo_client.search("パンパース パンツ L")
check("sid だけ：affiliate_type を送らない", "affiliate_type" in calls[-1], False)

# 両方あるとき：バリューコマースのリンクを送る
yahoo_client.VC_SID, yahoo_client.VC_PID = "3791006", "892768317"
items = yahoo_client.search("パンパース パンツ L")
check("sid・pid あり：affiliate_type", calls[-1].get("affiliate_type"), "vc")
check("sid・pid あり：affiliate_id", calls[-1].get("affiliate_id"),
      "https://ck.jp.ap.valuecommerce.com/servlet/referral?sid=3791006&pid=892768317&vc_url=")
check("sid・pid あり：返ってきたURLをそのまま使う", items[0]["url"], PAGE["hits"][0]["url"])

# LOHACO のように API が包まずに返したURLは、こちらで包む
LOHACO = "https://lohaco.yahoo.co.jp/store/h-lohaco/item/p648077/"
PAGE["hits"].append({"name": "ムーニーマン パンツ M 52枚×3パック", "price": 4884, "url": LOHACO,
                     "seller": {"name": "LOHACO by アスクル"}, "image": {"small": ""}})
PAGE["totalResultsAvailable"] = 2
items = yahoo_client.search("ムーニー パンツ M")
check("sid・pid あり：LOHACO のURLを包む", items[1]["url"],
      "https://ck.jp.ap.valuecommerce.com/servlet/referral?sid=3791006&pid=892768317"
      "&vc_url=https%3A%2F%2Flohaco.yahoo.co.jp%2Fstore%2Fh-lohaco%2Fitem%2Fp648077%2F")

yahoo_client.VC_SID, yahoo_client.VC_PID = "", ""
items = yahoo_client.search("ムーニー パンツ M")
check("sid・pid なし：LOHACO のURLはそのまま", items[1]["url"], LOHACO)

sys.exit(1 if ng else 0)
