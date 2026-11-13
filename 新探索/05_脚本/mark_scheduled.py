# -*- coding: utf-8 -*-
r"""把台账状态按「视频文件名」回写为已排期

规则：视频文件名非空 → 状态 = `已排期 YYYY-MM-DD HH:MM`；为空则保持原名（如「待出片」）。

用法：
  python mark_scheduled.py                      # 本周台账
  python mark_scheduled.py --ledger 02_参数库\排期台账_下周.csv
  python mark_scheduled.py --dry
"""
import argparse
import csv
import os
import sys

BASE = r"D:\work\副业\ai_-car\新探索"
DEFAULT_LEDGER = os.path.join(BASE, "02_参数库", "排期台账_本周.csv")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledger", default=DEFAULT_LEDGER)
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()

    if not os.path.exists(a.ledger):
        print("台账不存在：%s" % a.ledger)
        return 1

    with open(a.ledger, "r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
        fieldnames = list(rows[0].keys()) if rows else []

    changed = 0
    for r in rows:
        vf = (r.get("视频文件名") or "").strip()
        d = (r.get("日期") or "").strip()
        t = (r.get("时点") or "").strip()
        if vf and d and t:
            want = "已排期 %s %s" % (d, t)
            if (r.get("状态") or "").strip() != want:
                print("  %s %s  %s -> %s" % (d, t, (r.get("状态") or "").strip(), want))
                r["状态"] = want
                changed += 1
        elif not vf and (r.get("状态") or "").strip() == "":
            r["状态"] = "待出片"

    if a.dry:
        print("[dry] 将修改 %d 行" % changed)
        return 0

    with open(a.ledger, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)

    print("完成：%d 行已更新，共 %d 行" % (changed, len(rows)))
    for r in rows:
        print("  %s %s  %s" % (r.get("日期"), r.get("时点"), r.get("状态")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
