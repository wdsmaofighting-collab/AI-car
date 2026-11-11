# -*- coding: utf-8 -*-
import csv
import os

MASTER = r"D:\work\副业\ai_-car\新探索\02_参数库\车型配置总表.csv"
with open(MASTER, encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))
    cols = list(rows[0].keys())

print("总列数", len(cols))
kws = ["长", "轴距", "座位", "功率", "扭矩", "油耗", "续航", "快充", "气囊", "整备",
       "排量", "马力", "悬架", "轮胎", "天窗", "中控", "扬声器", "后备厢", "质保", "加速"]
for kw in kws:
    hit = [c for c in cols if kw in c]
    print("\n[%s] %d 列" % (kw, len(hit)))
    for c in hit[:8]:
        print("   ", c)

print("\n前 12 列:", cols[:12])
for car in ["吉利豪越L", "奇瑞瑞虎8PRO"]:
    t = [r for r in rows if r["car"] == car]
    print("\n%s: %d 档" % (car, len(t)))
    for r in t:
        print("   ", r["trim"], "|", r["price"], "|", r["file"], "|", r["shared"])
