# -*- coding: utf-8 -*-
"""全量出图：12 形态一次跑完，落盘到 core.config.IMGDIR。

    python tools/render_all.py                  # 全部
    python tools/render_all.py --only=recall,brand   # 按 form_id 关键字过滤
    python tools/render_all.py --no-write       # 只取值自检，不落盘

一个形态可能出多张图（如 B4 出集团对拍 + 集团拆解），按实际张数计数。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
sys.path.insert(0, SCRIPTS)

from forms._kit import picks, recipes  # noqa: E402


def main(argv):
    only = None
    for a in argv:
        if a.startswith("--only"):
            only = {x.strip().lower() for x in a.split("=", 1)[-1].split(",") if x.strip()}
    dry = "--no-write" in argv

    ok = fail = 0
    for fid in picks.PICKS:
        if only and not any(k in str(fid).lower() for k in only):
            continue
        try:
            label, recs = picks.pick(fid)
            for rec in recs:
                probs = recipes.check(fid, rec)
                if dry:
                    print("[OK ] %-16s %-8s rows=%-3d （未落盘）"
                          % (fid, label, len(rec.get("rows") or [])))
                else:
                    path = recipes.render(fid, rec)
                    print("[OK ] %-16s %-8s rows=%-3d %s"
                          % (fid, label, len(rec.get("rows") or []), os.path.basename(path)))
                for p in probs:
                    print("      ! " + p)
                ok += 1
        except Exception as e:  # noqa: BLE001
            fail += 1
            print("[FAIL] %-16s %s: %s" % (fid, type(e).__name__, e))
    print("\nok=%d fail=%d" % (ok, fail))
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))