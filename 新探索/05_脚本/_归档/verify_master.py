# -*- coding: utf-8 -*-
"""交付前自检"""
import csv
import os
import re

BASE = r"D:\work\副业\ai_-car\新探索"
# 车图_原图 是可选备份（2026-11-13 已清理出仓库，可用 fetch_and_replate.py 随时重下），不存在就跳过
IMGS = [p for p in (os.path.join(BASE, "01_素材库", "车图"),
                    os.path.join(BASE, "01_素材库", "车图_原图")) if os.path.isdir(p)]
MASTER = os.path.join(BASE, "02_参数库", "车型配置总表.csv")
PAT = re.compile(r"^.+_\d{4}款_45\.png$")

if not IMGS:
    raise SystemExit("[FAIL] 01_素材库\\车图 目录不存在，无法自检")

for d in IMGS:
    fs = [f for f in os.listdir(d) if f.lower().endswith(".png")]
    bad = [f for f in fs if not PAT.match(f)]
    print("%-20s 共 %d 张，不符合「车型_年款_45」命名 %d 张 %s"
          % (os.path.basename(d), len(fs), len(bad), bad[:5]))

rows = list(csv.DictReader(open(MASTER, encoding="utf-8-sig", newline="")))
print("\n总表：%d 行，%d 列，%d 款车型" % (len(rows), len(rows[0]), len({r["car"] for r in rows})))
print("年款分布:", {y: sum(1 for r in rows if r["year"] == y) for y in sorted({r["year"] for r in rows})})

t = [r for r in rows if r["car"] == "吉利豪越L"]
print("\n抽样 吉利豪越L：%d 档" % len(t))
for r in t[:3]:
    print("  %s | 指导价 %s | 轴距 %s | 长宽高 %s | 座位 %s"
          % (r["trim"], r["厂商指导价(元)"], r.get("轴距(mm)"), r.get("长*宽*高(mm)"),
             r.get("座位数(个)") or r.get("座位数")))
n = sum(1 for r in rows if r["shared"] == "Y")
print("\n共用同一车系页的车型: %d 款" % len({r["car"] for r in rows if r["shared"] == "Y"}))
