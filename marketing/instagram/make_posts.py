"""Instagram の投稿画像（カルーセル6枚・1080×1350）を作る。

python marketing/instagram/make_posts.py

色とフォントは LP・X の画像と同じ。数字の書き方は posts.md の「数字の書き方の約束」に合わせる。
"""
import os

import qrcode
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 1080, 1350
paper, ink, muted, tag, tagink, good, rule, white = (
    "#fbfaf6", "#1d2433", "#5d6576", "#ffd84d", "#3a2e00", "#1f8a5b", "#e3e1d8", "#ffffff")
B = "C:/Windows/Fonts/BIZ-UDGothicB.ttc"
R = "C:/Windows/Fonts/BIZ-UDGothicR.ttc"
ADD_URL = "https://line.me/R/ti/p/@667eogtp"
TOTAL = 6


def f(path, size):
    return ImageFont.truetype(path, size)


def base(n):
    img = Image.new("RGB", (W, H), paper)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 16], fill=tag)
    # 左下：小さな値札ロゴと名前
    x, y = 72, H - 96
    d.rounded_rectangle([x, y - 34, x + 64, y + 34], radius=12, fill=tag)
    d.text((x + 32, y - 6), "1枚", font=f(B, 24), fill=tagink, anchor="mm")
    d.text((x + 32, y + 18), "いくら", font=f(B, 13), fill=tagink, anchor="mm")
    d.text((x + 84, y), "1枚いくら", font=f(B, 30), fill=ink, anchor="lm")
    # 右下：ページ番号
    d.text((W - 72, y), f"{n} / {TOTAL}", font=f(R, 28), fill=muted, anchor="rm")
    return img, d


def marker(d, xy, text, font, anchor="la"):
    """黄色の蛍光ペン風の下線を引いてから文字を書く。"""
    box = d.textbbox(xy, text, font=font, anchor=anchor)
    h = box[3] - box[1]
    d.rectangle([box[0] - 6, box[1] + h * 0.55, box[2] + 6, box[3] + 8], fill=tag)
    d.text(xy, text, font=font, fill=ink, anchor=anchor)


def card(d, box, fill=white, outline=rule, width=3, radius=28):
    d.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def save(img, n):
    img.save(os.path.join(HERE, f"post_{n}.png"), optimize=True)


# 1. 表紙：クイズ
def slide1():
    img, d = base(1)
    d.text((W / 2, 150), "おむつ、どっちが安い？", font=f(B, 50), fill=muted, anchor="mm")
    items = [("A", "62枚×3パック", "6,763円"), ("B", "58枚×4パック", "7,980円")]
    y = 250
    for label, name, price in items:
        card(d, [90, y, W - 90, y + 300])
        d.ellipse([130, y + 40, 210, y + 120], fill=ink)
        d.text((170, y + 80), label, font=f(B, 48), fill=white, anchor="mm")
        d.text((250, y + 80), name, font=f(B, 64), fill=ink, anchor="lm")
        d.text((W - 140, y + 210), price, font=f(B, 96), fill=ink, anchor="rm")
        y += 340
    marker(d, (W / 2, 1000), "1枚あたり安いのは？", f(B, 76), anchor="mm")
    d.text((W / 2, 1110), "答えは次へ →", font=f(R, 44), fill=muted, anchor="mm")
    save(img, 1)


# 2. 答え
def slide2():
    img, d = base(2)
    d.text((W / 2, 140), "正解は", font=f(R, 48), fill=muted, anchor="mm")
    marker(d, (W / 2, 240), "B の 58枚×4パック", f(B, 80), anchor="mm")
    d.text((W / 2, 340), "合計は高くても、1枚あたりは安い", font=f(R, 42), fill=ink, anchor="mm")
    rows = [("A", "6,763円 ÷ 186枚", "36.4円", False), ("B", "7,980円 ÷ 232枚", "34.4円", True)]
    y = 420
    for label, calc, per, win in rows:
        card(d, [90, y, W - 90, y + 230], outline=good if win else rule, width=6 if win else 3)
        d.ellipse([130, y + 40, 200, y + 110], fill=good if win else muted)
        d.text((165, y + 75), label, font=f(B, 42), fill=white, anchor="mm")
        d.text((230, y + 75), calc, font=f(R, 46), fill=ink, anchor="lm")
        d.text((W - 140, y + 165), per, font=f(B, 88), fill=good if win else ink, anchor="rs")
        d.text((230, y + 165), "1枚あたり", font=f(R, 40), fill=muted, anchor="ls")
        y += 270
    card(d, [90, y + 10, W - 90, y + 200], fill=tag, outline=tag)
    d.text((W / 2, y + 75), "1枚あたり 2.0円 の差", font=f(B, 56), fill=tagink, anchor="mm")
    d.text((W / 2, y + 145), "1日6枚なら、1か月で約360円", font=f(R, 42), fill=tagink, anchor="mm")
    d.text((W / 2, 1180), "※ 値段は説明用の例です", font=f(R, 30), fill=muted, anchor="mm")
    save(img, 2)


# 3. 計算のしかた
def slide3():
    img, d = base(3)
    marker(d, (W / 2, 170), "計算はこれだけ", f(B, 84), anchor="mm")
    card(d, [90, 290, W - 90, 640])
    d.text((W / 2, 370), "値段 ÷ 全部の枚数", font=f(B, 70), fill=ink, anchor="mm")
    d.text((W / 2, 455), "＝ 1枚の値段", font=f(B, 70), fill=good, anchor="mm")
    d.line([170, 520, W - 170, 520], fill=rule, width=3)
    d.text((W / 2, 580), "全部の枚数 ＝ 1パックの枚数 × パック数", font=f(R, 38), fill=muted, anchor="mm")
    d.text((140, 720), "例）58枚×4パック 7,980円", font=f(B, 46), fill=ink)
    d.text((140, 800), "7,980円 ÷ 232枚 ＝ 34.4円", font=f(R, 46), fill=ink)
    d.text((140, 930), "比べるときのコツ", font=f(B, 46), fill=ink)
    tips = ["送料がかかるなら、値段に足す", "ポイントが付くなら、値段から引く", "サイズとパンツ／テープをそろえる"]
    y = 1010
    for t in tips:
        d.ellipse([146, y + 14, 170, y + 38], fill=tag)
        d.text((190, y + 26), t, font=f(R, 42), fill=ink, anchor="lm")
        y += 70
    save(img, 3)


# 4. 実際の差（LP と同じ調査）
def slide4():
    img, d = base(4)
    d.text((W / 2, 130), "同じおむつでも", font=f(B, 56), fill=ink, anchor="mm")
    marker(d, (W / 2, 220), "お店で約2割ちがう", f(B, 84), anchor="mm")
    rows = [("グーン パンツ M", "24.3", "31.8", "24%"),
            ("パンパース パンツ ビッグ", "47.5", "60.4", "21%"),
            ("メリーズ パンツ L", "35.4", "44.6", "21%"),
            ("ムーニー テープ L", "41.2", "51.2", "20%")]
    card(d, [70, 320, W - 70, 1000])
    cols = [110, 690, 860, W - 110]  # 名前の左端、安い店・真ん中・差の右端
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
    notes = ["2026年11月27日 Yahoo!ショッピング調べ。送料無料の出品のみ、",
             "ポイントを差し引いた値段。「安い店」は安い順で下から10%目の出品。",
             "ブランド単位でまとめているため、シリーズによる差も含みます。",
             "値段は調べた時点のものです。"]
    y = 1040
    for t in notes:
        d.text((90, y), t, font=f(R, 26), fill=muted)
        y += 40
    save(img, 4)


# 5. サービスの説明
def slide5():
    img, d = base(5)
    d.text((W / 2, 150), "でも、毎日計算するのは無理…", font=f(B, 56), fill=muted, anchor="mm")
    marker(d, (W / 2, 280), "「1枚いくら」が", f(B, 80), anchor="mm")
    d.text((W / 2, 390), "代わりにチェックします", font=f(B, 72), fill=ink, anchor="mm")
    steps = [("1", "楽天・Yahoo!ショッピングの", "おむつの値段を毎日調べる"),
             ("2", "1枚あたりの値段に", "そろえて比べる"),
             ("3", "いつもより安い日に", "LINEでお知らせ")]
    y = 490
    for num, l1, l2 in steps:
        card(d, [90, y, W - 90, y + 160])
        d.ellipse([130, y + 40, 210, y + 120], fill=tag)
        d.text((170, y + 80), num, font=f(B, 48), fill=tagink, anchor="mm")
        d.text((250, y + 52), l1, font=f(R, 40), fill=muted, anchor="lm")
        d.text((250, y + 110), l2, font=f(B, 48), fill=ink, anchor="lm")
        y += 190
    marker(d, (W / 2, 1120), "登録も利用も無料", f(B, 60), anchor="mm")
    save(img, 5)


# 6. 先行登録（LINE）
def slide6():
    img, d = base(6)
    d.text((W / 2, 150), "いまは先行登録の受付中", font=f(R, 46), fill=muted, anchor="mm")
    marker(d, (W / 2, 260), "LINEで友だち追加", f(B, 84), anchor="mm")
    d.text((W / 2, 360), "するだけで登録できます（無料）", font=f(B, 50), fill=ink, anchor="mm")
    q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=14, border=2)
    q.add_data(ADD_URL)
    q.make(fit=True)
    code = q.make_image(fill_color=ink, back_color="white").convert("RGB")
    s = 460
    code = code.resize((s, s), Image.NEAREST)
    card(d, [(W - s) / 2 - 40, 440, (W + s) / 2 + 40, 440 + s + 80])
    img.paste(code, (int((W - s) / 2), 480))
    d.text((W / 2, 1060), "プロフィールのリンクからも登録できます", font=f(B, 44), fill=ink, anchor="mm")
    d.text((W / 2, 1130), "LINE ID：@667eogtp", font=f(R, 38), fill=muted, anchor="mm")
    save(img, 6)


if __name__ == "__main__":
    for fn in (slide1, slide2, slide3, slide4, slide5, slide6):
        fn()
