# -*- coding: utf-8 -*-
"""ah_id 匹配 v3：双端去品牌词 + 包含匹配"""

import csv
import json
import os

BASE = r"D:\work\副业\ai_-car\新探索"
RAW = os.path.join(BASE, "02_参数库", "原始")
CSV = os.path.join(BASE, "02_参数库", "车型素材库_合计.csv")
TREE = os.path.join(RAW, "ah_tree.json")
OUTMAP = os.path.join(RAW, "ah_id_map.csv")

BRAND_ALIAS = {
    "吉利汽车": ["吉利汽车", "吉利"],
    "吉利银河": ["吉利银河", "吉利"],
    "睿蓝汽车": ["睿蓝汽车", "睿蓝"],
    "五菱汽车": ["五菱汽车", "五菱"],
    "奇瑞风云": ["奇瑞风云", "奇瑞"],
    "捷途山海": ["捷途山海", "捷途"],
    "奇瑞QQ": ["奇瑞QQ", "奇瑞"],
    "哈弗": ["哈弗", "长城"],
    "魏牌": ["魏牌", "WEY", "长城"],
    "欧拉": ["欧拉", "长城"],
    "坦克": ["坦克", "长城"],
}
SUFFIX = ["phev", "ev", "emp", "cdm", "hi4t", "hi4", "plus", "燃油版", "纯电版", "增程", "suv", "新能源"]


def norm(s):
    n = (s or "").replace(" ", "").replace("-", "").replace("·", "").replace("_", "").lower()
    return n.replace("zeekr", "极氪")


def strip(s, brands):
    n = norm(s)
    for suf in SUFFIX:
        n = n.replace(suf, "")
    for b in brands:
        nb = norm(b)
        if nb:
            n = n.replace(nb, "")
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
    tb = BRAND_ALIAS.get(r["brand"], [r["brand"]])
    pool = [s for s in series_all
            if any(norm(s["brand"]) == norm(cb) for cb in tb)]
    if not pool:
        pool = series_all
    t_short = strip(r["series"], tb)
    t_full = norm(r["series"])
    t = t_full
    cands = []
    for s in pool:
        c = strip(s["name"], [s["brand"]])
        if not c or not t:
            continue
        if c and (c == t_short or c == t_full):   # 同品牌内精确相等，允许单字符（如 极氪X）
            cands.append((2, len(c), s))
        elif len(c) >= 2 and (c in t_full or c in t_short):
            cands.append((1, len(c), s))
        elif len(t_full) >= 2 and t_full in c:
            cands.append((1, len(t_full), s))
    if cands:
        want_nev = any(k in norm(r["series"]) for k in ["phev", "emp", "cdm", "新能源", "dm"])
        def nev(s):
            return 1 if (("新能源" in s["name"] or "插电" in s["name"]) == want_nev) else 0
        def bmatch(s):
            return 1 if norm(s["brand"]) == norm(r["brand"]) else 0
        cands.sort(key=lambda x: (-x[0], -bmatch(x[2]), -x[1], -nev(x[2]), -(x[2]["spec"] or 0)))
        best = cands[0][2]
        mapping.append({"file": r["file"], "display_name": r["display_name"],
                        "brand": r["brand"], "series": r["series"],
                        "ah_brand": best["brand"], "ah_series": best["name"],
                        "ah_id": best["sid"], "spec": best["spec"],
                        "hit": "equal" if cands[0][0] == 2 else "contain"})
    else:
        miss.append((r["display_name"], r["brand"], r["series"],
                     " / ".join(s["name"] for s in pool[:12])))
    if not cands and len(t) >= 2:
        # 全局兜底
        g = []
        for s in series_all:
            if strip(s["name"], [s["brand"]]) == t and t:
                g.append(s)
        if g:
            best = max(g, key=lambda x: x["spec"] or 0)
            mapping.append({"file": r["file"], "display_name": r["display_name"],
                            "brand": r["brand"], "series": r["series"],
                            "ah_brand": best["brand"], "ah_series": best["name"],
                            "ah_id": best["sid"], "spec": best["spec"], "hit": "global"})
            miss.pop()

with open(OUTMAP, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(mapping[0].keys()))
    w.writeheader()
    w.writerows(mapping)

print("匹配 %d / %d，未匹配 %d" % (len(mapping), len(rows), len(miss)))
print("\n非精确命中（需人工核对）:")
for m in mapping:
    if m["hit"] != "equal":
        print("   %-22s -> %-22s id=%-6s [%s]" % (m["series"], m["ah_series"], m["ah_id"], m["hit"]))
print("\n未匹配:")
for m in miss:
    print("   ", m)
print("\n映射表:", OUTMAP)
