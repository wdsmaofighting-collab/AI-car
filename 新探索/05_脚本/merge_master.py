# -*- coding: utf-8 -*-
"""合并所有分档参数为一个总表：按 96 款展开，只保留 2025 款及以后"""
import csv
import os
import re

BASE = r"D:\work\副业\ai_-car\新探索"
RAW = os.path.join(BASE, "02_参数库", "原始")
TRIM_DIR = os.path.join(BASE, "02_参数库", "分档参数")
OUT = os.path.join(BASE, "02_参数库", "车型配置总表.csv")
IDX = os.path.join(BASE, "02_参数库", "车型档位索引.csv")
MAP = os.path.join(RAW, "ah_id_map.csv")

KEEP_MIN_YEAR = 2025


def fix_row(row, display):
    """补年款、清理档位名、按车型重写名称"""
    if not row["year"]:
        mt = re.search(r"(\d{4})款", row["trim"] or "")
        if mt:
            row["year"] = mt.group(1) + "款"
            row["trim"] = re.sub(r"^.*?%s款\s*" % mt.group(1), "", row["trim"]).strip()
        else:
            row["trim"] = (row["trim"] or "").strip()
    row["car"] = display
    row["full_name"] = " ".join(x for x in [display, row["year"], row["trim"]] if x)
    return row


def main():
    m = list(csv.DictReader(open(MAP, encoding="utf-8-sig", newline="")))
    all_rows, cols, dropped = [], [], 0
    cols.extend(["full_name", "car", "year", "trim", "price", "ah_id", "file", "shared"])
    shared = {}
    for r in m:
        shared.setdefault(r["ah_id"], []).append(r["display_name"])

    for r in m:
        p = os.path.join(TRIM_DIR, "ah_trims_%s.csv" % r["ah_id"])
        if not os.path.exists(p):
            continue
        for row in csv.DictReader(open(p, encoding="utf-8-sig", newline="")):
            row = fix_row(row, r["display_name"])
            ym = (row["year"] or "").replace("款", "")
            if not ym.isdigit() or int(ym) < KEEP_MIN_YEAR:
                dropped += 1
                continue
            row["ah_id"] = r["ah_id"]
            row["file"] = r["file"]
            row["shared"] = "Y" if len(shared[r["ah_id"]]) > 1 else ""
            for k in row:
                if k not in cols and k:
                    cols.append(k)
            all_rows.append(row)

    with open(OUT, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(all_rows)

    # 车型索引：一款一行
    idx = {}
    for row in all_rows:
        d = idx.setdefault(row["car"], {"trims": set(), "years": set(), "ah_id": row["ah_id"],
                                        "file": row["file"], "shared": row["shared"]})
        d["trims"].add(row["trim"])
        d["years"].add(row["year"])
    with open(IDX, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["car", "ah_id", "file", "n_trim", "years", "latest_year", "shared"])
        for car, d in sorted(idx.items()):
            ys = sorted(d["years"])
            w.writerow([car, d["ah_id"], d["file"], len(d["trims"]), " ".join(ys),
                        ys[-1] if ys else "", d["shared"]])

    print("总表行数=%d（剔除 2025 款以前 %d 行），车型 %d 款，列数 %d"
          % (len(all_rows), dropped, len(idx), len(cols)))
    miss = sorted({r["display_name"] for r in m} - set(idx))
    if miss:
        print("仍无 2025+ 档位的车型 %d 款:" % len(miss))
        for x in miss:
            print("   ", x)
    print("总表:", OUT)
    print("索引:", IDX)


if __name__ == "__main__":
    main()
