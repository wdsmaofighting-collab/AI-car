# -*- coding: utf-8 -*-
"""把素材库 file 列对齐到磁盘真实文件名（磁盘不改名，只改记录）

背景：rename_with_year 按 display_name 重建文件名，与下载时的原名格式（保留空格、品牌简写）不一致，
导致清单引用的图在磁盘上找不到。此脚本以磁盘为准回填。
"""
import csv
import os
import re

BASE = r"D:\work\副业\ai_-car\新探索"
LIB = os.path.join(BASE, "02_参数库", "车型素材库_合计.csv")
IMG = os.path.join(BASE, "01_素材库", "车图")

BRAND_WORDS = ("汽车", "新能源")


def norm(s):
    s = os.path.splitext(os.path.basename(s))[0]
    s = re.sub(r"_?\d{4}款", "", s)
    s = re.sub(r"_?45$", "", s)
    for w in BRAND_WORDS:
        s = s.replace(w, "")
    return re.sub(r"[^0-9A-Za-z\u4e00-\u9fa5]", "", s).lower()


def main():
    disk = [f for f in os.listdir(IMG) if f.lower().endswith(".png")]
    dmap = {}
    for f in disk:
        dmap.setdefault(norm(f), []).append(f)

    rows = list(csv.DictReader(open(LIB, encoding="utf-8-sig", newline="")))
    fields = list(rows[0].keys())
    fixed, ok, amb, none = 0, 0, 0, 0
    # 人工钉死：车系名互为前缀时会被对方抢图（小鹏P7+ 抢小鹏P7）
    PIN = {("小鹏汽车", "小鹏P7"): "小鹏_小鹏P7_45.png"}
    for r in rows:
        car = r["display_name"]
        pin = PIN.get((r.get("brand", ""), r.get("series", "")))
        if pin and os.path.exists(os.path.join(IMG, pin)):
            if r["file"] != pin:
                print("按钉死表纠正:", car, r["file"], "->", pin)
                r["file"] = pin
                fixed += 1
            else:
                ok += 1
            continue
        # plate_text 是图上真正烘的字、也是下车时文件名的来源，比 display_name 更准
        # （display_name 用的是懂车帝车系名，会丢掉 DMH/PLUS/GT 这类后缀）
        keys = [norm(r.get("plate_text") or ""), norm(car)]
        cand = []
        for ck in [k for k in keys if k]:
            cand = dmap.get(ck, [])
            if not cand:
                cand = [f for k, fs in dmap.items()
                        if (k.endswith(ck) or ck.endswith(k))
                        and abs(len(k) - len(ck)) < 8 for f in fs]
            if cand:
                break
        if not cand:
            print("无匹配图:", car, "当前记录:", r["file"])
            none += 1
            continue
        if len(cand) > 1:
            print("多候选(取长度最接近):", car, cand)
            cand.sort(key=lambda f: abs(len(norm(f)) - len(norm(car))))
            amb += 1
        pick = cand[0]
        if r["file"] != pick:
            r["file"] = pick
            fixed += 1
        else:
            ok += 1

    with open(LIB, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    print("\n素材库 %d 行：修正 %d，原本一致 %d，多候选 %d，无匹配 %d"
          % (len(rows), fixed, ok, amb, none))
    unused = [f for f in disk if f not in {r["file"] for r in rows}]
    if unused:
        print("磁盘上未被任何车型引用的图 %d 张: %s" % (len(unused), unused[:10]))


if __name__ == "__main__":
    main()
