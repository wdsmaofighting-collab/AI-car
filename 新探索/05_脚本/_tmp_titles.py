import csv, re
p = r"D:\work\副业\ai_-car\新探索\02_参数库\排期台账_2026-12-14至12-20.csv"
rows = list(csv.DictReader(open(p, encoding="utf-8-sig")))
for r in rows:
    ti = r["标题"].strip(); sh = r["短标题"].strip()
    ti2 = ti.replace("级别·","").replace("级别","")
    print("%s %s | 标题%d:%s | 短标题%d:%s" % (r["日期"][5:], r["时点"], len(ti2), ti2, len(sh), sh))
