# -*- coding: utf-8 -*-
"""统一车型命名：品牌展示名 + 车系（去掉重复前缀），并同步重命名图片、更新 CSV

用法：
  python rename_materials.py --dry     # 只打印映射，不动文件
  python rename_materials.py           # 实际执行
"""
import argparse
import csv
import os
import shutil

BASE = r"D:\work\副业\ai_-car\新探索"
CSV = os.path.join(BASE, "02_参数库", "车型素材库_合计.csv")
DIR_FINAL = os.path.join(BASE, "01_素材库", "车图")
DIR_RAW = os.path.join(BASE, "01_素材库", "车图_原图")

BRAND_SHOW = {
    "吉利汽车": "吉利",
    "睿蓝汽车": "睿蓝",
    "五菱汽车": "五菱",
}
# 特例：懂车帝车系名与实际车图版本不一致，展示名按实车走
OVERRIDE = {
    ("奇瑞", "瑞虎8"): "奇瑞瑞虎8PRO",
    ("哈弗", "长城大狗"): "哈弗大狗",
    ("哈弗", "长城H10"): "哈弗H10",
}


def display_name(brand, series):
    if (brand, series) in OVERRIDE:
        return OVERRIDE[(brand, series)]
    b = BRAND_SHOW.get(brand, brand)
    for k in range(min(4, len(series)), 1, -1):
        if len(b) >= k and b.endswith(series[:k]):
            return b + series[k:]
    if series.startswith(b):
        return series
    return b + series


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()

    rows = list(csv.DictReader(open(CSV, encoding="utf-8-sig", newline="")))
    fields = list(rows[0].keys())
    if "display_name" not in fields:
        fields.append("display_name")

    plan, dup = [], {}
    for r in rows:
        dn = display_name(r["brand"], r["series"])
        new = dn.replace(" ", "") + "_45.png"
        dup.setdefault(new, []).append(r["file"])
        plan.append((r, dn, new))

    conflicts = {k: v for k, v in dup.items() if len(v) > 1}
    print("共 %d 行；目标文件名冲突 %d 组" % (len(rows), len(conflicts)))
    for k, v in conflicts.items():
        print("   冲突: %s <- %s" % (k, v))

    renamed, skipped = 0, 0
    for r, dn, new in plan:
        old = r["file"]
        if old == new:
            skipped += 1
        elif not args.dry:
            for d in (DIR_FINAL, DIR_RAW):
                src, dst = os.path.join(d, old), os.path.join(d, new)
                if os.path.exists(src):
                    os.replace(src, dst)
            renamed += 1
        print("   %-26s -> %-26s  [%s]" % (old, new, dn))
        r["file"] = new
        r["display_name"] = dn

    print("\n改名 %d 个，原名未变 %d 个" % (renamed, skipped))
    if args.dry:
        print("dry-run，未写盘")
        return

    with open(CSV, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print("已更新 CSV:", CSV)
    print("车图数:", len(os.listdir(DIR_FINAL)), " 原图数:", len(os.listdir(DIR_RAW)))


if __name__ == "__main__":
    main()
