# -*- coding: utf-8 -*-
"""销量榜选题与取数：懂车帝 rank_data 直连 + 维度周轮转 + 时效校验（铁律 70/33）。

数据源免登录直连；单期只用一种销量口径，不混排。
"""
import json
import os
import re
import urllib.request

UA = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/126.0 Safari/537.36",
    "Referer": "https://www.dongchedi.com/",
}
API = "https://www.dongchedi.com/motor/pc/car/rank_data"
ENERGY = {"all": None, "fuel": 0, "pure_ev": 1, "phev": 2, "erev": 3}
# outter_detail_type 的真值域是 0-5（轿车按尺寸五档+大型）、10-14（SUV 五档）、20-24（MPV 五档）
# 早期 mpv 只写了 20,21,22，漏掉 23/24，导致「MPV 榜」实际只有低端 MPV，
# 赛那、腾势D9、GL8、高山这些中大型全被排除（冠军只剩 1900 台的星光730）。
LEVEL = {"suv": "10,11,12,13,14", "jc": "0,1,2,3,4,5", "mpv": "20,21,22,23,24"}

# 接口仅支持能源 / 级别两类过滤（价位段、品牌无对应参数，已下线避免标题与数据不符）
# 一周一维度：周序号决定本周榜单维度，周内子项轮换，不跳维度（铁律 70）
DIMENSIONS = ["level", "energy"]

DIM_CN = {"level": "级别", "energy": "能源"}
ITEM_CN = {
    "suv": "SUV", "jc": "轿车", "mpv": "MPV",
    "pure_ev": "纯电", "phev": "插混", "erev": "增程", "fuel": "燃油",
    "all": "全部",
}

# 平台处罚过的车系，本期榜单不出现（与对比链路同一口径，归一化后匹配）
BANNED = {
    "零跑D19", "比亚迪大唐EV", "深蓝S09",
    "大众ID.ERA5S", "马自达EZ-6",
    "岚图追光S", "广汽传祺向往S9", "比亚迪海狮08DM",
}

# 本周 7 组榜单规格：(价位段标签, 能源, 起售价上限万)。低价段插混/增程供给不足，不排。
BANDS = [
    ("7万内", "pure_ev", 7),
    ("8万内", "fuel", 8),
    ("10万内", "pure_ev", 10),
    ("10万内", "phev", 10),
    ("12万内", "all", 12),
    ("15万内", "fuel", 15),
    ("25万内", "all", 25),
]


def _norm(s):
    """归一化：去空格/点号/横杠/括号，小写，便于跨写法匹配处罚车。"""
    return re.sub(r"[\s.\-·()（）]", "", str(s or "")).lower()


_BANNED_NORM = [(_norm(b), _norm(b)[2:] if len(_norm(b)) > 2 else _norm(b)) for b in BANNED]


def _is_banned(row):
    full = _norm((row.get("brand_name") or "") + (row.get("series_name") or ""))
    name = _norm(row.get("series_name"))
    for full_b, short_b in _BANNED_NORM:
        if full_b and (full_b == full or full_b in full):
            return True
        if short_b and short_b in name:
            return True
    return False

# 各维度下的子项轮换
_ITEMS = {"level": ["suv", "jc", "mpv"], "energy": ["pure_ev", "phev", "erev", "fuel"]}


def fetch(month, count, energy="all", level="", brand_id=None):
    """直连接口返回原始 JSON。month: 202609 单月 / 500 近半年 / 1000 近一年。

    brand_id 给定后按品牌过滤（品牌榜专用）。
    """
    params = ["month=%s" % month, "count=%d" % count, "rank_data_type=11"]
    if ENERGY.get(energy) is not None:
        params.append("new_energy_type=%d" % ENERGY[energy])
    if level:
        params.append("outter_detail_type=%s" % LEVEL[level])
    if brand_id:
        params.append("brand_id=%s" % brand_id)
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
    """一周一维度：按周序号返回本周榜单维度。"""
    return DIMENSIONS[week_idx % len(DIMENSIONS)]


def item_for(dim, sub_idx):
    """当前维度下按子项序号轮换。"""
    items = _ITEMS[dim]
    return items[sub_idx % len(items)]


_MOT = re.compile(
    r"^(.*?)\s*(?:EV|PHEV|DM-i|DM-p|DM|EM-i|EM-p|REEV|EREV|HEV|MHEV)\s*$", re.I)


def _base_name(name):
    """去掉尾部动力标识，取车系主名。剥完不足 2 字则保留原名。"""
    s = (name or "").strip()
    m = _MOT.match(s)
    b = (m.group(1) if m else s).strip()
    return b if len(b) >= 2 else s


def merge_mot(rows):
    """同车系不同动力合并计一款（卡面脚注那句口径必须真的生效）。

    只有一个动力版本的车系保留原车系名（避免把「海狮06EV」这类官方名改错），
    出现两个及以上时统一用主名，销量求和后按总量重排名次。
    """
    groups, order = {}, []
    for r in rows:
        base = _base_name(r.get("series_name"))
        key = ((r.get("brand_name") or "").strip(), base)
        if key not in groups:
            g = dict(r)
            g["_origin"] = r.get("series_name")
            g["_n"] = 1
            g["count"] = int(r.get("count") or 0)
            groups[key] = g
            order.append(key)
        else:
            g = groups[key]
            g["count"] += int(r.get("count") or 0)
            g["_n"] += 1
    out = []
    for k in order:
        g = groups[k]
        if g["_n"] == 1:
            g["series_name"] = g.pop("_origin")
        else:
            g["series_name"] = k[1]
            g.pop("_origin", None)
        g.pop("_n", None)
        out.append(g)
    out.sort(key=lambda x: -int(x.get("count") or 0))
    for i, r in enumerate(out, 1):
        r["rank"] = i
    return out


def pick_rank(week_idx, month="500", sub_idx=0, count=10):
    """按周维度 + 子项拉一条榜单，返回 (维度标签, 榜单行 list)。

    month: 202609 单月 / 500 近半年 / 1000 近一年；默认近半年，免单月时效与空榜。
    """
    dim = dimension_for(week_idx)
    item = item_for(dim, sub_idx)
    energy = item if dim == "energy" else "all"
    level = item if dim == "level" else ""
    # 多取 3 倍：合并同车系动力后条数会减少，否则级别榜会排不满 8 行
    data = fetch(month, count * 3, energy=energy, level=level)
    rows = merge_mot(extract(data))[:count]
    item_cn = ITEM_CN.get(item, item)
    label = "%s·%s" % (DIM_CN[dim], item_cn)
    return label, rows


def _start_price(row):
    """起售价（万）：优先 min_price，缺失时从 price 首段解析。"""
    mp = row.get("min_price")
    if isinstance(mp, (int, float)):
        return float(mp)
    m = re.search(r"([\d.]+)", str(row.get("price") or ""))
    return float(m.group(1)) if m else 999.0


def pick_band(band_idx, month="202610", count=5, used=None):
    """按 BANDS 规格取一条价位段×能源 Top5 榜单。

    返回 (label, rows, used_names)：rows 为归段、剔处罚车、周内去重后的前 count 台；
    used 为周内已上车系名称集合（传入后跳过已出现车系），used_names 为本榜新增车系。
    """
    seg, energy, cap = BANDS[band_idx % len(BANDS)]
    used = used or set()
    data = fetch(month, 30, energy=energy)
    rows = extract(data)
    picked, added = [], []
    for r in rows:
        if _is_banned(r):
            continue
        if _start_price(r) > cap:
            continue
        key = _norm(r.get("series_name"))
        if key in used:
            continue
        picked.append(r)
        added.append(r.get("series_name"))
        used.add(key)
        if len(picked) >= count:
            break
    label = "%s·%s" % (seg, ITEM_CN.get(energy, energy))
    return label, picked, added


# 品牌榜轮换清单：(品牌显示名, brand_id)。均为热门国产、10 月在售车型 ≥5 款。
BRANDS = [
    ("比亚迪", 16),
    ("吉利银河", 858),
    ("长安启源", 870),
    ("零跑汽车", 207),
    ("哈弗", 17),
    ("五菱汽车", 39),
    ("理想汽车", 202),
    ("小鹏汽车", 195),
    ("埃安", 242),
    ("深蓝汽车", 515),
]


def pick_brand(brand_idx, month="202610", count=5, used=None):
    """按品牌取该品牌旗下 10 月车型销量 Top5。

    返回 (label, rows, added_names)：rows 已剔处罚车、周内车系去重。
    """
    name, bid = BRANDS[brand_idx % len(BRANDS)]
    used = used or set()
    data = fetch(month, 50, energy="all", brand_id=bid)
    rows = extract(data)
    picked, added = [], []
    for r in rows:
        if _is_banned(r):
            continue
        key = _norm(r.get("series_name"))
        if key in used:
            continue
        picked.append(r)
        added.append(r.get("series_name"))
        used.add(key)
        if len(picked) >= count:
            break
    label = "%s品牌" % name
    return label, picked, added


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
