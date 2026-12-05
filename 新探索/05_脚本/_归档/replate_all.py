# -*- coding: utf-8 -*-
"""把素材库里车牌文案与展示名不一致的图，在原图上重贴正确文案

背景：早期下载时 display_name 带品牌后缀污染（「小鹏汽车小鹏P7」「ARCFOX极狐极狐贝塔S3」），
车牌烘的就是错名。展示名已在 merge_materials 里修好，图上的字还得重烘一次。
做法：relabel_plate --mode final 在成品图黄牌区域直接覆盖，不联网、不重下源图。
"""
import csv
import os
import shutil
import subprocess
import sys
import tempfile

BASE = r"D:\work\副业\ai_-car\新探索"
IMG = os.path.join(BASE, "01_素材库", "车图")
LIB = os.path.join(BASE, "02_参数库", "车型素材库_合计.csv")
RELABEL = os.path.join(BASE, "05_脚本", "relabel_plate.py")
PY = sys.executable


def main():
    rows = list(csv.DictReader(open(LIB, encoding="utf-8-sig", newline="")))
    fields = list(rows[0].keys())
    todo = [r for r in rows
            if (r.get("plate_text") or "").replace(" ", "") != (r.get("display_name") or "").replace(" ", "")]
    print("待重贴 %d 张 / 共 %d 张" % (len(todo), len(rows)))

    tmpdir = tempfile.mkdtemp(prefix="replate_")
    ok, fail, skip = 0, 0, 0
    fails = []
    for i, r in enumerate(todo):
        src = os.path.join(IMG, r["file"] or "")
        plate = (r["display_name"] or "").replace(" ", "")
        if not r["file"] or not os.path.exists(src) or not plate:
            skip += 1
            continue
        out = os.path.join(tmpdir, "t%03d_%s" % (i, os.path.basename(src)))
        p = subprocess.run([PY, RELABEL, "--src", src, "--plate", plate,
                            "--mode", "final", "--out", out],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if p.returncode == 0 and os.path.exists(out) and os.path.getsize(out) > 100000:
            shutil.move(out, src)
            r["plate_text"] = plate
            ok += 1
        else:
            fail += 1
            fails.append((r["display_name"], (p.stdout or p.stderr or "").strip()[-120:]))
        if (i + 1) % 20 == 0:
            print("  进度 %d/%d  成功 %d 失败 %d" % (i + 1, len(todo), ok, fail), flush=True)

    with open(LIB, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)

    shutil.rmtree(tmpdir, ignore_errors=True)
    print("重贴完成：成功 %d，失败 %d，跳过 %d" % (ok, fail, skip))
    for name, msg in fails[:15]:
        print("  失败:", name, msg)


if __name__ == "__main__":
    main()
