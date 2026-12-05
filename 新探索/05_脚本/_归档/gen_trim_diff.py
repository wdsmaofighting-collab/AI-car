# -*- coding: utf-8 -*-
"""生成同一车型各配置档位的差异对照表（Markdown）"""
import csv
import json
import os

BASE = r"D:\work\副业\ai_-car\新探索"
SRC = os.path.join(BASE, "02_参数库", "分档参数", "ah_trims_6978.csv")
JSRC = os.path.join(BASE, "02_参数库", "分档参数", "ah_trims_6978.json")
OUT = os.path.join(BASE, "06_文档", "分档参数差异_吉利豪越L.md")

rows = list(csv.DictReader(open(SRC, encoding="utf-8-sig", newline="")))
meta = json.load(open(JSRC, encoding="utf-8"))
fields = meta["fields"]

META_COLS = {"full_name", "car", "year", "trim", "price"}
diff_fields, same_fields = [], []
for f in fields:
    vals = [r.get(f, "") for r in rows]
    if len(set(vals)) > 1:
        diff_fields.append(f)
    else:
        same_fields.append(f)

trims = [r["trim"] for r in rows]
lines = ["# %s —— 各配置档位参数对照" % meta["car"], "",
         "共 **%d** 个配置档位、**%d** 个参数字段；其中 **%d** 项在各档位间有差异，**%d** 项全系相同。"
         % (len(rows), len(fields), len(diff_fields), len(same_fields)), "",
         "## 档位清单", "",
         "| # | 完整命名 | 指导价 |", "| --- | --- | --- |"]
for i, r in enumerate(rows, 1):
    lines.append("| %d | %s | %s |" % (i, r["full_name"], r["price"]))

lines += ["", "## 有差异的参数（%d 项）" % len(diff_fields), "",
          "| 参数 | " + " | ".join(trims) + " |",
          "| --- | " + " | ".join(["---"] * len(trims)) + " |"]
for f in diff_fields:
    vals = [r.get(f, "") or "●" for r in rows]
    lines.append("| %s | %s |" % (f, " | ".join(vals)))

open(OUT, "w", encoding="utf-8").write("\n".join(lines))
print("差异字段 %d 项，相同字段 %d 项 -> %s" % (len(diff_fields), len(same_fields), OUT))
print("差异字段清单:", "、".join(diff_fields[:30]))
