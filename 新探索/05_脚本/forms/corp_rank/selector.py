# -*- coding: utf-8 -*-
"""corp_rank 选题与取数：本地车型配置总表聚合 + 切面选题 + 周内避让。

口径：主指标＝在售车系数（去重车系），不等于销量；单期只用一种本地聚合口径，不混排。
数据来自总表（C.TOTAL）与集团映射表（参数库）；处罚车按归一化匹配剔除（铁律 33/70）。
"""
import collections
import csv
import os
import re

from core import config as C

MAP = os.path.join(C.BASE, "02_参数库", "集团映射表.csv")
TOTAL = C.MASTER

NE = {"纯电动", "插电式混合动力", "增程式"}

ENERGY_SHORT = {
    "纯电动": "纯电", "插电式混合动力": "插混", "增程式": "增程", "油电混合": "混动",
}

# 平台处罚过的车系，本期不出现（与对比/榜单链路同一口径，归一化后匹配）
BANNED = {
    "零跑D19", "比亚迪大唐EV", "深蓝S09",
    "大众ID.ERA5S", "马自达EZ-6",
    "岚图追光S", "广汽传祺向往S9", "比亚迪海狮08DM",
}


def _norm(s):
    return re.sub(r"[\s.\-·()（）_]", "", str(s or "")).lower()


_BANNED_NORM = [(_norm(b), _norm(b)[2:] if len(_norm(b)) > 2 else _norm(b)) for b in BANNED]


def _is_banned(brand, series):
    full = _norm((brand or "") + (series or ""))
    name = _norm(series)
    for full_b, short_b in _BANNED_NORM:
        if full_b and (full_b == full or full_b in full):
            return True
        if short_b and short_b in name:
            return True
    return False


def _clean(v):
    v = (v or "").strip()
    if not v:
        return None
    if re.search(r"\d", v) and ("万" in v or "." in v):
        return None
    return v


def _energy_short(e):
    e = (e or "").strip()
    if e in ENERGY_SHORT:
        return ENERGY_SHORT[e]
    if e and ("汽油" in e or "柴油" in e or "CNG" in e or "48V" in e):
        return "燃油"
    return e or "—"


# 动力版本后缀（长到短，先剥 EM-i 再剥 EM）；同车系不同动力归一为一款车系。
# 配置版本后缀（PLUS/PRO/MAX/GT 等）不在此列，保留为正式车系名。
_SUFFIX = ["EM-i", "PHEV", "DM-i", "DMH", "TDM", "DMp", "HEV", "REV", "EVL", "EV", "DM", "EM"]
_SUF_RE = re.compile("(" + "|".join(_SUFFIX) + r")$", re.I)


def _clean_series(brand, car):
    """清洗车系名：剥厂商全称前缀 + 尾部动力版本后缀；剥离失败保留原值。"""
    v = (car or "").strip()
    if brand and v.startswith(brand):
        v = v[len(brand):].strip()
    for _ in range(2):
        m = _SUF_RE.search(v)
        if not m:
            break
        v = v[:m.start()].rstrip("-· ")
    return v or (car or "").strip()


def _price_num(s):
    m = re.search(r"([\d.]+)", str(s or ""))
    return float(m.group(1)) if m else None


def load_map():
    """读集团映射表：brand -> {group, camp, origin, note}。"""
    mp = {}
    with open(MAP, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            mp[r["brand"]] = r
    return mp


def aggregate(mp):
    """聚合总表，返回 (grp, brand)。

    grp[group] = {brands:set, series:{key:展示名}, ne, camp, origin}
    brand[b]   = {group, series:{key:展示名}, info:{key:{energy,level,price}}, ne}
    车系按清洗后归一化名去重，同车系不同动力版本合并为一款。
    """
    grp = collections.defaultdict(lambda: {
        "brands": set(), "series": {}, "ne": 0, "camp": "", "origin": ""})
    brand = collections.defaultdict(lambda: {
        "series": {}, "info": {}, "ne": 0, "group": ""})

    with open(TOTAL, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            b = _clean(r.get("厂商", ""))
            if not b or b not in mp:
                continue
            car = (r.get("car") or "").strip()
            m = mp[b]
            g = grp[m["group"]]
            g["brands"].add(b)
            g["camp"] = m["camp"]
            g["origin"] = m["origin"]
            if not car or _is_banned(b, car):
                continue
            key = _norm(_clean_series(b, car))
            disp = _clean_series(b, car)
            is_ne = r.get("能源类型") in NE
            if key not in g["series"]:
                g["series"][key] = disp
                if is_ne:
                    g["ne"] += 1
            bd = brand[b]
            bd["group"] = m["group"]
            if key not in bd["series"]:
                bd["series"][key] = disp
                if is_ne:
                    bd["ne"] += 1
            info = bd["info"].setdefault(
                key, {"energy": "—", "level": "—", "price": None})
            if info["energy"] == "—":
                info["energy"] = _energy_short(r.get("能源类型"))
            if info["level"] == "—":
                info["level"] = (r.get("级别") or "").strip() or "—"
            p = _price_num(r.get("price"))
            if p is not None and (info["price"] is None or p < info["price"]):
                info["price"] = p
    return grp, brand


# ---------- 切面选题 ----------

def pick_overview(grp, count=10, brand=None):
    """总览榜：按集团在售车系数 Top N，返回可序列化行列表。

    brand 传进来时，「代表车系」取该集团里车系最多的那个品牌的前 2 款；
    按字符串排序会出现「03 / 06」「M9 / S」这种读不出意思的组合。
    """
    rows = []
    for k, v in sorted(grp.items(), key=lambda kv: -len(kv[1]["series"]))[:count]:
        members = sorted(v["brands"])
        if brand:
            main = max(members, key=lambda b: len((brand.get(b) or {}).get("series") or {}))
            seq = list(((brand.get(main) or {}).get("series") or {}).values())
        else:
            seq = list(v["series"].values())
        top2 = " / ".join(seq[:2])
        rows.append({
            "corp": k,
            "full_name": "%s · %s" % (v["camp"], v["origin"]),
            "sub_brands": "/".join(members),
            "series_count": len(v["series"]),
            "top_series": top2,
            "camp": v["camp"],
            "origin": v["origin"],
            "members": members,
        })
    return rows


def pick_branches(brand, grp, group_name):
    """分层卡：某集团下各子品牌一行（含前 4 款车型名，供缩略图条）。"""
    gv = grp[group_name]
    members = sorted(gv["brands"], key=lambda b: -len(brand[b]["series"]))
    branches = []
    for b in members:
        series = sorted(brand[b]["series"].values())
        info = brand[b]["info"]
        ne_cnt = sum(1 for v in info.values() if v["energy"] in ("纯电", "插混", "增程"))
        models = [{"name": n} for n in series[:4]]
        branches.append({
            "brand": b,
            "count": len(series),
            "ne": ne_cnt,
            "sample": " / ".join(series[:3]),
            "models": models,
        })
    return branches


def pick_detail(brand, subject, exclude=None):
    """车型卡：某主体下车系明细，返回 [{name, energy, level, price}]。

    exclude: 周内已上车系归一化集合（对比/历史已用车），命中即剔除。
    """
    exclude = exclude or set()
    bd = brand[subject]
    items = []
    for key, disp in sorted(bd["series"].items(), key=lambda kv: kv[1]):
        if key in exclude:
            continue
        info = bd["info"].get(key, {"energy": "—", "level": "—", "price": None})
        items.append({
            "name": disp,
            "energy": info.get("energy", "—"),
            "level": info.get("level", "—"),
            "price": info.get("price"),
        })
    return items
