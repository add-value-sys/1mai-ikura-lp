# 追跡する商品のマスタ定義
# brand/type/size: 商品名がこれに合わないものは除外（他ブランド・別サイズ・テープとパンツの混入防止）
#   size は parser._sizes の書き方（新生児は "NB"）。検索の言葉は SIZE_WORDS で日本語にする
# count_min/count_max: 商品名から抽出した枚数がこの範囲外なら除外
# id は値段の履歴のキーなので、一度決めたら変えない（最初の6品目の id もそのまま）
#
# 2026-12-11 に 6品目 → 25品目に増やした：4ブランド × テープ（新生児・S・M）とパンツ（M・L・ビッグ）、
# ＋ もとからある ムーニー テープ L。増やす前に Yahoo!ショッピングで1品目あたり50件以上の出品が合うことを確かめた

BRANDS = [("pampers", "パンパース"), ("merries", "メリーズ"), ("moony", "ムーニー"), ("goon", "グーン")]
SIZE_WORDS = {"NB": "新生児", "S": "S", "M": "M", "L": "L", "ビッグ": "ビッグ"}
SIZE_IDS = {"NB": "nb", "S": "s", "M": "m", "L": "l", "ビッグ": "big"}
# 1セットの枚数の範囲（小さいサイズほど1パックの枚数が多い）
COUNT_RANGE = {"NB": (50, 400), "S": (40, 400), "M": (40, 350), "L": (40, 280), "ビッグ": (30, 200)}
# 最初の6品目の枚数の範囲は、履歴と比べられるようにそのまま
KEEP_RANGE = {"goon_pants_m": (40, 300), "moony_pants_m": (40, 280)}
TYPES = [("tape", "テープ", ["NB", "S", "M"]), ("pants", "パンツ", ["M", "L", "ビッグ"])]


def _item(brand_id, brand, type_id, type_, size):
    item_id = f"{brand_id}_{type_id}_{SIZE_IDS[size]}"
    words = f"{brand} {type_} {SIZE_WORDS[size]}"
    lo, hi = KEEP_RANGE.get(item_id, COUNT_RANGE[size])
    return {"id": item_id, "label": words, "brand": brand, "type": type_, "size": size,
            "query_yahoo": words, "query_rakuten": words, "count_min": lo, "count_max": hi}


ITEMS = [_item(bid, b, tid, t, s) for bid, b in BRANDS for tid, t, sizes in TYPES for s in sizes]
ITEMS.append(_item("moony", "ムーニー", "tape", "テープ", "L"))
