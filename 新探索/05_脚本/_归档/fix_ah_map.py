# -*- coding: utf-8 -*-
"""人工修正映射：坦克700 Hi4-T -> 坦克700新能源(7504)"""
import csv
import os

BASE = r"D:\work\副业\ai_-car\新探索"
MAP = os.path.join(BASE, "02_参数库", "原始", "ah_id_map.csv")

FIX = {"坦克700 Hi4-T": ("7504", "坦克700新能源")}

rows = list(csv.DictReader(open(MAP, encoding="utf-8-sig", newline="")))
n = 0
for r in rows:
    if r["display_name"] in FIX:
        r["ah_id"], r["ah_series"] = FIX[r["display_name"]]
        r["spec"] = "8"
        r["hit"] = "manual"
        n += 1
with open(MAP, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
print("修正 %d 条" % n)
