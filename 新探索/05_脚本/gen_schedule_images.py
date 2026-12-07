# -*- coding: utf-8 -*-
r"""按排期台账批量出图。

形态分派走 `forms` 注册表：台账「形态」字段决定取哪个插件，绘制本体分别落在
各形态子包（`forms/compare`、`forms/single`、`forms/rank`）；本脚本只做批量遍历、
失败收集与台账成图列回填，不再内嵌任何形态绘制逻辑。
"""
import csv
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import week_config as C  # noqa: E402  统一配置：路径与周目录都从这里来
from forms import get_form  # noqa: E402

BASE = C.BASE
SCHED = C.SCHED
OUTDIR = C.IMGDIR
os.makedirs(OUTDIR, exist_ok=True)

MD = os.path.join(BASE, "06_文档", "排期_%s_%s.md" % (C.PERIOD, C.WEEK))
MARK = "## %s成图清单" % C.PERIOD


def backfill(recs, done):
    """把成图路径回填台账，并在排期 md 末尾挂一张对照表（重复运行不叠加）"""
    paths = {(d, t): p for d, t, _m, p in done}
    for rec in recs:
        rec["成图"] = os.path.basename(paths.get((rec["日期"], rec["时点"]), ""))
    with open(SCHED, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(recs[0].keys()))
        w.writeheader()
        w.writerows(recs)

    if not os.path.exists(MD):
        return
    txt = open(MD, encoding="utf-8").read()
    if MARK in txt:
        txt = txt.split("\n" + MARK)[0].rstrip() + "\n"
    rows = ["", MARK, "",
            r"> 1080×1920，象牙底 `#F4F2ED` + 白面板 `#FFFFFF`，与 `03_对比方案\八种样例_2026-11-12\` 版式一致",
            "> 目录：`%s`" % OUTDIR.replace("\\", "\\"), "",
            "| 日期 | 时点 | 方式 | 成图 |", "|---|---|---|---|"]
    for d, t, mo, p in sorted(done):
        rows.append("| %s | %s | %s | `%s` |" % (d[5:], t, mo, os.path.basename(p)))
    open(MD, "w", encoding="utf-8").write(txt + "\n".join(rows) + "\n")


def main():
    recs = list(csv.DictReader(open(SCHED, encoding="utf-8-sig")))
    print("台账 %d 条 → %s" % (len(recs), OUTDIR))
    fails = []
    done = []
    for idx, rec in enumerate(recs):
        mode = rec.get("对比方式") or ""
        try:
            form = get_form((rec.get("形态") or "compare").strip().lower())
            path = form.render(rec, idx)
            print("  OK %s %s %s | %s" % (
                rec["日期"], rec["时点"], mode, os.path.basename(path)))
            done.append((rec["日期"], rec["时点"], mode, path))
        except SystemExit as e:
            print("  FAIL %s %s %s | %s" % (rec["日期"], rec["时点"], mode, e))
            fails.append((rec["日期"], mode, str(e)))
        except Exception as e:  # noqa: BLE001
            print("  ERR %s %s %s | %r" % (rec["日期"], rec["时点"], mode, e))
            fails.append((rec["日期"], mode, repr(e)))
    print("完成 %d/%d，失败 %d" % (len(recs) - len(fails), len(recs), len(fails)))
    for f in fails:
        print("  失败：", f)
    if done:
        backfill(recs, done)
        print("已回填台账「成图」列与 md 成图清单")


if __name__ == "__main__":
    main()
