"""商品名から1セットの枚数を抽出する。"""
import re
import unicodedata

# 1枚あたりの値段を比べる対象にしない商品（値段がおむつ代そのものではない）
EXCLUDE_WORDS = [
    "ふるさと納税",                       # 値段は寄付額
    "定期便",                             # 複数回分の値段
    "おむつケーキ", "オムツケーキ", "ダイパーケーキ", "オムツタワー",  # ギフト
    "おしりふき", "お尻拭き", "おしり拭き",  # おしりふきとのセット
    "水あそび", "水遊び", "スイミング",   # 水あそび用パンツ
    "おやすみ", "夜用",                   # 夜用（別の商品）
    "クーポン", "宿泊券",
    "売り切れました",                     # 商品名に書かれた在庫切れ（「売り切れ次第終了」は残す）
]

_UNIT = r"(?:パック|個|袋|セット|P|ケース|箱|点)"


def is_excluded(name: str) -> bool:
    """比較の対象にしない商品なら True。"""
    n = unicodedata.normalize("NFKC", name)
    return any(w in n for w in EXCLUDE_WORDS)


BRAND_WORDS = {
    "グーン": ["グーン", "GOO.N", "GOON"],
    "パンパース": ["パンパース", "PAMPERS"],
    "メリーズ": ["メリーズ", "MERRIES"],
    "ムーニー": ["ムーニー", "MOONY"],
}
# ムーニーマンはムーニーのパンツタイプの名前
TYPE_WORDS = {"パンツ": ["パンツ", "ムーニーマン"], "テープ": ["テープ"]}


def _sizes(n: str) -> set[str]:
    """商品名に出てくるサイズ（新生児・S・M・L・ビッグ・ビッグより大きい など）の集合。"""
    found = set()
    for word, size in (("ビッグより大きい", "XBIG"), ("ビッグ大", "XBIG"), ("スーパービッグ", "XBIG"), ("新生児", "NB")):
        if word in n:
            found.add(size)
            n = n.replace(word, " ")
    if "ビッグ" in n or "BIG" in n.upper():
        found.add("ビッグ")
    for m in re.finditer(r"(?<![A-Za-z])([SML])(?![A-Za-z])", n):
        found.add(m.group(1))
    return found


def matches_item(name: str, item: dict) -> bool:
    """商品名が、追跡している品目（ブランド・テープ/パンツ・サイズ）に合うなら True。
    別のサイズも書かれている名前（サイズ選択式の出品など）は、どのサイズの値段か分からないので外す。"""
    n = unicodedata.normalize("NFKC", name)
    up = n.upper()
    if not any(w.upper() in up for w in BRAND_WORDS.get(item["brand"], [item["brand"]])):
        return False
    own = TYPE_WORDS[item["type"]]
    other = [w for t, ws in TYPE_WORDS.items() if t != item["type"] for w in ws]
    if not any(w in n for w in own) or any(w in n for w in other):
        return False
    return _sizes(n) == {item["size"]}


def _normalize(name: str) -> str:
    # 全角の数字・記号・括弧を半角にそろえ、掛け算の記号を x にする
    n = unicodedata.normalize("NFKC", name)
    for ch in "×✕✖*":
        n = n.replace(ch, "x")
    return n


def extract_count(name: str) -> int | None:
    """
    商品名から合計枚数を返す。解析できない場合は None。

    対応パターン例:
      "54枚×3パック"                → 162
      "44枚入り×4個" "(44枚入り)×3パック" "(48枚) × 4個" → 掛け算
      "52枚入  6個セット"           → 312（記号なしの掛け算）
      "3袋入×4セット(1袋54枚)"      → 648
      "144枚(48枚×3)"              → 144
      "176枚"                      → 176
      "単品20個セット … 66枚*2ケース" → 2640（外側のまとめ売りも掛ける）
      "144枚 72枚 2P"               → 144（合計と内訳の両方が書かれている）
    """
    n = _normalize(name)

    # "3袋入x4セット(1袋54枚)"
    m = re.search(r"(\d+)\s*(?:袋|パック|個)入り?\s*x\s*(\d+)\s*" + _UNIT + r"?.*?1\s*(?:袋|パック|個)\s*(\d+)\s*枚", n)
    if m:
        return int(m.group(1)) * int(m.group(2)) * int(m.group(3))

    # "N枚 x M" — 間に「入り」や閉じ括弧があってもよい
    m = re.search(r"(\d+)\s*枚\s*(?:入り?)?\s*[)\]]?\s*x\s*(\d+)", n)
    if not m:
        # "N枚入 Mセット" "N枚入 M個セット" — 記号なしの掛け算
        m = re.search(r"(\d+)\s*枚\s*入り?\s*[)\]]?\s*(\d+)\s*(?:個|パック|袋)?\s*セット", n)
    if m:
        total = int(m.group(1)) * int(m.group(2))
        # 枚数の外側にある「単品20個セット」などのまとめ売りも掛ける
        rest = n[:m.start()] + " " + n[m.end():]
        outer = re.search(r"(\d+)\s*個\s*セット", rest)
        if outer:
            total *= int(outer.group(1))
        return total

    # 単体: "176枚" "176枚入"
    m = re.search(r"(\d+)\s*枚", n)
    if m:
        total = int(m.group(1))
        rest = n[:m.start()] + " " + n[m.end():]
        others = {int(c) for c in re.findall(r"(\d+)\s*枚", rest)}

        def times(k: int) -> int:
            # 別の枚数 × k がちょうど total なら、total はもう合計の枚数なので掛けない（"144枚 72枚 2P"）
            return total if k and total % k == 0 and total // k in others - {total} else total * k

        outer = re.search(r"(\d+)\s*(?:個|パック|袋)\s*セット", rest)
        if outer:
            return times(int(outer.group(1)))
        # 枚数より後ろに離れて書かれた掛け算: "76枚(×3セット)" "36枚(12-22kg)×4" "M66枚 3個" "46枚」 3個の詰合せ"
        after = n[m.end():]
        mult = re.search(r"x\s*(\d+)|(\d+)\s*(?:個|パック|袋|P)(?!\w*kg)", after)
        if mult:
            return times(int(mult.group(1) or mult.group(2)))
        return total

    return None
