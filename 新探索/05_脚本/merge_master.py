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
        shared.setdefault(r["ah_id"], []).append((r["display_name"], r.get("series", "")))

    # 同一 ah_id 被多个车系共用时（汽车之家把 DM/EV 放一个参数页），按档位能源拆开
    lib_energy = {}
    LIB = os.path.join(BASE, "02_参数库", "车型素材库_合计.csv")
    if os.path.exists(LIB):
        for lr in csv.DictReader(open(LIB, encoding="utf-8-sig", newline="")):
            lib_energy[lr["display_name"]] = (lr.get("energy") or "").strip()

    def car_class(display, series):
        en = lib_energy.get(display, "")
        if "纯电" in en:
            return "EV"
        s = (series or "").replace(" ", "").upper()
        if "EV" in s and "EM" not in s and "PHEV" not in s:
            return "EV"
        if any(k in s for k in ("DM", "EM-P", "EMP", "CDM", "CD-M", "HI4", "PHEV", "DHT")) \
                or "插电" in en or "增程" in en:
            return "NEV"
        return "OIL"

    def trim_class(v):
        if "纯电" in v:
            return "EV"
        if any(k in v for k in ("插电", "混合动力", "增程")):
            return "NEV"
        return "OIL"

    # 素材图文件名以素材库为唯一来源（rename_with_year 会更新它）
    lib_file = {}
    if os.path.exists(LIB):
        for lr in csv.DictReader(open(LIB, encoding="utf-8-sig", newline="")):
            lib_file[lr["display_name"]] = lr["file"]

    seen_ah = set()
    for r in m:
        # 同一 ah_id 会被多个车系（DM/EV 共用页）各命中一次，只处理一次，
        # 否则同一档位行会被重复追加，总表行数虚高
        if r["ah_id"] in seen_ah:
            continue
        seen_ah.add(r["ah_id"])
        p = os.path.join(TRIM_DIR, "ah_trims_%s.csv" % r["ah_id"])
        if not os.path.exists(p):
            continue
        group = shared[r["ah_id"]]
        cls_map = {}
        for disp, ser in group:
            cls_map.setdefault(car_class(disp, ser), []).append(disp)
        for row in csv.DictReader(open(p, encoding="utf-8-sig", newline="")):
            if len(group) == 1:
                target = group[0][0]
            else:
                cands = cls_map.get(trim_class(row.get("能源类型") or "")) or []
                if not cands:
                    cands = [d for c, ds in cls_map.items() if c != "EV" for d in ds] or [group[0][0]]
                target = cands[0]
            row = fix_row(row, target)
            ym = (row["year"] or "").replace("款", "")
            if not ym.isdigit() or int(ym) < KEEP_MIN_YEAR:
                dropped += 1
                continue
            row["ah_id"] = r["ah_id"]
            # 图必须跟着 target（按能源拆出来的那条车系），不能跟着当前 map 行：
            # DM/EV 共用一个参数页时，用 r["display_name"] 会让 EV 的档位挂上 PHEV 的图
            row["file"] = lib_file.get(target) or lib_file.get(r["display_name"]) or r["file"]
            row["shared"] = "Y" if len(group) > 1 else ""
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
