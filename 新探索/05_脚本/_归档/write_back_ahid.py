# -*- coding: utf-8 -*-
"""把 ah_id 映射回写到素材库主表"""
import csv
import os

BASE = r"D:\work\副业\ai_-car\新探索"
CSV = os.path.join(BASE, "02_参数库", "车型素材库_合计.csv")
MAP = os.path.join(BASE, "02_参数库", "原始", "ah_id_map.csv")

m = {r["display_name"]: r for r in csv.DictReader(open(MAP, encoding="utf-8-sig", newline=""))}
rows = list(csv.DictReader(open(CSV, encoding="utf-8-sig", newline="")))
hit = 0
for r in rows:
    info = m.get(r["display_name"])
    if info:
        r["ah_id"] = info["ah_id"]
        r["ah_series"] = info["ah_series"]
        hit += 1

fields = list(rows[0].keys())
with open(CSV, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(rows)
print("回写 ah_id %d / %d 行" % (hit, len(rows)))
