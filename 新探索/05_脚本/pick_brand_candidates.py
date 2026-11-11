# -*- coding: utf-8 -*-
"""从候选池挑比亚迪车系，生成 fetch_and_replate 用的 candidates JSON"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from level_lib import level_name  # noqa: E402

POOL = os.path.join(BASE, "02_参数库", "候选车系池_懂车帝740.json")
OUT = os.path.join(BASE, "02_参数库", "原始", "dcd_candidates_byd.json")
LIB = os.path.join(BASE, "02_参数库", "车型素材库_合计.csv")

import csv  # noqa: E402

with open(POOL, encoding="utf-8") as f:
    pool = json.load(f)

have = {(r["brand"].strip(), r["series"].strip()) for r in
        csv.DictReader(open(LIB, encoding="utf-8-sig"))}

TARGET = sys.argv[1] if len(sys.argv) > 1 else "比亚迪"
sel = [v for v in pool
       if (v.get("brand") or "") == TARGET
       and v.get("min_price") and v.get("max_price") and v.get("level") is not None
       and (v["brand"], v["series"]) not in have]

rows = []
for v in sel:
    rows.append({
        "brand": v["brand"], "series": v["series"], "series_id": v["series_id"],
        "min_price": v["min_price"], "max_price": v["max_price"],
        "levels": [level_name(int(v["level"]))],
        "energies": [], "count": v.get("count"),
        "image": v.get("image"), "outter_detail_type": v["level"],
    })

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8") as f:
    json.dump({"matched": rows}, f, ensure_ascii=False, indent=1)

print("品牌=%s 选出 %d 款 → %s" % (TARGET, len(rows), OUT))
for i, v in enumerate(rows, 1):
    print("%2d. %-16s %-10s %5.2f-%5.2f万" % (i, v["series"], v["levels"][0], v["min_price"], v["max_price"]))
