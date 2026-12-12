# -*- coding: utf-8 -*-
"""_kit.picks —— 12 个形态的取数，统一返回"渲染描述 rec"。

rec 结构：
    {标签, 标题, 副标, 版式, cols, rows, notes, 成图, meter, asset_kind, ...}
新增形态 = 写一个 pick 函数 + 注册一行，绘制层零改动。
一个 pick 返回 list 时出多张图（B4 两类）。
"""
import re

from . import source
from .ledger import load
from .text import tone, wan
from .theme import pick_car

BAND_ORDER = ["10万内", "10-15万", "15-20万", "20-30万", "30-50万", "50万以上"]
GREY = (168, 196, 186)


def _short_reason(s, n=26):
    head = re.split(r"[，,]", s or "")[0]
    return head if len(head) <= n else head[: n - 1] + "…"


CORP_ALIAS = [("北京奔驰", "北京奔驰"), ("小鹏", "小鹏汽车"), ("斯巴鲁", "斯巴鲁中国"),
              ("奇瑞", "奇瑞汽车"), ("吉利", "吉利汽车"), ("比亚迪", "比亚迪"),
              ("特斯拉", "特斯拉中国"), ("长安", "长安汽车"), ("长城", "长城汽车")]


def _corp_short(s):
    """企业名压到 13 字内：先按口语别名，再退化为去后缀 + 分段截断。"""
    s = (s or "").strip()
    for key, val in CORP_ALIAS:
        if key in s:
            return val
    s = re.sub(r"[（(]中国[）)]", "中国", s)
    s = re.sub(r"(股份有限公司|有限责任公司|有限公司|汽车销售|汽车工业)", "", s)
    parts = [p[:4] for p in re.split(r"[/、]", s) if p]
    return "/".join(parts)[:13]


def _name(form_id, suffix):
    return "%s_%s.png" % (form_id, suffix)


def _num(x):
    """把台账里的空串 / 字符串数字安全转成 float；转不了返回 None。"""
    if isinstance(x, (int, float)):
        return float(x)
    try:
        s = str(x).strip().replace(",", "").replace("%", "")
        return float(s) if s else None
    except (TypeError, ValueError):
        return None


def _foot(*extra):
    base = [(x, GREY) for x in extra]
    return base + [("数据经本地台账核算，转载注明来源", GREY)]


# ---------------- A1 召回 ----------------
def pick_recall(ctx=None):
    rows = load("台账_召回.csv",
                required=["公告日期", "企业", "品牌", "车型", "召回编号", "数量", "缺陷原因"],
                numeric=["数量"])
    rows.sort(key=lambda r: -(r["数量"] or 0))
    top = rows[:8]
    out = []
    for i, r in enumerate(top):
        out.append({
            "rank": i + 1,
            "title": "%s %s" % (r["品牌"], r["车型"]),
            "sub": [_short_reason(r["缺陷原因"], 24),
                    "修：" + _short_reason(r.get("召回措施") or "—", 20)],
            "asset_brand": r["品牌"],
            "vals": ["{:,.0f}".format(r["数量"]),
                     _corp_short(r["企业"]),
                     r["公告日期"][5:].replace("-", "/")],
        })
    cols = [{"w": 140, "label": "涉及车辆", "size": 27},
            {"w": 188, "label": "生产企业", "size": 17, "color": GREY},
            {"w": 84, "label": "公告日", "size": 16, "color": GREY}]
    return {
        "标签": "召回避坑榜", "标题": "谁在召回，为什么",
        "副标": "2026 年公告 · 按单次涉及台数排序",
        "版式": "rank", "cols": cols, "rows": out, "sub_size": 16,
        "notes": _foot("数据源：市场监管总局缺陷产品召回公告", "同一编号多车型合并计数；台数少不等于风险小，仅反映批次规模"),
        "成图": _name("recall_rank", "召回避坑榜"),
    }


# ---------------- B1 品牌销量 ----------------
def pick_brand_sales(ctx=None):
    rows = load("台账_品牌销量.csv", required=["品牌", "销量"], numeric=["销量", "环比%"])
    rows = [r for r in rows if r["销量"]]
    rows.sort(key=lambda r: -r["销量"])
    out = []
    for i, r in enumerate(rows[:10]):
        rate = r["环比%"]
        out.append({
            "rank": i + 1, "title": r["品牌"], "sub": None,
            "asset_brand": r["品牌"],
            "vals": [wan(r["销量"]), wan(r["上期销量"]),
                     ("%+.1f%%" % rate) if rate is not None else "—"],
            "vcolors": {2: tone(rate)},
            "meter_v": float(r["销量"]),
            "meter_prev_v": float(r["上期销量"] or 0),
        })
    return {
        "标签": "品牌总量榜", "标题": "11 月品牌销量榜", "副标": "第三方零售口径 · 对比 10 月",
        "版式": "rank", "名称列": "品牌", "meter": 0,
        "cols": [{"w": 132, "label": "11月销量", "size": 30},
                 {"w": 100, "label": "10月销量", "size": 22, "color": GREY},
                 {"w": 106, "label": "环比", "size": 21}],
        "rows": out,
        "notes": _foot("数据源：懂车帝公开销量接口 · 11 月与 10 月单月聚合",
                       "特斯拉等季度交付品牌环比波动大，属交付节奏而非需求突变"),
        "成图": _name("brand_sales", "品牌总量榜"),
    }


# ---------------- B2 细分格局 ----------------
def pick_segment(ctx=None):
    segs = source.segments(min_cars=5)[:3]
    out = []
    for i, (e, lv, bd, n, avg) in enumerate(segs):
        out.append({
            "rank": i + 1,
            "title": "%s %s" % (e, lv),
            "sub": "%s · 均价 %s · %d 款在售" % (bd, ("%.1f 万" % avg) if avg else "—", n),
            "vals": ["%d 款" % n],
            "tags": source.segment_cars(e, lv, bd),
        })
    return {
        "标签": "细分格局", "标题": "三个最挤的细分市场，都有谁",
        "副标": "能源 × 级别 × 价位 · 按在售车系数排序，格内列出车系名",
        "版式": "rank2", "rows": out,
        "notes": _foot("数据源：本地车型配置总表（3212 条配置 / 498 车系）按能源×级别×价位聚合",
                       "车系数＝在售车系数量，反映产品密度，不是销量"),
        "成图": _name("segment_rank", "细分格局"),
    }


# ---------------- B3 出口品牌 ----------------
def pick_export_brand(ctx=None):
    rows = load("台账_出口品牌.csv", required=["企业", "出口量"], numeric=["出口量", "份额%"])
    rows.sort(key=lambda r: -r["出口量"])
    total = sum(r["出口量"] for r in rows) or 1
    out = []
    for i, r in enumerate(rows[:10]):
        out.append({
            "rank": i + 1, "title": r["企业"], "sub": None,
            "asset_brand": r["企业"],
            "vals": ["{:,.0f}".format(r["出口量"]), "%.1f%%" % (r["出口量"] / total * 100)],
            "meter_v": float(r["出口量"]),
        })
    return {
        "标签": "出口榜", "标题": "10 月谁在出海", "副标": "生产厂商乘用车出口 · 整车含 KD",
        "版式": "rank", "名称列": "企业", "meter": 0,
        "cols": [{"w": 150, "label": "出口量", "size": 30},
                 {"w": 108, "label": "占榜内", "size": 22, "color": GREY}],
        "rows": out,
        "notes": _foot("数据源：乘联分会 2026 年 10 月生产厂商乘用车出口（整车 + KD 组装）",
                       "占榜内＝占这 10 家合计的比例；当月乘用车出口总量 92.8 万辆"),
        "成图": _name("export_brand", "出口榜"),
    }


# ---------------- B4 集团对比（两类） ----------------
def pick_group(ctx=None):
    tops = source.group_count()[:2]
    if len(tops) < 2:
        raise ValueError("集团样本不足")

    def blk(g, n, nb):
        return {"group": g, "total": n, "nbrand": nb,
                "brands": source.group_brands(g)[:4]}

    a = blk(*tops[0])
    b = blk(*tops[1])
    r1 = {
        "标签": "集团对拍", "标题": "两个集团，谁的品牌更能打",
        "副标": "%s vs %s · 品牌 logo 与在售车系数" % (a["group"], b["group"]),
        "版式": "gpair", "left": a, "right": b,
        "notes": _foot("数据源：本地车型配置总表 + 集团映射表聚合",
                       "只列车系数前 4 的品牌；车系数反映产品布局宽度，不是销量"),
        "成图": _name("group_compare", "集团对拍"),
    }
    g = a["group"]
    brands = source.group_brands(g)[:5]
    r2 = {
        "标签": "集团拆解", "标题": "%s 旗下都有什么车" % g,
        "副标": "每个品牌几款车、叫什么名字",
        "版式": "gtree", "集团": g, "品牌们": brands,
        "notes": _foot("数据源：本地车型配置总表 + 集团映射表聚合",
                       "车系名取自配置总表 car 字段，同名车系只算一款"),
        "成图": _name("group_compare", "集团拆解"),
    }
    return [r1, r2]


# ---------------- B5 双积分 ----------------
def _off_line_raw(actual, target):
    """实际油耗相对达标线的偏离比例；正数＝超标（要扣分），负数＝低于达标线。"""
    try:
        return (float(actual) - float(target)) / float(target)
    except (TypeError, ZeroDivisionError, ValueError):
        return 0.0


def _off_line(actual, target):
    d = _off_line_raw(actual, target)
    if not d:
        return "—"
    return ("超 %.0f%%" % (d * 100)) if d > 0 else ("低 %.0f%%" % (-d * 100))


def pick_credit(ctx=None):
    rows = load("台账_双积分_2025年度.csv",
                required=["企业名称", "产量", "油耗积分", "新能源积分", "可交易积分"],
                numeric=["产量", "新能源产量", "油耗积分", "新能源积分", "可交易积分",
                         "达标率", "油耗实际值", "油耗达标值"])
    rows = [r for r in rows if r["新能源积分"] is not None]
    pos = max(rows, key=lambda r: r["新能源积分"])
    neg = min(rows, key=lambda r: r["新能源积分"])

    def sg(v):
        v = v or 0
        return ("+%s" % wan(v)) if v > 0 else ("-%s" % wan(abs(v)) if v < 0 else "0")

    def blk(r, head, big_label):
        ev = r["新能源产量"] or 0
        share = (ev / r["产量"] * 100) if r["产量"] else 0
        return {
            "brand": r["企业名称"], "corp": _corp_short(r["企业名称"]),
            "head": head,
            "big": sg(r["新能源积分"]),
            "big_label": big_label,
            "big_color": (245, 197, 66) if (r["新能源积分"] or 0) > 0 else (232, 120, 110),
            "rows": [("油耗积分", sg(r["油耗积分"]),
                      "bad" if (r["油耗积分"] or 0) < 0 else False),
                     ("可交易积分", sg(r["可交易积分"]),
                      "bad" if (r["可交易积分"] or 0) < 0 else False),
                     ("年产量", "%.1f 万辆" % ((r["产量"] or 0) / 1e4), False),
                     ("其中新能源占比", "%.0f%%" % share, False),
                     ("油耗实测/达标", "%.2f / %.2f L" % (r["油耗实际值"] or 0, r["油耗达标值"] or 0), False),
                     ("离达标线", _off_line(r["油耗实际值"], r["油耗达标值"]),
                      "bad" if _off_line_raw(r["油耗实际值"], r["油耗达标值"]) > 0 else False)],
        }

    return {
        "标签": "积分榜", "标题": "谁攒的积分多，谁要花钱买分",
        "副标": "2025 年度 · 工信部核算 108 家车企",
        "版式": "credit",
        "tip": "卖新能源车能攒积分，燃油车油耗不达标会欠积分；欠了必须买分抵偿，这就是「双积分」",
        "footer": "攒下的分不会浪费——负积分企业要向正积分企业买分，一笔看不见的生意",
        "left": blk(pos, "攒积分最多", "新能源积分"),
        "right": blk(neg, "欠积分最多", "新能源积分"),
        "notes": _foot("数据源：工信部 2025 年度乘用车企业平均燃料消耗量与新能源积分核算公告",
                       "积分单位：分。新能源积分＝生产的新能源车折算分值，负分需外购抵偿"),
        "成图": _name("credit_compare", "积分榜"),
    }


# ---------------- B6 保值率 ----------------
def pick_used_value(ctx=None):
    rows = load("台账_保值率.csv", required=["车系", "保值率%"], numeric=["保值率%"])
    ev = [r for r in rows if r["口径"] == "纯电一年"]
    ev.sort(key=lambda r: -r["保值率%"])
    out = []
    for i, r in enumerate(ev[:10]):
        out.append({
            "rank": i + 1, "title": r["车系"], "sub": r["品牌"],
            "asset_brand": r["品牌"], "asset_model": r["车系"],
            "vals": ["%.2f%%" % r["保值率%"]],
            "meter_v": r["保值率%"],
        })
    return {
        "标签": "保值率", "标题": "纯电开一年，谁掉价最少",
        "副标": "2026 上半年 · 一年车龄保值率",
        "版式": "rank", "名称列": "车系", "meter": 0,
        "asset_kind": "car", "asset_w": 92,
        "cols": [{"w": 150, "label": "一年保值率", "size": 30}],
        "rows": out,
        "notes": _foot("数据源：中国汽车流通协会 + 精真估《2026 上半年中国汽车保值率研究报告》",
                       "新能源三年均值 44.8%、燃油 46.07%；纯电一年榜不含插混"),
        "成图": _name("used_value", "保值率"),
    }


# ---------------- C1 行业快讯 ----------------
BRIEFS = [
    ("出口", "10 月新能源乘用车出口 58.2 万辆", "同比 +144.7%，环比 +3.9%。比亚迪 16.5 万、奇瑞 8.4 万、吉利 8.0 万居前三，三家合计超当月新能源出口总量一半，出口向头部自主集中。", (245, 197, 66), "比亚迪"),
    ("格局", "出口已占厂商销量 35%", "10 月乘用车出口 92.8 万辆，同比 +68.5%，占厂商销量 35%，去年同期仅 19%。自主品牌当月出口 81 万辆、同比 +77%，出海从增量变成主盘。", (110, 200, 160), "奇瑞汽车"),
    ("销量", "比亚迪 11 月批发 50.0 万辆", "集团公告批发口径，创年内新高，环比 +1.7%；其中出口 17.3 万辆，纯电 32.3 万辆、插混 17.1 万辆。1-11 月累计 412.2 万辆，同比 -1.4%。", (245, 197, 66), "比亚迪"),
    ("积分", "2025 年度 108 家车企核算出炉", "行业油耗正积分 5355 万分、负积分 941 万分；新能源正积分 2194 万分、负积分 160 万分。比亚迪一家贡献 1080 万分油耗积分。", (176, 184, 196), "比亚迪"),
    ("保值率", "纯电一年保值率问界 M9 居首", "80.41%，理想 MEGA 80.04%、ZEEKR 009 78.92% 紧随。新能源三年均值仅 44.8%，仍低于燃油车的 46.07%，纯电掉价更快。", (232, 140, 66), "AITO问界"),
    ("财务", "吉利是唯一营收净利双增车企", "前三季度营收 2725.6 亿 +13.0%、归母净利 139.3 亿 +6.7%。同期比亚迪营收 5663 亿但净利 -4.2%，长安净利仅 0.59 亿、同比 -98.1%。", (110, 200, 160), "吉利汽车"),
]


def pick_brief(ctx=None):
    return {
        "标签": "行业快讯", "标题": "这周车市发生了什么", "副标": "数据口径均取官方或协会发布",
        "版式": "brief",
        "rows": [{"tag": a, "title": b, "body": c, "color": d, "brand": e}
                 for a, b, c, d, e in BRIEFS],
        "notes": _foot("数据源：乘联分会 / 工信部 / 流通协会 / 上市公司公告"),
        "成图": _name("industry_brief", "行业快讯"),
    }


# ---------------- D1 集团营收 ----------------
def pick_corp_revenue(ctx=None):
    rows = load("台账_集团营收.csv",
                required=["集团", "营收亿元"], numeric=["营收亿元", "归母净利亿元", "净利同比%"])
    rows = [r for r in rows if r["营收亿元"]]
    rows.sort(key=lambda r: -r["营收亿元"])
    out = []
    for r in rows:
        p, y = r["归母净利亿元"], r["净利同比%"]
        rv = _num(r.get("营收同比%"))
        out.append({
            "name": r["集团"], "value": r["营收亿元"], "brand": r["集团"],
            "sub": "净利率 %.1f%%" % (p / r["营收亿元"] * 100) if p is not None else "",
            "color": (245, 197, 66) if (p or 0) > 0 else (232, 120, 110),
            "vals": [("%+.1f" % p) if p is not None else "—",
                     ("%+.0f%%" % y) if y is not None else ("转亏" if (p or 0) < 0 else "—"),
                     ("%+.0f%%" % rv) if rv is not None else "—"],
            "vcolors": {0: (110, 200, 160) if (p or 0) > 0 else (232, 120, 110),
                        1: (110, 200, 160) if (y or 0) > 0 else (232, 120, 110),
                        2: (110, 200, 160) if (rv or 0) > 0 else (232, 120, 110)},
        })
    return {
        "标签": "集团营收", "标题": "前三季度谁赚得多、谁在亏",
        "副标": "2026 三季报 · 营收亿元 / 归母净利亿元",
        "版式": "bar", "asset": "logo", "max_bar": 250,
        "val_fmt": ["{:,.0f}"], "名称列": "集团", "营收列名": "营收（亿元）",
        "cols": [{"w": 104, "label": "净利", "size": 21},
                 {"w": 104, "label": "净利同比", "size": 17},
                 {"w": 104, "label": "营收同比", "size": 17}],
        "rows": out,
        "notes": _foot("数据源：各集团 2026 年三季报 / 中国经济网汇总",
                       "营收为营业总收入（含合资与出口），净利为归母净利润；单位：亿元"),
        "成图": _name("corp_revenue", "集团营收"),
    }


# ---------------- D2 月度序列 ----------------
def pick_group_series(ctx=None):
    rows = load("台账_月度序列.csv", required=["月份", "批发", "出口"], numeric=["批发", "零售", "出口"])
    rows.sort(key=lambda r: r["月份"])
    xs = ["%d月" % int(r["月份"].split("-")[1]) for r in rows]
    series = [("批发（乘用车）", [r["批发"] or 0 for r in rows], (245, 197, 66)),
              ("国内零售", [r["零售"] or 0 for r in rows], (110, 200, 160)),
              ("其中出口", [r["出口"] or 0 for r in rows], (130, 170, 235))]
    return {
        "标签": "月度走势", "标题": "比亚迪今年每月卖了多少车",
        "副标": "批发为主口径 · 零售仅看趋势 · 单位：辆",
        "版式": "series", "xs": xs, "series": series,
        "brand": "比亚迪", "head": "",
        "rows": rows,
        "notes": _foot("数据源：比亚迪产销快报（批发/出口）+ 第三方零售口径（零售列）",
                       "月度批发为乘用车口径，1-11 月合计约 346.7 万，与集团公告累计 412.2 万相差为商用车与海外基地",
                       "零售列与集团公告月度总量口径不同，只反映趋势，不代表国内交付总量",
                       "2 月受春节影响为全年低点；出口占比由年初 53% 回落至 11 月 35%"),
        "成图": _name("group_series", "月度走势"),
    }


# ---------------- D3 出口国别 ----------------
REGION_OF = {"俄罗斯": "欧洲", "巴西": "拉美", "英国": "欧洲", "比利时": "欧洲",
             "墨西哥": "北美", "澳大利亚": "大洋洲", "意大利": "欧洲",
             "菲律宾": "东南亚", "阿联酋": "中东", "泰国": "东南亚"}


def pick_region(ctx=None):
    rows = load("台账_出口国别.csv", required=["目的国", "出口量"], numeric=["出口量"])
    rows.sort(key=lambda r: -r["出口量"])
    total = sum(r["出口量"] for r in rows) or 1
    out = []
    for i, r in enumerate(rows):
        out.append({
            "rank": i + 1, "title": r["目的国"],
            "sub": REGION_OF.get(r["目的国"], "其他市场"),
            "asset_brand": r["目的国"],
            "vals": ["{:,.0f}".format(r["出口量"]), "%.1f%%" % (r["出口量"] / total * 100)],
            "meter_v": float(r["出口量"]),
        })
    return {
        "标签": "出口国别", "标题": "中国车都卖到哪去了",
        "副标": "2026 年 1-10 月 · 目的国 Top10",
        "版式": "rank", "名称列": "目的国", "meter": 0,
        "asset_kind": "flag", "asset_w": 86,
        "cols": [{"w": 150, "label": "出口量", "size": 30},
                 {"w": 108, "label": "占前十", "size": 22, "color": GREY}],
        "rows": out,
        "notes": _foot("数据源：乘联分会 2026 年 1-10 月中国汽车出口目的国统计",
                       "份额为占前十合计，不是占全部出口；俄罗斯、巴西连续两年居前二"),
        "成图": _name("region_export", "出口国别"),
    }


# ---------------- A2 能耗对比 ----------------
def _cost(kwh100, unit=0.6):
    if not kwh100:
        return None
    return kwh100 * unit


def _self_ok(c, tol=0.15):
    """电耗×续航/100 应约等于电池容量；不自洽的行不上对比榜。"""
    if not (c["kwh100"] and c["ev_range"] and c["battery"]):
        return False
    est = c["kwh100"] * c["ev_range"] / 100
    return abs(est - c["battery"]) / c["battery"] < tol


MAX_PRICE_GAP = 1.0      # 同价位：指导价相差不超过 1 万
MIN_KWH_GAP = 0.8        # 电耗太接近就没有对比意义


def _pick_pair(pool):
    """在同级别、价差 ≤1 万的车里，挑电耗差距最大的一对。"""
    best = None
    for i in range(len(pool)):
        for j in range(i + 1, len(pool)):
            x, y = pool[i], pool[j]
            if x["level"] != y["level"]:
                continue
            gap_p = abs(y["price"] - x["price"])
            if gap_p > MAX_PRICE_GAP:
                continue
            gap_k = abs(y["kwh100"] - x["kwh100"])
            if gap_k < MIN_KWH_GAP:
                continue
            # 电耗差距越大越好，价差越小越好
            score = gap_k - gap_p * 0.6
            if best is None or score > best[0]:
                best = (score, x, y)
    return (best[1], best[2]) if best else None


def pick_energy(ctx=None):
    pool = [c for c in source.cars() if c["energy"] == "纯电" and c["price"] and _self_ok(c)]
    # 有真车图的优先：两张图都要能出车，画面才不空
    withimg = [c for c in pool if pick_car(c["brand"], (60, 40), c["car"]) is not None]
    pair = _pick_pair(withimg) or _pick_pair(pool)
    if pair:
        a, b = pair
    else:
        cand = [c for c in pool if c["level"] == "紧凑型SUV"] or pool
        cand.sort(key=lambda c: c["kwh100"])
        a, b = cand[0], cand[-1]
    if a["kwh100"] > b["kwh100"]:
        a, b = b, a
    gap_p = abs(b["price"] - a["price"])

    def blk(c, tag):
        cost = _cost(c["kwh100"])
        return {
            "car": c["car"], "brand": c["brand"], "model": c["car"], "tag": tag,
            "rows": [("指导价", "%.2f 万" % c["price"], False),
                     ("百公里电耗", "%.1f kWh" % c["kwh100"], True),
                     ("CLTC 续航", "%.0f km" % c["ev_range"], False),
                     ("电池容量", ("%.1f kWh" % c["battery"]) if c["battery"] else "—", False),
                     ("整车质量", ("%.0f kg" % c["weight"]) if c["weight"] else "—", False),
                     ("百公里电费", ("%.1f 元" % cost) if cost else "—", True),
                     ("每公里成本", ("%.3f 元" % (cost / 100)) if cost else "—", True)],
        }

    return {
        "标签": "能耗对比", "标题": "同价位纯电，谁更省电",
        "副标": "%s · 指导价差 %s · 电费按 0.6 元/kWh" % (
            a["level"], ("%d 元" % round(gap_p * 10000)) if gap_p < 0.1 else ("%.1f 万" % gap_p)),
        "版式": "epair", "img_h": 306,
        "left": blk(a, "本组最低电耗"), "right": blk(b, "本组最高电耗"),
        "rows": [], "notes": _foot(
            "数据源：本地车型配置总表 CLTC 电耗与续航字段",
            "电耗为电网侧口径、含充电损耗，故略高于「电池容量÷续航」折算值；实测通常再高 15%~25%",
            "已剔除电耗与电池不自洽的配置行"),
        "成图": _name("energy_compare", "能耗对比"),
    }


PICKS = {
    "recall_rank": pick_recall,
    "energy_compare": pick_energy,
    "segment_rank": pick_segment,
    "group_compare": pick_group,
    "brand_sales": pick_brand_sales,
    "export_brand": pick_export_brand,
    "credit_compare": pick_credit,
    "used_value": pick_used_value,
    "industry_brief": pick_brief,
    "corp_revenue": pick_corp_revenue,
    "group_series": pick_group_series,
    "region_export": pick_region,
}


def pick(form_id, ctx=None, used=None):
    """返回 (标签, [rec])；一个形态可出多张图时列表长度 > 1。"""
    fn = PICKS.get(form_id)
    if fn is None:
        raise KeyError("未注册的形态：%s" % form_id)
    rec = fn(ctx or {})
    if isinstance(rec, list):
        return rec[0]["标签"], rec
    return rec["标签"], [rec]