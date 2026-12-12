# -*- coding: utf-8 -*-
"""17 形态各出一张样张：12 专题走 picks，5 日更走各插件的 pick_week。

    python tools/render_forms.py                 # 全部，落到 _样张/<日期>/
    python tools/render_forms.py --only=rank,compare
    python tools/render_forms.py --dry           # 只取数不落盘

和 render_all.py 的区别：render_all 只跑 12 个专题（picks.PICKS），
这里用 catalog 的 17 条清单，日更从各自的 pick_week 现场取数，
所以"每个形态都能出一张"这件事有单一入口。
"""
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
sys.path.insert(0, SCRIPTS)

import forms  # noqa: E402
from forms._kit import catalog, picks, recipes  # noqa: E402


def _plan_rows(plugin, fid):
    """借各形态自己的 plan.fill_rows 造一条台账行（rec 字段与真实排期完全一致）。"""
    slot = {"槽位": 1, "日期": "2026-12-12", "星期": "六", "时点": "07:00",
            "编号": "1", "形态": fid}
    ctx = {}
    if fid == "rank":
        # rank 的 plan 要「数据月份」：12 月数据未出，取上月 202611
        ctx = {"month": "202611"}
    rows = []
    plugin.fill_rows(rows, [slot], ctx, set())
    return rows[:1]


def _pick(fid):
    """按形态取 rec 列表：专题走 picks，日更走插件 pick_week，compare 走本周台账。"""
    plugin = forms.get_form(fid)
    if fid == "compare":
        from api import image
        rows = image.load_rows()
        return rows[0].get("短标题") or "对比卡", rows[:1]
    if fid in picks.PICKS:
        label, recs = picks.pick(fid)
        return label, recs
    # 其余日更形态：走各自的 plan.fill_rows，产出的才是完整台账行（含 rows_ref / 成图 / 素材）
    return catalog.BY_ID[fid]["label"], _plan_rows(plugin, fid)


def main(argv):
    only = None
    for a in argv:
        if a.startswith("--only"):
            only = {x.strip().lower() for x in a.split("=", 1)[-1].split(",") if x.strip()}
    dry = "--dry" in argv

    outdir = os.path.join(catalog.BASE, "03_对比方案", "形态样张_2026-12-12")
    if not dry:
        os.makedirs(outdir, exist_ok=True)

    ok = fail = 0
    for i, f in enumerate(catalog.FORMS, 1):
        fid = f["id"]
        if only and fid not in only:
            continue
        plugin = forms.get_form(fid)
        try:
            label, recs = _pick(fid)
            if not recs:
                print("[SKIP] %-16s 取数为空" % fid)
                fail += 1
                continue
            rec = recs[0]
            if dry:
                n = len(rec.get("rows") or rec.get("items") or [])
                print("[OK ] %-16s %-14s rows=%d （未落盘）" % (fid, str(label)[:14], n))
                ok += 1
                continue
            path = plugin.render(rec, 0)
            if not path or not os.path.exists(path):
                print("[FAIL] %-16s render 未产出文件" % fid)
                fail += 1
                continue
            dst = os.path.join(outdir, "%02d_%s_%s.png" % (i, f["label"], fid))
            shutil.copyfile(path, dst)
            size = os.path.getsize(dst) // 1024
            print("[OK ] %-16s %-14s %5dKB %s"
                  % (fid, str(label)[:14], size, os.path.basename(dst)))
            for p in recipes.check(fid, rec) if fid in picks.PICKS else []:
                print("      ! " + p)
            ok += 1
        except Exception as e:  # noqa: BLE001
            fail += 1
            print("[FAIL] %-16s %s: %s" % (fid, type(e).__name__, e))

    print("\nok=%d fail=%d%s" % (ok, fail, "" if dry else " → " + outdir))
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
