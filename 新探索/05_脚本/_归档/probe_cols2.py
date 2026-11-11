# -*- coding: utf-8 -*-
import csv

MASTER = r"D:\work\副业\ai_-car\新探索\02_参数库\车型配置总表.csv"
rows = list(csv.DictReader(open(MASTER, encoding="utf-8-sig", newline="")))
cols = list(rows[0].keys())

for kw in ["变速箱", "挡位", "驱动", "排量", "马力", "后备厢", "中控屏幕尺寸", "整车质保",
           "WLTC综合油耗", "前悬架", "整备质量", "能源类型", "级别", "车身结构"]:
    hit = [c for c in cols if kw in c]
    print("[%s] -> %s" % (kw, hit[:6]))

print("\n=== 两款车实际取值 ===")
for car in ["吉利豪越L", "奇瑞瑞虎8PRO"]:
    ts = [r for r in rows if r["car"] == car]
    r = ts[0]
    print("\n" + car)
    for c in ["长*宽*高(mm)", "轴距(mm)", "座位数(个)", "排量(L)", "最大马力(Ps)", "变速箱类型",
              "挡位个数", "WLTC综合油耗(L/100km)", "后备厢容积(L)", "中控屏幕尺寸",
              "整车质保", "驱动方式", "前悬架类型", "整备质量(kg)"]:
        print("   %-22s %s" % (c, r.get(c, "<无此列>")))
