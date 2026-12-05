# -*- coding: utf-8 -*-
"""用已知标准答案校验总表"""
import csv
import os

BASE = r"D:\work\副业\ai_-car\新探索"
MASTER = os.path.join(BASE, "02_参数库", "车型配置总表.csv")
rows = list(csv.DictReader(open(MASTER, encoding="utf-8-sig", newline="")))

for car in ["五菱缤果Pro", "奇瑞QQ3 EV"]:
    print("\n== %s" % car)
    for r in rows:
        if r["car"] == car:
            print("  %-22s %-9s 续航%-6s 快充%-8s 气囊%s"
                  % (r["trim"][:22], r["price"],
                     r.get("CLTC纯电续航里程(km)") or r.get("WLTC纯电续航里程(km)"),
                     r.get("电池快充时间(小时)") or r.get("快充时间(h)") or "-",
                     r.get("主/副驾驶座安全气囊") or "-"))
