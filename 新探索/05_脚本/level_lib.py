# -*- coding: utf-8 -*-
"""车型级别映射 + 对比配对规则（可复用）

级别来源：懂车帝 rank_data 的 outter_detail_type（已用 578 款全集反推校验）
"""
LEVEL_NAMES = {
    0: "微型车", 1: "小型车", 2: "紧凑型车", 3: "中型车", 4: "中大型车", 5: "大型车",
    10: "小型SUV", 11: "紧凑型SUV", 12: "中型SUV", 13: "中大型SUV", 14: "大型SUV",
    21: "中型MPV", 22: "中大型MPV", 23: "大型MPV", 24: "MPV(未细分)",
}

# 排序用：同级别的展示顺序
LEVEL_ORDER = [0, 1, 2, 3, 4, 5, 10, 11, 12, 13, 14, 21, 22, 23, 24]


def level_name(t):
    return LEVEL_NAMES.get(t, "未知")


# 懂车帝车系名与真实车名不一致的个案（品牌, 车系名）→ 展示名
NAME_FIX = {
    ("哈弗", "长城大狗"): "哈弗大狗",
    ("哈弗", "长城H10"): "哈弗H10",
}


def display_name(brand, series):
    """品牌+车系的展示名，去掉重复的品牌前后缀"""
    if (brand, series) in NAME_FIX:
        return NAME_FIX[(brand, series)]
    if series.startswith(brand):
        return series
    if len(brand) >= 4 and series.startswith(brand[-2:]):
        return brand + series[2:]
    return brand + series


def mid_price(v):
    return (float(v["min_price"]) + float(v["max_price"])) / 2.0


def can_pair(a, b, max_gap_wan=3.0, max_start_gap_wan=4.0):
    """两车是否可配对：同级别已由调用方保证，这里只做价格与品牌校验"""
    if a["brand"] == b["brand"]:
        return False
    if abs(mid_price(a) - mid_price(b)) > max_gap_wan:
        return False
    if abs(float(a["min_price"]) - float(b["min_price"])) > max_start_gap_wan:
        return False
    return True


def overlap_ratio(a, b):
    """价格区间重叠度，0~1"""
    lo = max(float(a["min_price"]), float(b["min_price"]))
    hi = min(float(a["max_price"]), float(b["max_price"]))
    if hi <= lo:
        return 0.0
    span = max(float(a["max_price"]), float(b["max_price"])) - min(float(a["min_price"]), float(b["min_price"]))
    return (hi - lo) / span if span > 0 else 0.0


def pair_score(a, b):
    """配对吸引力：价格越接近、销量越同量级，越值得做"""
    price_part = overlap_ratio(a, b) + (1.0 - min(abs(mid_price(a) - mid_price(b)) / 3.0, 1.0))
    hi_sales = max(a["count"], b["count"]) or 1
    sales_part = min(a["count"], b["count"]) / hi_sales      # 销量不要差太悬殊
    return round(0.65 * price_part + 0.35 * sales_part, 3)
