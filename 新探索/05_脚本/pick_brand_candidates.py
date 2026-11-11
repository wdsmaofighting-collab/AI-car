# -*- coding: utf-8 -*-
"""从候选池挑指定品牌的车系，生成 fetch_and_replate 用的 candidates JSON

用法：
  python pick_brand_candidates.py 红旗                 # 单品牌
  python pick_brand_candidates.py 红旗,长安,蔚来        # 多品牌合并
  python pick_brand_candidates.py --brands            # 先看池里有哪 些品牌及车系数
"""
import csv
import json
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from level_lib import level_name  # noqa: E402

POOL = os.path.join(BASE, "02_参数库", "候选车系池_懂车帝740.json")
LIB = os.path.join(BASE, "02_参数库", "车型素材库_合计.csv")

with open(POOL, encoding="utf-8") as f:
    pool = json.load(f)

if len(sys.argv) > 1 and sys.argv[1] == "--brands":
    cnt = Counter((v.get("brand") or "").strip() for v in pool)
    have = {(r["brand"].strip(), r["series"].strip()) for r in
            csv.DictReader(open(LIB, encoding="utf-8-sig"))}
    done = Counter(b for b, s in have)
    print("%-14s %6s %8s" % ("品牌", "池内", "已有"))
    for b, c in cnt.most_common():
        print("%-14s %6d %8d" % (b, c, done.get(b, 0)))
    sys.exit(0)

TARGETS = [t.strip() for t in (sys.argv[1] if len(sys.argv) > 1 else "比亚迪").split(",") if t.strip()]
TAG = sys.argv[2] if len(sys.argv) > 2 else TARGETS[0]
OUT = os.path.join(BASE, "02_参数库", "原始", "dcd_candidates_%s.json" % TAG)

have = {(r["brand"].strip(), r["series"].strip()) for r in
        csv.DictReader(open(LIB, encoding="utf-8-sig"))}

sel = [v for v in pool
       if (v.get("brand") or "").strip() in TARGETS
       and v.get("min_price") and v.get("max_price") and v.get("level") is not None
       and (v["brand"].strip(), v["series"].strip()) not in have]

rows = []
for v in sel:
    rows.append({
        "brand": v["brand"].strip(), "series": v["series"].strip(), "series_id": v["series_id"],
        "min_price": v["min_price"], "max_price": v["max_price"],
        "levels": [level_name(int(v["level"]))],
        "energies": [], "count": v.get("count"),
        "image": v.get("image"), "outter_detail_type": v["level"],
    })

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8") as f:
    json.dump({"matched": rows}, f, ensure_ascii=False, indent=1)

print("品牌=%s 选出 %d 款 → %s" % (",".join(TARGETS), len(rows), OUT))
for i, v in enumerate(rows, 1):
    print("%2d. %-16s %-10s %5.2f-%5.2f万" % (i, v["series"], v["levels"][0], v["min_price"], v["max_price"]))
