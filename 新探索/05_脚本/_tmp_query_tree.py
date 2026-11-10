# -*- coding: utf-8 -*-
"""在品牌树里查关键词对应的车系"""
import json
import os
import sys

BASE = r"D:\work\副业\ai_-car\新探索"
TREE = os.path.join(BASE, "02_参数库", "原始", "ah_tree.json")

kws = sys.argv[1:] or ["坦克700"]
d = json.load(open(TREE, encoding="utf-8"))
for g in d.get("result") or []:
    for b in g.get("branditems", []):
        for f in b.get("fctitems", []) or []:
            for s in f.get("seriesitems", []) or []:
                if any(k in s["name"] for k in kws):
                    print("%-12s id=%-6s spec=%-4s state=%s" % (s["name"], s["id"],
                                                               s.get("speccount"), s.get("state")))
