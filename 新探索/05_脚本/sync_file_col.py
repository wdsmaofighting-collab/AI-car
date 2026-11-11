# -*- coding: utf-8 -*-
"""把车型素材库_合计.csv 里的新年款文件名回写到 ah_id_map.csv 的 file 列"""
import csv
import os

BASE = r"D:\work\副业\ai_-car\新探索"
TOTAL = os.path.join(BASE, "02_参数库", "车型素材库_合计.csv")
MAP = os.path.join(BASE, "02_参数库", "原始", "ah_id_map.csv")

new = {}
for r in csv.DictReader(open(TOTAL, encoding="utf-8-sig", newline="")):
    new[r["display_name"]] = r["file"]

rows = list(csv.DictReader(open(MAP, encoding="utf-8-sig", newline="")))
fields = list(rows[0].keys())
changed = 0
for r in rows:
    f = new.get(r["display_name"])
    if f and r["file"] != f:
        r["file"] = f
        changed += 1

with open(MAP, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(rows)

print("ah_id_map.csv 回写 %d 行，共 %d 行" % (changed, len(rows)))
print("抽样:", rows[0]["file"], "|", rows[-1]["file"])
missing = [k for k in new if k not in {r["display_name"] for r in rows}]
print("映射表里缺失的车型:", missing)
