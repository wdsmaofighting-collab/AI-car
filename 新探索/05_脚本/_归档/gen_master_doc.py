# -*- coding: utf-8 -*-
"""生成车型配置总表索引文档"""
import csv
import os
import re
from collections import defaultdict

BASE = r"D:\work\副业\ai_-car\新探索"
MASTER = os.path.join(BASE, "02_参数库", "车型配置总表.csv")
MAP = os.path.join(BASE, "02_参数库", "原始", "ah_id_map.csv")
DOC = os.path.join(BASE, "06_文档", "车型配置总表_索引.md")

# 对比时最常用字段
KEY_FIELDS = [
    ("价格", ["厂商指导价(元)", "经销商报价", "上市时间"]),
    ("车身", ["长*宽*高(mm)", "轴距(mm)", "车身结构", "整备质量(kg)", "后备厢容积(L)"]),
    ("动力", ["发动机", "排量(mL)", "最大马力(Ps)", "最大功率(kW)", "最大扭矩(N·m)",
              "电动机总功率(kW)", "电动机总扭矩(N·m)", "变速箱"]),
    ("能耗续航", ["WLTC综合油耗(L/100km)", "CLTC纯电续航里程(km)", "电池容量(kWh)",
                 "快充时间(h)", "慢充时间(h)"]),
    ("性能", ["官方0-100km/h加速(s)", "最高车速(km/h)", "驱动方式"]),
    ("安全", ["主/副驾驶座安全气囊", "前/后排侧气囊", "前/后排头部气囊(气帘)",
              "胎压监测", "主动刹车/主动安全系统", "车道偏离预警"]),
    ("辅助驾驶", ["前/后驻车雷达", "驾驶辅助影像", "巡航系统", "自动泊车入位",
                 "倒车车侧预警"]),
    ("座舱", ["中控屏幕尺寸", "座椅材质", "座椅布局", "第二排座椅调节", "空调控制方式"]),
]


def price_of(s):
    m = re.search(r"([\d.]+)万", s or "")
    return float(m.group(1)) if m else None


def main():
    rows = list(csv.DictReader(open(MASTER, encoding="utf-8-sig", newline="")))
    mp = {r["display_name"]: r for r in
          csv.DictReader(open(MAP, encoding="utf-8-sig", newline=""))}

    cars = defaultdict(list)
    for r in rows:
        cars[r["car"]].append(r)

    brands = defaultdict(set)
    for car, rs in cars.items():
        brands[mp.get(car, {}).get("brand", "未知")].add(car)

    total_trims = len(rows)
    ncol = len(rows[0].keys()) if rows else 0

    L = []
    L.append("# 车型配置总表（索引）\n")
    L.append("> 覆盖 %d 款车型、%d 个配置档位、%d 个字段，数据源为汽车之家参数页（逐档抓取）。\n"
             % (len(cars), total_trims, ncol))
    shared_cars = {r["car"] for r in rows if r.get("shared") == "Y"}
    if shared_cars:
        L.append("> `shared=Y` 标记的 %d 款与其他车型共用同一汽车之家车系页（如 领克09 与 领克09 EM-P），"
                 "数据相同，对比时需人工确认具体版本。\n" % len(shared_cars))
    L.append("## 1. 文件在哪\n")
    L.append("| 用途 | 文件 |\n|---|---|")
    L.append("| **全量数据（一档一行）** | `02_参数库\\车型配置总表.csv` |")
    L.append("| 车型索引（一款一行） | `02_参数库\\车型档位索引.csv` |")
    L.append("| 单车原始分档数据 | `02_参数库\\分档参数\\ah_trims_<ah_id>.csv / .json` |")
    L.append("| 懂车帝 ↔ 汽车之家 id 映射 | `02_参数库\\原始\\ah_id_map.csv` |")
    L.append("| 素材库主表 | `02_参数库\\车型素材库_合计.csv` |\n")

    L.append("## 2. 怎么取数\n")
    L.append("**Excel**：打开 `车型配置总表.csv`（UTF-8，可直接双击）。")
    L.append("按 `car` 列筛选车型、按 `year` 筛年款、按 `trim` 定位档位。\n")
    L.append("**命令行/Python**：\n")
    L.append("```python")
    L.append("import csv")
    L.append('rows = list(csv.DictReader(open(r"02_参数库\\车型配置总表.csv", encoding="utf-8-sig")))')
    L.append('car = [r for r in rows if r["car"] == "吉利豪越L"]          # 某车全部档位')
    L.append('one = [r for r in car if r["trim"] == "1.5TD DCT 欢乐 5座"] # 指定档位')
    L.append('print(one[0]["厂商指导价(元)"], one[0]["轴距(mm)"])')
    L.append("```\n")

    L.append("## 3. 对比常用字段（列名精确写法）\n")
    L.append("| 维度 | 字段名 |\n|---|---|")
    for k, fs in KEY_FIELDS:
        L.append("| %s | %s |" % (k, " · ".join("`%s`" % f for f in fs)))
    L.append("\n> 字段名以总表表头为准；某车型无该项时该列为空。空值≠0，也≠没有该配置。\n")

    L.append("## 4. 品牌分布\n")
    L.append("| 品牌 | 车型数 | 档位总数 |\n|---|---|---|")
    for b in sorted(brands, key=lambda x: -len(brands[x])):
        tr = sum(len(cars[c]) for c in brands[b])
        L.append("| %s | %d | %d |" % (b, len(brands[b]), tr))
    L.append("")

    L.append("## 5. 车型索引（96 款）\n")
    L.append("| # | 车型 | 品牌 | 汽车之家id | 档位 | 年款 | 指导价区间 | 素材图 |")
    L.append("|---|---|---|---|---|---|---|---|")
    for i, car in enumerate(sorted(cars, key=lambda c: (mp.get(c, {}).get("brand", "zz"), c)), 1):
        rs = cars[car]
        ps = [p for p in (price_of(r["price"]) for r in rs) if p]
        yrs = sorted({r["year"] for r in rs if r["year"]})
        info = mp.get(car, {})
        L.append("| %d | %s | %s | %s | %d | %s | %s | `%s` |" % (
            i, car, info.get("brand", ""), info.get("ah_id", ""), len(rs),
            " / ".join(yrs) or "-",
            ("%.2f–%.2f 万" % (min(ps), max(ps))) if ps else "-",
            info.get("file", "")))

    L.append("\n## 6. 数据完整性\n")
    L.append("- 96 款素材中 **95 款**已抓到 2025 款及以后的分档参数；合计 %d 个档位。" % len(cars))
    L.append("- **睿蓝7**：汽车之家该车系只有 2023/2024 款（已停售），无 2025+ 款，未入本表。")
    L.append("- `shared=Y` 的车型与其他车型共用同一车系页（如 领克09 / 领克09 EM-P、坦克300 / 坦克300 Hi4-T），")
    L.append("  数据来自同一个页面，对比涉及这些车时需人工确认版本是否对得上。")
    L.append("- 极少数车型入门档位在汽车之家尚未更新（如部分新车只有 2026 款），以页面实际为准。\n")

    L.append("## 7. 口径提醒\n")
    L.append("- 本表价格是**汽车之家指导价**，与懂车帝报价不同源，不可相减、不可混用。")
    L.append("- 年款以厂商年款为准（可能同时存在 2025/2026/2027 款）。")
    L.append("- 一档一行：同一车型不同配置是不同行，对比时必须先锁定到具体档位。")
    L.append("- 值为 `-` 表示该档位无此配置；为空表示页面未提供该项。\n")

    open(DOC, "w", encoding="utf-8").write("\n".join(L))
    print("已生成:", DOC)
    print("车型 %d 款，档位 %d 行，字段 %d 列" % (len(cars), total_trims, ncol))


if __name__ == "__main__":
    main()
