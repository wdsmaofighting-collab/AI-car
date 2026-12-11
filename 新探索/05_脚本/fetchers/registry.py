# -*- coding: utf-8 -*-
"""数据源清单：每个形态要什么数据、从哪来、能不能自动、多久过期。

mode 四类：
    auto    有适配器，脚本自己抓（目前 A1 召回、B5 双积分）
    inbox   网站反爬/登录/SPA，人工把原始文件丢进 inbox/<sub>/，同一适配器解析
    static  一年才变一次，手工维护清单文件
    derive  从别的台账派生，不需要单独采集

every_days 是"过期阈值"：超过这么多天没更新，刷新台账时就标红提醒。
"""

# 台账/清单根目录相对 02_参数库
LEDGER_DIR = "台账"
LIST_DIR = "形态清单"

SOURCES = [
    # ---------------- A 类 ----------------
    {
        "id": "samr_recall", "form": "A1", "form_name": "召回避坑榜",
        "name": "市场监管总局召回公告",
        "ledger": "台账_召回.csv", "list": "recall_rank_清单.csv",
        "mode": "auto", "adapter": "samr_recall", "inbox": "recall",
        "every_days": 14,
        "url": "https://www.samr.gov.cn/zw/zh/",
        "how": "正文页可直接 GET。列表页是异步接口且现返回 500，"
               "所以把正文链接写进 inbox/recall/urls.txt，或把另存的 .html 丢进 inbox/recall/。",
    },
    {
        "id": "energy_params", "form": "A2", "form_name": "能耗对比",
        "name": "车型电耗/油耗参数",
        "ledger": "", "list": "energy_compare_清单.csv",
        "mode": "static", "adapter": "", "inbox": "energy",
        "every_days": 120,
        "url": "https://www.miit.gov.cn/",
        "how": "工信部《道路机动车辆生产企业及产品公告》附能耗，新车上市才变。"
               "取值口径：CLTC 电耗 kWh/100km，油价/电价按当期。",
    },
    # ---------------- B 类 ----------------
    {
        "id": "brand_sales", "form": "B1", "form_name": "品牌总量榜",
        "name": "品牌月销量（零售）",
        "ledger": "台账_品牌销量.csv", "list": "brand_sales_清单.csv",
        "mode": "inbox", "adapter": "", "inbox": "sales",
        "every_days": 35,
        "url": "https://www.dongchedi.com/sales",
        "how": "懂车帝销量页是 SPA，requests 拿不到表。月初导出 CSV 丢进 inbox/sales/。"
               "乘联分会 cpcaauto.com 直接 403，也别试。",
    },
    {
        "id": "segment_sales", "form": "B2", "form_name": "细分格局",
        "name": "细分市场车系销量",
        "ledger": "", "list": "segment_rank_清单.csv",
        "mode": "inbox", "adapter": "", "inbox": "sales",
        "every_days": 35,
        "url": "https://www.dongchedi.com/sales",
        "how": "同 B1，一次导出的 CSV 里带级别/价位维度，可直接切三个细分。",
    },
    {
        "id": "export_brand", "form": "B3", "form_name": "出口品牌榜",
        "name": "整车出口分企业",
        "ledger": "台账_出口品牌.csv", "list": "export_brand_rank_清单.csv",
        "mode": "inbox", "adapter": "", "inbox": "export_brand",
        "every_days": 35,
        "url": "http://www.caam.org.cn/",
        "how": "中汽协月度《汽车整车出口情况》表，人工存 CSV/Excel 丢 inbox/export_brand/。"
               "份额一律按「占榜内」自算，不用第三方给的份额。",
    },
    {
        "id": "group_map", "form": "B4", "form_name": "集团对拍/拆解",
        "name": "集团-品牌-车系映射",
        "ledger": "", "list": "group_compare_清单.csv",
        "mode": "derive", "adapter": "", "inbox": "",
        "every_days": 60,
        "url": "",
        "how": "由 品牌销量台账 + 集团映射表.csv + 车型素材库 派生，不单独采集。"
               "新车上市时补 集团映射表.csv 一行即可。",
    },
    {
        "id": "credit_pdf", "form": "B5", "form_name": "双积分榜",
        "name": "乘用车企业双积分核算",
        "ledger": "台账_双积分_2025年度.csv", "list": "credit_compare_清单.csv",
        "mode": "auto", "adapter": "credit_pdf", "inbox": "credit",
        "every_days": 400,
        "url": "https://www.miit.gov.cn/",
        "how": "工信部年度公告附 PDF。把 PDF 丢进 inbox/credit/ 跑一次即入库（pdfplumber 解析）。",
    },
    {
        "id": "used_value", "form": "B6", "form_name": "保值率榜",
        "name": "三年保值率",
        "ledger": "台账_保值率.csv", "list": "used_value_清单.csv",
        "mode": "inbox", "adapter": "", "inbox": "used_value",
        "every_days": 60,
        "url": "https://www.cada.cn/",
        "how": "中国汽车流通协会月度保值率报告，无公开接口。人工誊成 CSV 丢 inbox/used_value/。",
    },
    # ---------------- C 类 ----------------
    {
        "id": "industry_brief", "form": "C1", "form_name": "行业快讯",
        "name": "行业六条快讯",
        "ledger": "", "list": "industry_brief_清单.csv",
        "mode": "static", "adapter": "", "inbox": "brief",
        "every_days": 7,
        "url": "https://www.caam.org.cn/",
        "how": "每天/每周挑 6 条，来源限工信部、中汽协、央视网、乘联分会。"
               "不进台账，直接进清单，封面 logo 走素材库。",
    },
    # ---------------- D 类 ----------------
    {
        "id": "corp_revenue", "form": "D1", "form_name": "集团营收",
        "name": "集团营收与归母净利",
        "ledger": "台账_集团营收.csv", "list": "corp_revenue_清单.csv",
        "mode": "inbox", "adapter": "", "inbox": "revenue",
        "every_days": 100,
        "url": "http://www.cninfo.com.cn/",
        "how": "财报季从巨潮/交易所公告取营收、归母净利、同比。一个季度一次，人工填。",
    },
    {
        "id": "group_series", "form": "D2", "form_name": "月度走势",
        "name": "比亚迪月度批发/零售/出口",
        "ledger": "台账_月度序列.csv", "list": "group_series_清单.csv",
        "mode": "inbox", "adapter": "", "inbox": "monthly",
        "every_days": 35,
        "url": "https://www.byd.com/cn",
        "how": "比亚迪官网「产销快报」PDF 给批发与出口，零售另取。"
               "两个口径差 30%+，图上必须标口径。",
    },
    {
        "id": "region_export", "form": "D3", "form_name": "出口国别",
        "name": "分目的国出口量",
        "ledger": "台账_出口国别.csv", "list": "region_export_清单.csv",
        "mode": "inbox", "adapter": "", "inbox": "export_region",
        "every_days": 35,
        "url": "http://www.customs.gov.cn/",
        "how": "海关总署 / 中汽协分国别表，人工誊 CSV 丢 inbox/export_region/。",
    },
]

BY_ID = {s["id"]: s for s in SOURCES}
BY_FORM = {}
for _s in SOURCES:
    BY_FORM.setdefault(_s["form"], []).append(_s)


def auto_sources():
    return [s for s in SOURCES if s["mode"] == "auto" and s["adapter"]]


def inbox_sources():
    return [s for s in SOURCES if s["mode"] == "inbox"]