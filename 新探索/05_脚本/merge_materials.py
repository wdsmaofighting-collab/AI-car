# -*- coding: utf-8 -*-
"""把各批次素材元数据合并成一个总库，并补上细分级别（level_code / level_name）"""
import csv
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import level_lib as L

BASE = r"D:\work\副业\ai_-car\新探索"
PARAM = os.path.join(BASE, "02_参数库")
RAW = os.path.join(PARAM, "原始")
OUT = os.path.join(PARAM, "车型素材库_合计.csv")

# 1) 从榜单原始数据补细分级别
level_of = {}
for p in glob.glob(os.path.join(RAW, "*candidates_*.json")):
    try:
        data = json.load(open(p, encoding="utf-8"))
    except Exception:
        continue
    for v in data.get("matched", []):
        level_of[v["series_id"]] = v["outter_detail_type"]

# 2) 合并各批次 CSV
parts = [p for p in sorted(glob.glob(os.path.join(PARAM, "车型素材库*.csv")))
         if os.path.basename(p) != os.path.basename(OUT)]
rows, fields = [], None
for p in parts:
    with open(p, encoding="utf-8-sig", newline="") as f:
        r = csv.DictReader(f)
        if fields is None:
            fields = list(r.fieldnames)
        for row in r:
            rows.append(row)

AU = "https://www.autohome.com.cn"

# 汽车之家车系 id 登记表（无批量映射手段，只能逐款确认后手工登记）
AH_ID = {
    ("吉利汽车", "豪越L"): 6978,
    ("奇瑞", "瑞虎8"): 6547,       # 图为 2026 款 PRO 前脸
    ("五菱汽车", "缤果Pro"): 8585,
    ("奇瑞QQ", "QQ3 EV"): 8499,
}

if "level_code" not in fields:
    fields += ["level_code", "level_name"]
if "ah_id" not in fields:
    fields += ["ah_id"]

seen, uniq = set(), []
for row in rows:
    key = row.get("file")
    if key in seen:
        continue
    seen.add(key)
    sid = int(row["series_id"]) if str(row.get("series_id", "")).isdigit() else None
    code = level_of.get(sid)
    row["level_code"] = code if code is not None else ""
    row["level_name"] = L.level_name(code) if code is not None else ""
    row["ah_id"] = AH_ID.get((row.get("brand", ""), row.get("series", "")), "")
    uniq.append(row)

with open(OUT, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(uniq)

print("合并批次:", [os.path.basename(p) for p in parts])
print("总计 %d 行 -> %s" % (len(uniq), OUT))
print("字段:", ",".join(fields))

by_level = {}
for row in uniq:
    by_level[row["level_name"]] = by_level.get(row["level_name"], 0) + 1
print("级别分布:", "  ".join("%s%d" % (k, v) for k, v in sorted(by_level.items(), key=lambda x: -x[1])))
missing = [r["file"] for r in uniq if r["level_code"] == ""]
print("级别缺失:", len(missing), missing[:5])
