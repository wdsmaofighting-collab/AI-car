# -*- coding: utf-8 -*-
"""_kit.source —— 本地车型库 / 集团映射的读取与聚合。

A2 能耗、B2 细分格局、B4 集团对比共用这一层，避免三次重复解析 3212 行总表。
"""
import collections
import csv
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(os.path.dirname(os.path.dirname(_HERE)))
TOTAL_CSV = os.path.join(BASE, "02_参数库", "车型配置总表.csv")
MAP_CSV = os.path.join(BASE, "02_参数库", "集团映射表.csv")

ENERGY_MAP = {
    "纯电动": "纯电", "汽油": "燃油", "插电式混合动力": "插混",
    "增程式": "增程", "油电混合": "油混", "汽油+48V轻混系统": "轻混", "柴油": "柴油",
}

_CACHE = {}


def num(v):
    if v is None:
        return None
    s = str(v).strip().replace(",", "")
    if s in ("", "-", "—", "NA", "暂无"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def price(v):
    """价格统一成万元。支持 '109800' / '10.98万' / '10.98'。"""
    s = str(v or "").strip()
    if not s or s in ("-", "暂无"):
        return None
    if "万" in s:
        return num(s.replace("万", ""))
    x = num(s)
    if x is None:
        return None
    return x / 10000 if x > 1000 else x


def energy(v):
    return ENERGY_MAP.get((v or "").strip(), (v or "").strip() or "其他")


def band(p):
    if p is None:
        return None
    if p < 10:
        return "10万内"
    if p < 15:
        return "10-15万"
    if p < 20:
        return "15-20万"
    if p < 30:
        return "20-30万"
    if p < 50:
        return "30-50万"
    return "50万以上"


def total():
    """总表逐行 dict，附带归一字段。只读一次。"""
    if "total" in _CACHE:
        return _CACHE["total"]
    rows = []
    with open(TOTAL_CSV, "r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            p = price(r.get("厂商指导价(元)") or r.get("price"))
            rows.append({
                "car": (r.get("car") or "").strip(),
                "brand": (r.get("厂商") or "").strip(),
                "level": (r.get("级别") or "").strip(),
                "energy": energy(r.get("能源类型")),
                "price": p,
                "band": band(p),
                "fuel": num(r.get("WLTC综合油耗(L/100km)")),
                "ev_range": (num(r.get("CLTC纯电续航里程(km)"))
                             or num(r.get("NEDC纯电续航里程(km)"))
                             or num(r.get("WLTC纯电续航里程(km)"))),
                "kwh100": num(r.get("百公里耗电量(kWh/100km)")),
                "battery": num(r.get("电池能量(kWh)")),
                "weight": num(r.get("整备质量(kg)")),
                "raw": r,
            })
    _CACHE["total"] = rows
    return rows


def cars():
    """按 car 去重，取一条代表性配置（价格最低的 trim，贴近入门价）。"""
    if "cars" in _CACHE:
        return _CACHE["cars"]
    best = {}
    for r in total():
        k = r["car"]
        if not k:
            continue
        cur = best.get(k)
        if cur is None or (r["price"] or 1e9) < (cur["price"] or 1e9):
            best[k] = r
    _CACHE["cars"] = list(best.values())
    return _CACHE["cars"]


def brand_map():
    """品牌 → 集团。"""
    if "map" in _CACHE:
        return _CACHE["map"]
    m = {}
    if os.path.exists(MAP_CSV):
        with open(MAP_CSV, "r", encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                b = (r.get("brand") or "").strip()
                if b:
                    m[b] = (r.get("group") or b).strip()
    _CACHE["map"] = m
    return m


def segments(energy_filter=None, min_cars=5):
    """能源×级别×价位段 格子统计，返回 [(能量, 级别, 价位, 车系数, 均价)] 降序。"""
    mp = brand_map()
    grid = collections.defaultdict(list)
    for c in cars():
        if energy_filter and c["energy"] != energy_filter:
            continue
        if not (c["level"] and c["band"]):
            continue
        grid[(c["energy"], c["level"], c["band"])].append(c)
    out = []
    for (e, lv, bd), cs in grid.items():
        if len(cs) < min_cars:
            continue
        prices = [c["price"] for c in cs if c["price"]]
        out.append((e, lv, bd, len(cs), round(sum(prices) / len(prices), 1) if prices else None))
    out.sort(key=lambda x: -x[3])
    return out


def group_count():
    """集团 → (车系数, 品牌数)，只保留 ≥10 车系的。"""
    mp = brand_map()
    g2c = collections.defaultdict(set)
    g2b = collections.defaultdict(set)
    for c in cars():
        g = mp.get(c["brand"], c["brand"])
        g2c[g].add(c["car"])
        g2b[g].add(c["brand"])
    out = [(g, len(v), len(g2b[g])) for g, v in g2c.items() if len(v) >= 10]
    out.sort(key=lambda x: -x[1])
    return out


def group_brands(group):
    """某集团 → [(品牌, 车系数, [车系名...])]，按车系数降序。"""
    cache_key = "gb:%s" % group
    if cache_key in _CACHE:
        return _CACHE[cache_key]
    mp = brand_map()
    b2c = collections.defaultdict(list)
    for c in cars():
        if mp.get(c["brand"], c["brand"]) != group:
            continue
        b2c[c["brand"]].append(c["car"])
    out = [(b, len(set(cs)), sorted(set(cs))) for b, cs in b2c.items()]
    out.sort(key=lambda x: -x[1])
    _CACHE[cache_key] = out
    return out


def segment_cars(energy_name, level, band_name, limit=40):
    """某个细分格子里的车系名（按价格升序）。"""
    out = []
    for c in cars():
        if c["energy"] == energy_name and c["level"] == level and c["band"] == band_name:
            out.append(c["car"])
    return out[:limit]