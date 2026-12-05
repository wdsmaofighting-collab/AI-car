# -*- coding: utf-8 -*-
"""流水线自检：素材库↔磁盘↔总表↔清单 四者一致性

每次扩容/改参数后跑一遍，全绿才提交。
用法：python verify_pipeline.py
"""
import csv
import os
import re

BASE = r"D:\work\副业\ai_-car\新探索"
LIB = os.path.join(BASE, "02_参数库", "车型素材库_合计.csv")
MASTER = os.path.join(BASE, "02_参数库", "车型配置总表.csv")
LISTMD = os.path.join(BASE, "06_文档", "对比图清单_全量.md")
IMG = os.path.join(BASE, "01_素材库", "车图")


def norm(s):
    s = os.path.splitext(os.path.basename(s))[0]
    s = re.sub(r"_?\d{4}款", "", s)
    s = re.sub(r"_?45$", "", s)
    for w in ("汽车", "新能源"):
        s = s.replace(w, "")
    return re.sub(r"[^0-9A-Za-z\u4e00-\u9fa5]", "", s).lower()


def main():
    lib = list(csv.DictReader(open(LIB, encoding="utf-8-sig", newline="")))
    master = list(csv.DictReader(open(MASTER, encoding="utf-8-sig", newline="")))
    disk = {f for f in os.listdir(IMG) if f.lower().endswith(".png")}
    md = open(LISTMD, encoding="utf-8").read()
    refs = set(re.findall(r"`([^`]+\.png)`", md))

    errs = []

    # 1 素材库 file ↔ 磁盘
    miss = [r for r in lib if r["file"] not in disk]
    if miss:
        errs.append("素材库引用了不存在的图 %d 个: %s" % (len(miss), [r["file"] for r in miss[:3]]))

    # 2 命名语义（车名与图名对得上）
    # 用 plate_text 校验：它才是下车时文件名的来源；display_name 用的是懂车帝车系名，
    # 会重复/省略品牌词（广汽传祺GS3 ← 广汽传祺_传祺GS3），拿它比对会误报
    def car_keys(r):
        # plate_text 是下车文件名来源；display_name 是清单展示名。任一能对上即算一致
        ks = [k for k in (norm(r.get("plate_text") or ""), norm(r["display_name"])) if k]
        # 文件名按「品牌_车系」拼（长安启源_长安Lumin），展示名做过品牌重叠去重
        # （长安启源Lumin），两者互不包含，所以原始拼接也要作为一个口径
        raw = norm((r.get("brand") or "") + (r.get("series") or ""))
        if raw:
            ks.append(raw)
        return ks

    def matched(r):
        k = norm(r["file"])
        return any(c in k or k in c for c in car_keys(r))

    bad = [r for r in lib if r["file"] in disk and not matched(r)]
    if bad:
        errs.append("车名与图名不符 %d 条: %s" % (len(bad),
                                                 ["%s->%s" % (r["display_name"], r["file"]) for r in bad[:3]]))

    # 3 清单引用的图必须存在
    lost = sorted(refs - disk)
    if lost:
        errs.append("清单引用了不存在的图 %d 个: %s" % (len(lost), lost[:3]))

    # 4 素材库有图但总表无参数（会导致该车进不了清单）
    cars_master = {r["car"] for r in master}
    cars_lib = {r["display_name"] for r in lib}
    no_spec = sorted(cars_lib - cars_master)
    if no_spec:
        print("[提示] 有素材但无 2025+ 参数、进不了清单 %d 款: %s" % (len(no_spec), no_spec))

    # 5 清单去重：A/C/G 段同一对车不得重复（F 同车、D 榜单、E 三车不适用）
    # 编号是递增的整数，5 位数（≥10000）也要算进去，否则条数会被截在前 9999
    nos = [int(m.group(1)) for m in re.finditer(r"^\|\s*(\d+)\s*\|", md, re.M)]
    n_total = max(nos) if nos else 0
    pairs = []
    cur = ""
    for l in md.splitlines():
        if l.startswith("## "):
            cur = l[3:4]
            continue
        if not (l.startswith("| ") and "`" in l):
            continue
        cells = [c.strip() for c in l.strip("|").split("|")]
        if len(cells) >= 9 and cells[0].isdigit() and cur in ("A", "C", "G"):
            pairs.append((cur,) + tuple(sorted((cells[1], cells[2]))))
    dup = len(pairs) - len(set(pairs))
    if dup > 0:
        seen = {}
        for p in pairs:
            seen[p] = seen.get(p, 0) + 1
        errs.append("A/C/G 存在重复车对 %d 组: %s"
                    % (dup, [k for k, v in seen.items() if v > 1][:3]))

    print("\n素材库 %d 行 / 总表 %d 行 %d 款 / 清单 %d 条 / 磁盘 %d 张图"
          % (len(lib), len(master), len(cars_master), n_total, len(disk)))
    if errs:
        print("\n[FAIL] %d 项：" % len(errs))
        for e in errs:
            print("  -", e)
        raise SystemExit(1)
    print("[PASS] 四项一致性校验全部通过")


if __name__ == "__main__":
    main()
