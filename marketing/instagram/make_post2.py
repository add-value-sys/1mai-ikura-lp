"""Instagram 2回目の投稿画像（カルーセル3枚・1080×1350）を作る。

python marketing/instagram/make_post2.py

1枚目：12/2 の Yahoo!ショッピング調べの差（X の投稿②と同じ数字）
2枚目・3枚目：1回目の 5枚目（サービスの説明）と 6枚目（LINE の QR）を、ページ番号だけ変えて使い回す。
"""
import os

import make_posts as mp
from make_posts import B, R, W, card, f, good, ink, marker, muted, rule

PAGE = {1: 1, 5: 2, 6: 3}   # 1回目のスライド番号 → 2回目のページ番号
_base = mp.base


def base(n):
    return _base(PAGE[n])


def save(img, n):
    img.save(os.path.join(mp.HERE, f"post2_{PAGE[n]}.png"), optimize=True)


# 1. 12/2 の実際の差
def slide_data():
    img, d = base(1)
    d.text((W / 2, 130), "同じおむつでも", font=f(B, 56), fill=ink, anchor="mm")
    marker(d, (W / 2, 220), "お店で約2割ちがう", f(B, 84), anchor="mm")
    rows = [("ムーニー パンツ M", "34.8", "45.4", "23%"),
            ("パンパース パンツ L", "40.3", "51.2", "21%"),
            ("グーン パンツ M", "27.0", "33.8", "20%"),
            ("ムーニー テープ L", "42.2", "53.0", "20%")]
    card(d, [70, 320, W - 70, 1000])
    cols = [110, 690, 860, W - 110]
    d.text((cols[0], 380), "1枚の値段（円）", font=f(R, 32), fill=muted, anchor="lm")
    for x, h in zip(cols[1:], ["安い店", "真ん中", "差"]):
        d.text((x, 380), h, font=f(B, 34), fill=muted, anchor="rm")
    y = 430
    for name, low, mid, diff in rows:
        d.line([100, y, W - 100, y], fill=rule, width=2)
        d.text((cols[0], y + 70), name, font=f(B, 34), fill=ink, anchor="lm")
        d.text((cols[1], y + 70), low, font=f(B, 48), fill=good, anchor="rm")
        d.text((cols[2], y + 70), mid, font=f(R, 44), fill=ink, anchor="rm")
        d.text((cols[3], y + 70), diff, font=f(B, 48), fill=ink, anchor="rm")
        y += 140
    notes = ["2026年12月2日 Yahoo!ショッピング調べ。送料無料の出品のみ、",
             "ポイントを差し引いた値段。「安い店」は安い順で下から10%目の出品。",
             "ブランド単位でまとめているため、シリーズによる差も含みます。",
             "値段は調べた時点のものです。"]
    y = 1040
    for t in notes:
        d.text((90, y), t, font=f(R, 26), fill=muted)
        y += 40
    save(img, 1)


if __name__ == "__main__":
    mp.TOTAL = 3
    mp.base = base
    mp.save = save
    slide_data()
    mp.slide5()
    mp.slide6()
