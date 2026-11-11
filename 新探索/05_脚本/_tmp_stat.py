# -*- coding: utf-8 -*-
"""统计总表基数，用于更新产能文档"""
import csv
from collections import Counter

P = r"D:\work\副业\ai_-car\新探索\02_参数库\车型配置总表.csv"
r = list(csv.DictReader(open(P, encoding="utf-8-sig", newline="")))

cars = {}
for x in r:
    cars.setdefault(x["car"], x)

print("车系 %d / 档位 %d" % (len(cars), len(r)))
print("能源(档):", dict(Counter(x.get("能源类型", "") for x in r).most_common()))
print("\n级别分布(车系):")
for k, v in sorted(Counter(x["level"] for x in cars.values()).items(), key=lambda i: -i[1]):
    print("  %-12s %d" % (k, v))
print("\n品牌分布:")
for k, v in sorted(Counter(x["brand"] for x in cars.values()).items(), key=lambda i: -i[1]):
    print("  %-12s %d" % (k, v))
