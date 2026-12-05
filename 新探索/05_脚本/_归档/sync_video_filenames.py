# -*- coding: utf-8 -*-
"""把台账「视频文件名」列同步成磁盘上真实存在的 8 秒成片名"""
import csv
import os
import glob
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import week_config as C  # noqa: E402  统一配置

P = C.SCHED
OUT = C.OUTDIR

rows = list(csv.DictReader(open(P, encoding="utf-8-sig")))
fields = list(rows[0].keys())
files = [os.path.basename(f) for f in glob.glob(os.path.join(OUT, "*_8s.mp4"))]
print("磁盘成片 %d 个" % len(files))

bad = 0
for r in rows:
    key = "%s_%s" % (r["日期"], r["时点"].replace(":", ""))
    cand = sorted(f for f in files if f.startswith(key))
    if len(cand) == 1:
        if r.get("视频文件名") != cand[0]:
            r["视频文件名"] = cand[0]
            print("  对齐 %s %s -> %s" % (r["日期"], r["时点"], cand[0]))
    else:
        bad += 1
        print("  !! %s %s 匹配到 %d 个：%s" % (r["日期"], r["时点"], len(cand), cand))

w = csv.DictWriter(open(P, "w", encoding="utf-8-sig", newline=""), fieldnames=fields)
w.writeheader()
w.writerows(rows)
print("台账已更新，异常 %d 条" % bad)
