# -*- coding: utf-8 -*-
"""给素材图文件名加年款：<车型>_45.png -> <车型>_<年款>_45.png"""
import csv
import os

BASE = r"D:\work\副业\ai_-car\新探索"
MASTER = os.path.join(BASE, "02_参数库", "车型配置总表.csv")
CSV = os.path.join(BASE, "02_参数库", "车型素材库_合计.csv")
DIRS = [os.path.join(BASE, "01_素材库", "车图"), os.path.join(BASE, "01_素材库", "车图_原图")]
DRY = "--dry" in __import__("sys").argv
FALLBACK_YEAR = {"睿蓝7": 2024}   # 汽车之家该车系最新只有 2024 款


def main():
    years = {}
    for r in csv.DictReader(open(MASTER, encoding="utf-8-sig", newline="")):
        m = r["year"].replace("款", "")
        if m.isdigit():
            years[r["car"]] = max(years.get(r["car"], 0), int(m))

    rows = list(csv.DictReader(open(CSV, encoding="utf-8-sig", newline="")))
    plan, miss = [], []
    for r in rows:
        car = r["display_name"]
        y = years.get(car) or FALLBACK_YEAR.get(car)
        if not y:
            miss.append(car)
            continue
        old = r["file"]
        base = old[:-4] if old.lower().endswith(".png") else old
        if base.endswith("_45"):
            base = base[:-3]
        if base.startswith(car):
            rest = base[len(car):]
        else:
            rest = "_45"
        new = "%s_%d款%s.png" % (car, y, rest or "_45")
        plan.append((r, old, new))

    changed = 0
    for r, old, new in plan:
        if old == new:
            continue
        for d in DIRS:
            p1, p2 = os.path.join(d, old), os.path.join(d, new)
            if os.path.exists(p1) and not os.path.exists(p2):
                if not DRY:
                    os.rename(p1, p2)
                changed += 1
        r["file"] = new

    if not DRY:
        with open(CSV, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    print("%s改名文件 %d 个，覆盖 %d 款" % ("[dry] " if DRY else "", changed, len(plan)))
    if miss:
        print("无年款数据（未改名）%d 款: %s" % (len(miss), ", ".join(miss)))
    for r, old, new in plan[:5]:
        print("   ", old, "->", new)


if __name__ == "__main__":
    main()
