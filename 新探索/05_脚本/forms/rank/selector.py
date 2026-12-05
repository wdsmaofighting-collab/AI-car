# -*- coding: utf-8 -*-
"""销量榜选题与取数：懂车帝 rank_data 直连 + 维度周轮转 + 时效校验（铁律 70/33）。

数据源免登录直连；单期只用一种销量口径，不混排。
"""
import json
import os
import urllib.request

UA = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/126.0 Safari/537.36",
    "Referer": "https://www.dongchedi.com/",
}
API = "https://www.dongchedi.com/motor/pc/car/rank_data"
ENERGY = {"all": None, "fuel": 0, "pure_ev": 1, "phev": 2, "erev": 3}
LEVEL = {"suv": "10,11,12,13,14", "jc": "0,1,2,3,4,5", "mpv": "20,21,22"}

# 四类维度按周序号轮转，周内不重复（铁律 70）
DIMENSIONS = ["level", "energy", "price", "brand"]

DIM_CN = {"level": "级别", "energy": "能源", "price": "价位段", "brand": "品牌"}
ITEM_CN = {
    "suv": "SUV", "jc": "轿车", "mpv": "MPV",
    "pure_ev": "纯电", "phev": "插混", "erev": "增程", "fuel": "燃油",
}

# 各维度下的子项轮换
_LEVEL_ITEMS = ["suv", "jc", "mpv"]
_ENERGY_ITEMS = ["pure_ev", "phev", "erev", "fuel"]
_PRICE_BANDS = ["10-15万", "15-20万", "20-30万"]
_BRANDS = ["比亚迪", "吉利", "大众"]


def fetch(month, count, energy="all", level=""):
    """直连接口返回原始 JSON。month: 202609 单月 / 500 近半年 / 1000 近一年。"""
    params = ["month=%s" % month, "count=%d" % count, "rank_data_type=11"]
    if ENERGY.get(energy) is not None:
        params.append("new_energy_type=%d" % ENERGY[energy])
    if level:
        params.append("outter_detail_type=%s" % LEVEL[level])
    url = API + "?" + "&".join(params)
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def extract(data):
    """从返回中收集含 series_name/count 的条目，按排名排序。"""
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


def dimension_for(week_idx):
    """按周序号返回本周榜单维度。"""
    return DIMENSIONS[week_idx % len(DIMENSIONS)]


def _item_for(dim, sub_idx):
    if dim == "level":
        return _LEVEL_ITEMS[sub_idx % len(_LEVEL_ITEMS)]
    if dim == "energy":
        return _ENERGY_ITEMS[sub_idx % len(_ENERGY_ITEMS)]
    if dim == "price":
        return _PRICE_BANDS[sub_idx % len(_PRICE_BANDS)]
    return _BRANDS[sub_idx % len(_BRANDS)]


def pick_rank(week_idx, month="202609", count=10):
    """按周维度拉一条榜单，返回 (维度标签, 榜单行 list)。"""
    dim = dimension_for(week_idx)
    item = _item_for(dim, week_idx)
    energy = item if dim == "energy" else "all"
    level = item if dim == "level" else ""
    data = fetch(month, count, energy=energy, level=level)
    rows = extract(data)
    item_cn = ITEM_CN.get(item, item)
    label = "%s·%s" % (DIM_CN[dim], item_cn)
    return label, rows


def check_timeliness(month, today=None):
    """时效校验（铁律 33）：当月不发上上月；当月 15 号后才可发上月榜。

    month 为 '500'/'1000' 累计口径时不做单月时效限制。返回 (ok, 原因)。
    """
    if month in ("500", "1000"):
        return True, ""
    import datetime
    today = today or datetime.date.today()
    y, m = int(month[:4]), int(month[4:6])
    # 简化口径：目标月份早于上上月即过期；当月 15 号前不发上月榜
    if (today.year, today.month) > (y, m + 1):
        return False, "榜单月份 %s 已早于上上月" % month
    if m == today.month - 1 and today.day < 15:
        return False, "当月 15 号前不发上月榜"
    return True, ""
