# -*- coding: utf-8 -*-
"""按「同级别 + 价格带」自动生成车型对比方案，输出 CSV 供后续做视频选题

用法：python build_pairs.py [--top 10] [--max-pairs 60]
"""
import argparse
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import level_lib as L

BASE = r"D:\work\副业\ai_-car\新探索"
RAW = os.path.join(BASE, "02_参数库", "原始")
SRC_JSONS = ["brand_candidates_吉利_202609.json",
             "brand_candidates_奇瑞系_202609.json",
             "brand_candidates_吉利长城组_202609.json"]
OUT_CSV = os.path.join(BASE, "03_对比方案", "对比配对方案.csv")

ap = argparse.ArgumentParser()
ap.add_argument("--top", type=int, default=10, help="每个级别取销量前 N 款进入配对池")
ap.add_argument("--max-pairs", type=int, default=60)
args = ap.parse_args()

cars = {}
for name in SRC_JSONS:
    p = os.path.join(RAW, name)
    if not os.path.exists(p):
        continue
    for v in json.load(open(p, encoding="utf-8"))["matched"]:
        cars[v["series_id"]] = v
print("素材车系合计:", len(cars))

groups = {}
for v in cars.values():
    groups.setdefault(v["outter_detail_type"], []).append(v)

pairs = []
for lvl, items in groups.items():
    items.sort(key=lambda x: -x["count"])
    pool = items[:args.top]
    for i in range(len(pool)):
        for j in range(i + 1, len(pool)):
            a, b = pool[i], pool[j]
            if not L.can_pair(a, b):
                continue
            pairs.append({
                "level_code": lvl,
                "level": L.level_name(lvl),
                "car_a": L.display_name(a["brand"], a["series"]),
                "car_b": L.display_name(b["brand"], b["series"]),
                "brand_a": a["brand"], "brand_b": b["brand"],
                "series_a": a["series"], "series_b": b["series"],
                "sid_a": a["series_id"], "sid_b": b["series_id"],
                "price_a": "%.2f-%.2f" % (a["min_price"], a["max_price"]),
                "price_b": "%.2f-%.2f" % (b["min_price"], b["max_price"]),
                "sales_a": a["count"], "sales_b": b["count"],
                "score": L.pair_score(a, b),
            })

pairs.sort(key=lambda x: (-x["score"], x["level_code"]))
pairs = pairs[:args.max_pairs]

os.makedirs(os.path.dirname(OUT_CSV), exist_ok=True)
fields = ["level_code", "level", "car_a", "car_b", "brand_a", "brand_b", "series_a", "series_b",
          "sid_a", "sid_b", "price_a", "price_b", "sales_a", "sales_b", "score"]
with open(OUT_CSV, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(pairs)

print("生成配对方案:", len(pairs), "条 ->", OUT_CSV)
print()
cur = None
for p in pairs:
    if p["level"] != cur:
        cur = p["level"]
        print("【%s】" % cur)
    print("  %-16s vs %-16s  价差%s  %s/%s辆  分%.2f" % (
        p["car_a"], p["car_b"],
        "%.1f万" % abs(float(p["price_a"].split("-")[0]) - float(p["price_b"].split("-")[0])),
        p["sales_a"], p["sales_b"], p["score"]))
