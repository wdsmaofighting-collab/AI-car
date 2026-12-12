import csv, json, os
p = r"D:\work\副业\ai_-car\新探索\02_参数库\排期台账_2026-12-14至12-20.csv"
rows = list(csv.DictReader(open(p, encoding="utf-8-sig")))
print("行数", len(rows), "字段数", len(rows[0].keys()))
print("字段:", " | ".join(rows[0].keys()))
for r in rows[:3]:
    for k in ("日期","时点","形态","标题","短标题","配音","描述","视频文件名","成图","车A","车B","车C","高端","BGM"):
        print("  %s=%r" % (k, (r.get(k) or "")[:70]))
    print("  ----")
