# -*- coding: utf-8 -*-
"""ah_id 匹配 v2：后缀归一化 + 相似度"""

import csv
import difflib
import json
import os

BASE = r"D:\work\副业\ai_-car\新探索"
RAW = os.path.join(BASE, "02_参数库", "原始")
CSV = os.path.join(BASE, "02_参数库", "车型素材库_合计.csv")
TREE = os.path.join(RAW, "ah_tree.json")
OUTMAP = os.path.join(RAW, "ah_id_map.csv")

BRAND_ALIAS = {
    "吉利汽车": ["吉利汽车", "吉利"],
    "吉利银河": ["吉利银河", "吉利汽车", "吉利"],
    "睿蓝汽车": ["睿蓝汽车", "睿蓝"],
    "五菱汽车": ["五菱汽车", "五菱"],
    "奇瑞风云": ["奇瑞风云", "奇瑞"],
    "捷途山海": ["捷途山海", "捷途"],
    "奇瑞QQ": ["奇瑞QQ", "奇瑞"],
}
SUFFIX = ["phev", "ev", "emp", "cdm", "dm", "hi4t", "hi4", "plus", "燃油版", "纯电版", "增程"]


def norm(s):
    return (s or "").replace(" ", "").replace("-", "").replace("·", "").lower()


def core(s):
    n = norm(s)
    for suf in SUFFIX:
        n = n.replace(suf, "")
    return n


d = json.load(open(TREE, encoding="utf-8"))
series_all = []
for g in d.get("result") or []:
    for b in g.get("branditems", []):
        for f in b.get("fctitems", []) or []:
            for s in f.get("seriesitems", []) or []:
                series_all.append({"brand": b["name"], "sid": s["id"], "name": s["name"],
                                   "spec": s.get("speccount")})

rows = list(csv.DictReader(open(CSV, encoding="utf-8-sig", newline="")))
mapping, miss = [], []
for r in rows:
    cands_brands = BRAND_ALIAS.get(r["brand"], [r["brand"]])
    pool = [s for s in series_all if any(norm(s["brand"]) == norm(cb) for cb in cands_brands)]
    if not pool:
        pool = series_all
    tgt = core(r["series"])
    best, score = None, 0.0
    for s in pool:
        sc = difflib.SequenceMatcher(None, tgt, core(s["name"]).replace(r["brand"], "")).ratio()
        # 车系名里可能含品牌，去重后比较
        sc2 = difflib.SequenceMatcher(None, tgt, core(s["name"]).replace(norm(r["brand"]), "")).ratio()
        sc = max(sc, sc2)
        if sc > score or (abs(sc - score) < 1e-9 and best and (s["spec"] or 0) > (best["spec"] or 0)):
            best, score = s, sc
    if best and score >= 0.75:
        mapping.append({"file": r["file"], "display_name": r["display_name"],
                        "brand": r["brand"], "series": r["series"],
                        "ah_brand": best["brand"], "ah_series": best["name"],
                        "ah_id": best["sid"], "spec": best["spec"], "sim": round(score, 2)})
    else:
        miss.append((r["display_name"], r["series"], best["name"] if best else "", round(score, 2)))

with open(OUTMAP, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(mapping[0].keys()))
    w.writeheader()
    w.writerows(mapping)

print("匹配 %d / %d，未匹配 %d" % (len(mapping), len(rows), len(miss)))
print("\n低置信（sim<0.95）:")
for m in mapping:
    if m["sim"] < 0.95:
        print("   %-24s -> %-24s (id=%s, sim=%s)" % (m["series"], m["ah_series"], m["ah_id"], m["sim"]))
print("\n未匹配:")
for m in miss:
    print("   ", m)
