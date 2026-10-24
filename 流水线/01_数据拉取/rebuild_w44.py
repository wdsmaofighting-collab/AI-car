#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI评车 · W44 数据重建（2026-10-24 二次换题最终版）
============================================================
规避错类铁律⑦：拉取时保留 outter_detail_type 权威字段，并按类型硬校验——
  轿车榜(level=jc) 只允许 type ∈ 0~5
  SUV榜(level=suv)  只允许 type ∈ 10~14
  MPV榜(level=mpv)  只允许 type ∈ 20~24
  品牌榜/全车型/时间窗总榜 不限制 type
价格过滤：10 <= min_price < 15 区间法（30万以上: min_price>=30）
输出：直接覆盖 02_图片生成/anim_demo/data/2026-W44_*.json（含 type 字段）
"""
import json, os, sys, urllib.request
from collections import Counter

ROOT = "/Users/peace/Desktop/money/AI评车"
DATA = os.path.join(ROOT, "流水线/02_图片生成/anim_demo/data")
UA = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/126.0 Safari/537.36",
    "Referer": "https://www.dongchedi.com/",
}
API = "https://www.dongchedi.com/motor/pc/car/rank_data"
ENERGY = {"all": None, "fuel": 0, "pure_ev": 1, "phev": 2, "erev": 3}
LEVEL = {"suv": "10,11,12,13,14", "jc": "0,1,2,3,4,5", "mpv": "20,21,22"}
JC_TYPES = {0, 1, 2, 3, 4, 5}
SUV_TYPES = {10, 11, 12, 13, 14}
MPV_TYPES = {20, 21, 22}


def fetch(month, count, energy, level):
    params = [f"month={month}", f"count={count}", "rank_data_type=11"]
    if ENERGY.get(energy) is not None:
        params.append(f"new_energy_type={ENERGY[energy]}")
    if level:
        params.append(f"outter_detail_type={LEVEL[level]}")
    url = API + "?" + "&".join(params)
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def extract(data):
    rows = []

    def walk(o):
        if isinstance(o, dict):
            if "series_name" in o and "count" in o:
                rows.append(o)
                return
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(data)
    rows.sort(key=lambda x: x.get("rank", 999))
    return rows


def keep(row):
    """保留核心字段 + type 权威字段"""
    return {
        "series_id": row.get("series_id"),
        "rank": row.get("rank"),
        "orig_rank": row.get("rank"),
        "series_name": row.get("series_name"),
        "brand_name": row.get("brand_name"),
        "count": row.get("count"),
        "last_rank": row.get("last_rank"),
        "climb": row.get("show_trend"),
        "image": row.get("image"),
        "min_price": row.get("min_price"),
        "max_price": row.get("max_price"),
        "outter_detail_type": row.get("outter_detail_type"),
    }


def filter_brand(rows, brand_keywords):
    return [r for r in rows if any(k in (r.get("brand_name") or "") for k in brand_keywords)]


def filter_price(rows, lo, hi):
    """lo<=min_price<hi；hi=None 表示 lo 以上"""
    out = []
    for r in rows:
        mp = r.get("min_price")
        if mp is None:
            continue
        if lo is not None and mp < lo:
            continue
        if hi is not None and mp >= hi:
            continue
        out.append(r)
    out.sort(key=lambda x: x.get("count", 0), reverse=True)
    return out


def check_types(rows, level, theme):
    bad = []
    allowed = None
    if level == "jc":
        allowed = JC_TYPES
    elif level == "suv":
        allowed = SUV_TYPES
    elif level == "mpv":
        allowed = MPV_TYPES
    for r in rows:
        t = r.get("outter_detail_type")
        if allowed is not None and t not in allowed:
            bad.append(f"{r.get('series_name')}(type={t})")
    if bad:
        print(f"  ❌ {theme}: 错类 {bad}")
    else:
        print(f"  ✅ {theme}: 类型全部正确")
    return bad


def save(fn, rows):
    with open(os.path.join(DATA, fn), "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)


def main():
    # 主题定义: fn, month, count, energy, level, 过滤(品牌词/价格区间), top_n
    jobs = [
        # (输出文件, month, count, energy, level, brand_kw, price(lo,hi), top)
        ("2026-W44_D01_增程SUV榜.json", "202609", 200, "erev", "suv", None, None, 10),
        ("2026-W44_D01_纯电轿车5-10万榜.json", "202609", 300, "pure_ev", "jc", None, (5, 10), 10),
        ("2026-W44_D02_零跑榜.json", "202609", 300, "all", "", ["零跑"], None, 5),
        ("2026-W44_D02_燃油轿车10-15万榜.json", "202609", 300, "fuel", "jc", None, (10, 15), 10),
        ("2026-W44_D03_30万以上SUV榜.json", "202609", 300, "all", "suv", None, (30, None), 10),
        ("2026-W44_D03_纯电轿车15-20万榜.json", "202609", 300, "pure_ev", "jc", None, (15, 20), 10),
        ("2026-W44_D04_丰田榜.json", "202609", 300, "all", "", ["丰田"], None, 8),
        ("2026-W44_D04_近半年销量总榜.json", "500", 500, "all", "", None, None, 10),
        ("2026-W44_D05_纯电轿车20-30万榜.json", "202609", 300, "pure_ev", "jc", None, (20, 30), 10),
        ("2026-W44_D05_燃油SUV20-30万榜.json", "202609", 300, "fuel", "suv", None, (20, 30), 10),
        ("2026-W44_D06_插混轿车15-20万榜.json", "202609", 300, "phev", "jc", None, (15, 20), 10),
        ("2026-W44_D06_纯电轿车5万以下榜.json", "202609", 300, "pure_ev", "jc", None, (None, 5), 10),
        ("2026-W44_D07_燃油轿车20-30万榜.json", "202609", 300, "fuel", "jc", None, (20, 30), 10),
        ("2026-W44_D07_吉利榜.json", "202609", 300, "all", "", ["吉利"], None, 6),
        ("2026-W44_D08_奥迪榜.json", "202609", 300, "all", "", ["奥迪"], None, 5),
        ("2026-W44_D08_燃油SUV10-15万榜.json", "202609", 300, "fuel", "suv", None, (10, 15), 10),
    ]

    ok_all = True
    for fn, month, count, energy, level, brand_kw, price, top in jobs:
        theme = fn.replace("2026-W44_", "").replace(".json", "")
        try:
            rows = extract(fetch(month, count, energy, level))
        except Exception as e:
            print(f"  ❌ {theme}: 拉取失败 {e}")
            ok_all = False
            continue
        # 过滤
        if brand_kw:
            rows = filter_brand(rows, brand_kw)
        if price:
            lo, hi = price
            rows = filter_price(rows, lo, hi)
        rows = [keep(r) for r in rows]
        # 类型硬校验
        bad = check_types(rows[:max(top, 20)], level, theme)
        if bad:
            ok_all = False
            print(f"    → {theme} 有错类，需人工处理")
        rows = rows[:top]
        # 数量校验
        if len(rows) < 5:
            print(f"  ❌ {theme}: 仅 {len(rows)} 条 <5，铁律③不发布")
            ok_all = False
        elif len(rows) > 10:
            print(f"  ❌ {theme}: {len(rows)} 条 >10，截断")
            rows = rows[:10]
        else:
            print(f"  ✅ {theme}: {len(rows)} 条")
        save(fn, rows)

    print("\n" + ("✅ 全部通过" if ok_all else "⚠️ 存在问题需人工处理"))


if __name__ == "__main__":
    main()
