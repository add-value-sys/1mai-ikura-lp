"""Instagram 3回目の投稿画像（カルーセル3枚・1080×1350）を作る。

python marketing/instagram/make_post3.py

1枚目：1年にするといくら変わるか（12/3 のムーニー テープ L、1日7枚の説明用の計算）
2枚目：12/3 の6品目の差（prices.html と同じ数字）
3枚目：LINE の QR（1回目の6枚目を使い回す）
"""
import os

import make_posts as mp
from make_posts import B, R, W, card, f, good, ink, marker, muted, rule

PAGE = {1: 1, 2: 2, 6: 3}
_base = mp.base


def base(n):
    return _base(PAGE[n])


def save(img, n):
    img.save(os.path.join(mp.HERE, f"post3_{PAGE[n]}.png"), optimize=True)


LOW, MID = 40.9, 52.5
PER_YEAR = round((MID - LOW) * 7 * 365 / 100) * 100   # 29,600


def slide_year():
    img, d = base(1)
    d.text((W / 2, 140), "おむつ、買うお店で", font=f(B, 60), fill=ink, anchor="mm")
    d.text((W / 2, 230), "1年に", font=f(B, 60), fill=ink, anchor="mm")
    marker(d, (W / 2, 350), f"約{round(PER_YEAR / 10000)}万円", f(B, 120), anchor="mm")
    d.text((W / 2, 470), "ちがうことも", font=f(B, 60), fill=ink, anchor="mm")
    card(d, [90, 560, W - 90, 1010])
    d.text((140, 620), "ムーニー テープ L（12/3）", font=f(B, 38), fill=ink, anchor="lm")
    d.text((140, 710), "安い店", font=f(R, 36), fill=muted, anchor="lm")
    d.text((W - 140, 710), f"{LOW}円/枚", font=f(B, 48), fill=good, anchor="rm")
    d.text((140, 790), "真ん中のお店", font=f(R, 36), fill=muted, anchor="lm")
    d.text((W - 140, 790), f"{MID}円/枚", font=f(R, 48), fill=ink, anchor="rm")
    d.line([130, 850, W - 130, 850], fill=rule, width=2)
    d.text((140, 920), "1日7枚 × 365日の差", font=f(R, 36), fill=muted, anchor="lm")
    d.text((W - 140, 920), f"約{PER_YEAR:,}円", font=f(B, 52), fill=ink, anchor="rm")
    notes = ["説明のための計算です。実際の値段は日によって変わります。",
             "2026年12月3日 Yahoo!ショッピング調べ。送料無料の出品のみ、",
             "ポイントを差し引いた値段。「安い店」は安い順で下から10%目の出品。",
             "ブランド単位でまとめているため、シリーズによる差も含みます。"]
    y = 1050
    for t in notes:
        d.text((90, y), t, font=f(R, 26), fill=muted)
        y += 40
    save(img, 1)


def slide_table():
    img, d = base(2)
    d.text((W / 2, 130), "6品目とも", font=f(B, 56), fill=ink, anchor="mm")
    marker(d, (W / 2, 220), "約2割の差", f(B, 84), anchor="mm")
    rows = [("ムーニー テープ L", "40.9", "52.5", "22%"),
            ("パンパース パンツ L", "40.3", "50.9", "21%"),
            ("グーン パンツ M", "26.7", "33.4", "20%"),
            ("ムーニー パンツ M", "34.1", "41.9", "19%"),
            ("パンパース ビッグ", "47.4", "57.8", "18%"),
            ("メリーズ パンツ L", "38.6", "47.0", "18%")]
    card(d, [70, 310, W - 70, 1090])
    cols = [110, 690, 860, W - 110]
    d.text((cols[0], 370), "1枚の値段（円）", font=f(R, 32), fill=muted, anchor="lm")
    for x, h in zip(cols[1:], ["安い店", "真ん中", "差"]):
        d.text((x, 370), h, font=f(B, 34), fill=muted, anchor="rm")
    y = 410
    for name, low, mid, diff in rows:
        d.line([100, y, W - 100, y], fill=rule, width=2)
        d.text((cols[0], y + 55), name, font=f(B, 32), fill=ink, anchor="lm")
        d.text((cols[1], y + 55), low, font=f(B, 44), fill=good, anchor="rm")
        d.text((cols[2], y + 55), mid, font=f(R, 40), fill=ink, anchor="rm")
        d.text((cols[3], y + 55), diff, font=f(B, 44), fill=ink, anchor="rm")
        y += 110
    notes = ["2026年12月3日 Yahoo!ショッピング調べ。安い店は毎日入れかわります。",
             "毎朝の最新の値段は「1枚いくら」のページで公開しています。"]
    y = 1130
    for t in notes:
        d.text((90, y), t, font=f(R, 26), fill=muted)
        y += 40
    save(img, 2)


if __name__ == "__main__":
    mp.TOTAL = 3
    mp.base = base
    mp.save = save
    slide_year()
    slide_table()
    mp.slide6()
