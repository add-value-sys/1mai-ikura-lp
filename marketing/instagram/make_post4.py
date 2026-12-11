"""Instagram 4回目の投稿画像（カルーセル3枚・1080×1350）を作る。X・LINE の投稿にも使う。

python marketing/instagram/make_post4.py

初めて本番で「安い日」のお知らせが出た 2026/12/10 の実例。
数字は status.json（12/10 版）の パンパース パンツ L：
  12/10 の安い店 31.4円/枚、いつもの安い店 37.6円/枚（12/10 より前の毎日の最安値の中央値）、約16%安い。
1枚目：LINE に届いたお知らせ（本文は crawler/notify.py の build_message と同じ形。絵文字とリンクは省略）
2枚目：毎日の安い店の値段のグラフ（11/29〜12/10）と、44枚パック1つでの差
3枚目：LINE の QR（1回目の6枚目を使い回す）
"""
import os

import make_posts as mp
from make_posts import B, R, W, card, f, good, ink, marker, muted, rule, tag, white

PAGE = {1: 1, 2: 2, 6: 3}
_base = mp.base

ITEM = "パンパース パンツ L"
TODAY, USUAL = 31.4, 37.6
PCT = round((USUAL - TODAY) / USUAL * 100)          # 16
PACK = 44
PACK_DIFF = round((USUAL - TODAY) * PACK / 10) * 10  # 270
HISTORY = [("11/29", 37.6), ("11/30", 37.6), ("12/1", 37.6), ("12/2", 37.6), ("12/3", 37.6), ("12/4", 37.6),
           ("12/5", 37.6), ("12/6", 37.6), ("12/7", 37.6), ("12/8", 37.6), ("12/9", 37.6), ("12/10", 31.4)]
LINE_GREEN = "#06c755"


def base(n):
    return _base(PAGE[n])


def save(img, n):
    img.save(os.path.join(mp.HERE, f"post4_{PAGE[n]}.png"), optimize=True)


def notes(d, lines, y):
    for t in lines:
        d.text((90, y), t, font=f(R, 26), fill=muted)
        y += 40


def slide_line():
    img, d = base(1)
    d.text((W / 2, 130), "おむつが安くなった日に", font=f(B, 58), fill=ink, anchor="mm")
    marker(d, (W / 2, 230), "LINEが届きました", f(B, 80), anchor="mm")
    # LINE のトーク画面風
    card(d, [90, 330, W - 90, 1020], fill="#8cabd9", outline="#8cabd9", radius=36)
    d.ellipse([130, 380, 210, 460], fill=tag)
    d.text((170, 412), "1枚", font=f(B, 26), fill=mp.tagink, anchor="mm")
    d.text((240, 395), "1枚いくら", font=f(B, 30), fill=white, anchor="lm")
    card(d, [230, 430, W - 130, 960], fill=white, outline=white, radius=30)
    x, y = 270, 470
    d.text((x, y), "今日、いつもより安い", font=f(B, 36), fill=ink)
    d.text((x, y + 50), "おむつがあります", font=f(B, 36), fill=ink)
    d.text((x, y + 140), f"■ {ITEM}", font=f(B, 38), fill=ink)
    d.text((x, y + 205), f"1枚 {TODAY}円", font=f(B, 60), fill=good)
    d.text((x, y + 290), f"いつもより約{PCT}%安い", font=f(B, 36), fill=ink)
    d.text((x, y + 340), "（Yahoo!ショッピング）", font=f(R, 30), fill=muted)
    d.text((x, y + 410), "お店のページのリンク", font=f(R, 30), fill="#2f6fd6")
    d.text((W - 150, 985), "2026年12月10日", font=f(R, 26), fill=white, anchor="rm")
    notes(d, ["実際に届いたお知らせです（お店のリンクは省いています）。",
              "値段は調べた時点のもので、売り切れや値上がりすることがあります。"], 1060)
    save(img, 1)


def slide_chart():
    img, d = base(2)
    d.text((W / 2, 130), f"{ITEM}", font=f(B, 50), fill=ink, anchor="mm")
    d.text((W / 2, 215), "毎日の「安い店」の1枚の値段", font=f(R, 38), fill=muted, anchor="mm")
    card(d, [70, 280, W - 70, 840])
    left, right, top, bottom = 190, W - 130, 360, 740
    lo, hi = 28, 40

    def y_of(v):
        return bottom - (v - lo) / (hi - lo) * (bottom - top)
    for v in (30, 35, 40):
        y = y_of(v)
        d.line([left, y, right, y], fill=rule, width=2)
        d.text((left - 20, y), f"{v}円", font=f(R, 28), fill=muted, anchor="rm")
    step = (right - left) / (len(HISTORY) - 1)
    pts = [(left + i * step, y_of(v)) for i, (_, v) in enumerate(HISTORY)]
    d.line(pts, fill=ink, width=6, joint="curve")
    for i, ((day, v), (x, y)) in enumerate(zip(HISTORY, pts)):
        last = i == len(HISTORY) - 1
        r = 14 if last else 7
        d.ellipse([x - r, y - r, x + r, y + r], fill=good if last else ink)
        if i in (0, 5) or last:
            d.text((x, bottom + 40), day, font=f(R if not last else B, 28), fill=ink if last else muted, anchor="mm")
    d.text((pts[5][0], pts[5][1] - 40), f"いつも {USUAL}円", font=f(B, 36), fill=ink, anchor="mm")
    lx, ly = pts[-1]
    d.text((lx - 30, ly + 10), f"{TODAY}円", font=f(B, 48), fill=good, anchor="rt")
    # 1パックでの差
    marker(d, (W / 2, 910), f"約{PCT}%安い日", f(B, 76), anchor="mm")
    d.text((W / 2, 1000), f"{PACK}枚パック1つで約{PACK_DIFF}円の差", font=f(B, 44), fill=ink, anchor="mm")
    notes(d, ["2026年11月29日〜12月10日 Yahoo!ショッピング調べ。送料無料の出品のみ、",
              "ポイントを差し引いた値段。「いつも」は前の日までの毎日の最安値の中央値。",
              "毎日調べて、いつもより1割以上安い日だけLINEでお知らせします。"], 1050)
    save(img, 2)


if __name__ == "__main__":
    mp.TOTAL = 3
    mp.base = base
    mp.save = save
    slide_line()
    slide_chart()
    mp.slide6()
