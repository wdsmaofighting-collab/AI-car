# -*- coding: utf-8 -*-
"""_kit.catalog —— 17 个形态的唯一清单真源。

一个形态的全部"外部可见声明"集中在这一张表里：

    id / label / slot(topic|daily) / tier / layout
    data      该形态出图出片需要的本地数据文件（role + 路径 + 可选行数下限）
    online    "不落本地、每次直连"的数据源（说明用途，盘点时单列一行）
    modes     动效池；bgm  BGM 池
    hook      文案钩子在 voice.HOOKS 里的键

新增形态 = forms/ 下建一个子包（plugin.py）+ 这里加一条。
`tools/form_inventory.py` 靠它盘点文件是否齐、是否过期；
`tools/check_catalog.py` 靠它校验与 forms 注册表、voice/video_kit 是否对得上。
"""
import os

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))

LEDGER = os.path.join(BASE, "02_参数库", "台账")
LIST = os.path.join(BASE, "02_参数库", "形态清单")
PARAM = os.path.join(BASE, "02_参数库")

MASTER = os.path.join(PARAM, "车型配置总表.csv")
GROUPMAP = os.path.join(PARAM, "集团映射表.csv")
COMPARE_POOL = os.path.join(PARAM, "可对比车型池.csv")
CRASH = os.path.join(PARAM, "测评清单_中汽碰撞.csv")


def _ledger(name):
    return {"role": "台账", "path": os.path.join(LEDGER, name)}


def _list(name):
    return {"role": "清单", "path": os.path.join(LIST, name)}


def _param(name, path, role="参数库"):
    return {"role": role, "path": path, "name": name}


# --------------------------------------------------------------------------
# 17 条：12 专题 + 5 日更
# 每组都写了 every_days（过期阈值）和 mode（auto/inbox/static/derive/online）
# --------------------------------------------------------------------------
FORMS = [
    # ================= 专题 12 =================
    {
        "id": "industry_brief", "label": "行业快讯", "tier": "C1", "slot": "topic",
        "freq": "每周", "layout": "brief", "hook": "industry_brief",
        "modes": ("rise",), "bgm": ("wake",),
        "mode": "static", "every_days": 7,
        "data": [_list("industry_brief_清单.csv")],
        "note": "6 条快讯现挑现写，来源限工信部/中汽协/央视网/乘联分会。",
    },
    {
        "id": "energy_compare", "label": "能耗对比", "tier": "A2", "slot": "topic",
        "freq": "每月", "layout": "epair", "hook": "energy_compare",
        "modes": ("focus",), "bgm": ("breath",),
        "mode": "static", "every_days": 120,
        "data": [_list("energy_compare_清单.csv"), _param("车型配置总表", MASTER)],
        "note": "电耗/油耗取 CLTC，一年只变一次；新车上市补清单一行。",
    },
    {
        "id": "recall_rank", "label": "召回避坑榜", "tier": "A1", "slot": "topic",
        "freq": "每月", "layout": "bar", "hook": "recall_rank",
        "modes": ("wipe",), "bgm": ("气场",),
        "mode": "auto", "every_days": 14,
        "data": [_ledger("台账_召回.csv"), _list("recall_rank_清单.csv")],
        "note": "总局正文页可直连；列表页接口 500，链接走 inbox/recall/urls.txt。",
    },
    {
        "id": "segment_rank", "label": "细分格局", "tier": "B2", "slot": "topic",
        "freq": "每月", "layout": "gtree", "hook": "segment_rank",
        "modes": ("flush",), "bgm": ("超模T台秀",),
        "mode": "inbox", "every_days": 35,
        "data": [_list("segment_rank_清单.csv"), _param("车型配置总表", MASTER)],
        "note": "懂车帝销量导出带级别/价位维度，一次投递切三格。",
    },
    {
        "id": "group_compare", "label": "集团对拍", "tier": "B4", "slot": "topic",
        "freq": "每月", "layout": "credit", "hook": "group_compare",
        "modes": ("cascade", "wipe"), "bgm": ("唯我霸气", "雷军进行曲"),
        "mode": "derive", "every_days": 60,
        "data": [_list("group_compare_清单.csv"), _param("集团映射表", GROUPMAP),
                 _param("车型配置总表", MASTER)],
        "note": "由品牌销量台账 + 集团映射派生；一个形态出两张（对拍 + 拆解）。",
    },
    {
        "id": "brand_sales", "label": "品牌总量榜", "tier": "B1", "slot": "topic",
        "freq": "每月", "layout": "series", "hook": "brand_sales",
        "modes": ("cascade",), "bgm": ("anothersunrise",),
        "mode": "inbox", "every_days": 35,
        "data": [_ledger("台账_品牌销量.csv"), _list("brand_sales_清单.csv")],
        "note": "双条（上月/本月）+ 三列数值；集团级走公告批发，品牌车系级走零售。",
    },
    {
        "id": "export_brand", "label": "出口品牌榜", "tier": "B3", "slot": "topic",
        "freq": "每月", "layout": "bar", "hook": "export_brand",
        "modes": ("wipe",), "bgm": ("loyal",),
        "mode": "inbox", "every_days": 35,
        "data": [_ledger("台账_出口品牌.csv"), _list("export_brand_rank_清单.csv")],
        "note": "中汽协分企业表；份额一律按「占榜内」自算，不用第三方份额。",
    },
    {
        "id": "group_series", "label": "月度走势", "tier": "D2", "slot": "topic",
        "freq": "每月", "layout": "brief", "hook": "group_series",
        "modes": ("rise",), "bgm": ("无人扶我青云志",),
        "mode": "inbox", "every_days": 35,
        "data": [_ledger("台账_月度序列.csv"), _list("group_series_清单.csv")],
        "note": "比亚迪官网产销快报；批发/零售/出口三系列，图上必须标口径。",
    },
    {
        "id": "region_export", "label": "出口国别", "tier": "D3", "slot": "topic",
        "freq": "每月", "layout": "bar", "hook": "region_export",
        "modes": ("wipe",), "bgm": ("雷军进行曲",),
        "mode": "inbox", "every_days": 35,
        "data": [_ledger("台账_出口国别.csv"), _list("region_export_清单.csv")],
        "note": "海关/中汽协分国别表；国旗走素材库。",
    },
    {
        "id": "credit_compare", "label": "积分榜", "tier": "B5", "slot": "topic",
        "freq": "每年", "layout": "credit", "hook": "credit_compare",
        "modes": ("flush",), "bgm": ("enennn",),
        "mode": "auto", "every_days": 400,
        "data": [_ledger("台账_双积分_2025年度.csv"), _list("credit_compare_清单.csv")],
        "note": "工信部年度公告 PDF，pdfplumber 解析；一年一次。",
    },
    {
        "id": "used_value", "label": "保值率", "tier": "B6", "slot": "topic",
        "freq": "每季", "layout": "bar", "hook": "used_value",
        "modes": ("flush",), "bgm": ("烂漫威士忌时刻",),
        "mode": "inbox", "every_days": 60,
        "data": [_ledger("台账_保值率.csv"), _list("used_value_清单.csv")],
        "note": "流通协会报告誊成 CSV；三年保值率口径。",
    },
    {
        "id": "corp_revenue", "label": "集团营收", "tier": "D1", "slot": "topic",
        "freq": "每季", "layout": "credit", "hook": "corp_revenue",
        "modes": ("rise",), "bgm": ("myheartwillgoon",),
        "mode": "inbox", "every_days": 100,
        "data": [_ledger("台账_集团营收.csv"), _list("corp_revenue_清单.csv")],
        "note": "财报季从巨潮/交易所公告取营收、归母净利与同比。",
    },
    # ================= 日更 5 =================
    {
        "id": "compare", "label": "对比卡", "tier": "", "slot": "daily",
        "freq": "每天×2", "layout": "epair", "hook": "compare",
        "modes": ("cascade", "rise", "focus"),
        "bgm": ("唯我霸气", "超模T台秀", "breath", "loyal", "wake"),
        "mode": "derive", "every_days": 0,
        "data": [_param("可对比车型池", COMPARE_POOL), _param("车型配置总表", MASTER)],
        "note": "A/C/D/E/G 五种对比方式；同价位优先，价差 1 万内才算同价段。",
    },
    {
        "id": "single", "label": "单车速览", "tier": "", "slot": "daily",
        "freq": "每天×1", "layout": "epair", "hook": "single",
        "modes": ("focus", "wipe", "rise"),
        "bgm": ("breath", "wake", "anothersunrise", "myheartwillgoon"),
        "mode": "derive", "every_days": 0,
        "data": [_param("车型配置总表", MASTER)],
        "note": "单台车的价格锚 + 关键参数，靠总表直出，不需要额外采集。",
    },
    {
        "id": "rank", "label": "销量榜", "tier": "", "slot": "daily",
        "freq": "每天×1", "layout": "bar", "hook": "rank",
        "modes": ("wipe", "focus", "flush"),
        "bgm": ("气场", "wake", "loyal", "anothersunrise"),
        "mode": "online", "every_days": 7,
        "data": [],
        "online": {
            "name": "懂车帝 rank_data 接口",
            "url": "https://www.dongchedi.com/motor/pc/car/rank_data",
            "how": "免登录直连，能源/级别两维过滤；价位段无接口参数，已下线避免标题与数据不符。"
                   "周内只用一个维度，不混口径。",
        },
        "note": "唯一一个不落本地表的形态：每期现场拉，落 json 快照仅供回填。",
    },
    {
        "id": "review_rank", "label": "碰撞安全榜", "tier": "", "slot": "daily",
        "freq": "每天×1", "layout": "bar", "hook": "review_rank",
        "modes": ("wipe", "cascade", "flush"),
        "bgm": ("气场", "enennn", "myheartwillgoon", "唯我霸气"),
        "mode": "inbox", "every_days": 30,
        "data": [_param("中汽碰撞测评清单", CRASH, role="核验清单")],
        "note": "只取 status=已核验且 used 为空；在线 XHR 未实测通，先人工核验入库。",
    },
    {
        "id": "corp_rank", "label": "集团品牌榜", "tier": "", "slot": "daily",
        "freq": "每周", "layout": "gtree", "hook": "corp_rank",
        "modes": ("rise", "flush", "wipe"),
        "bgm": ("无人扶我青云志", "雷军进行曲", "烂漫威士忌时刻", "loyal"),
        "mode": "derive", "every_days": 60,
        "data": [_param("车型配置总表", MASTER), _param("集团映射表", GROUPMAP)],
        "note": "主指标＝在售车系数（去重车系），不是销量；新车上市补映射表一行。",
    },
]

BY_ID = {f["id"]: f for f in FORMS}


def get(form_id):
    return BY_ID.get(form_id)


def topic_ids():
    return [f["id"] for f in FORMS if f["slot"] == "topic"]


def daily_ids():
    return [f["id"] for f in FORMS if f["slot"] == "daily"]


def data_files(form_id):
    """该形态需要的本地文件列表（不含 online）。"""
    f = BY_ID.get(form_id) or {}
    return [d["path"] for d in f.get("data") or []]


def all_data_files():
    seen, out = set(), []
    for f in FORMS:
        for d in f.get("data") or []:
            if d["path"] not in seen:
                seen.add(d["path"])
                out.append(d)
    return out
