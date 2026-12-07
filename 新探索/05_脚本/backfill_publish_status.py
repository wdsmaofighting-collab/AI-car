# -*- coding: utf-8 -*-
"""发布完成后回填台账 CSV 状态列与发布计划 JSON status 字段。
行顺序与计划 idx1..21 对齐。idx1 即时发布，其余定时。
"""
import csv, json, io, os

BASE = r"D:\work\副业\ai_-car\新探索\02_参数库"
LEDGER = os.path.join(BASE, "排期台账_2026-12-07至12-13.csv")
PLAN = os.path.join(BASE, "_publish_plan_next.json")

# 1) 回填台账 CSV
with io.open(LEDGER, encoding="utf-8-sig", newline="") as f:
    rows = list(csv.reader(f))

header, body = rows[0], rows[1:]
STATUS_COL = header.index("状态")

for i, row in enumerate(body):
    old = row[STATUS_COL]
    if i == 0:
        row[STATUS_COL] = "已发布（即时）"
    else:
        # 原状态形如 "已排期 2026-12-07 11:00"，保留时间
        parts = old.split(" ", 1)
        t = parts[1] if len(parts) == 2 else old
        row[STATUS_COL] = "已定时 " + t

with io.open(LEDGER, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(header)
    w.writerows(body)

# 2) 回填发布计划 JSON
with io.open(PLAN, encoding="utf-8") as f:
    plan = json.load(f)

for item in plan:
    item["status"] = "published_immediate" if item["idx"] == 1 else "scheduled"

with io.open(PLAN, "w", encoding="utf-8") as f:
    json.dump(plan, f, ensure_ascii=False, indent=2)

print("ledger rows:", len(body), "plan items:", len(plan))
for row in body:
    print(row[4], "->", row[STATUS_COL])
