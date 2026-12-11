# -*- coding: utf-8 -*-
"""全量出片：12 形态一次跑完，落盘到 04_成片/<期次>/新形态/。

    python tools/video_all.py                    # 全部（已存在则跳过）
    python tools/video_all.py --only=brand        # 按 form_id 关键字过滤
    python tools/video_all.py --force             # 全部重做

每个形态可能出多条（如 B4 出对拍 + 拆解），按实际条数计。
配音走 SAMI，单条约 5~8 秒；13 条约 2 分钟。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
sys.path.insert(0, SCRIPTS)

from forms._kit import picks, recipes  # noqa: E402
import forms._kit.video_kit as vk  # noqa: E402


def main(argv):
    only = None
    for a in argv:
        if a.startswith("--only"):
            only = {x.strip().lower() for x in a.split("=", 1)[-1].split(",") if x.strip()}
    force = "--force" in argv

    ok = fail = 0
    for fid in picks.PICKS:
        if only and not any(k in str(fid).lower() for k in only):
            continue
        label, recs = picks.pick(fid)
        for i, rec in enumerate(recs):
            try:
                img = recipes.render(fid, rec)
                r = vk.compose(img, recipes.copy(fid, rec), force=force)
                if r.get("ok"):
                    note = "跳过" if r.get("skipped") else "%.1fs" % (r.get("dur") or 0)
                    extra = (" ⚠ " + r["warn"]) if r.get("warn") else ""
                    print("[OK ] %-16s %-8s #%d %s %s%s"
                          % (fid, label, i, note, os.path.basename(r["mp4"]), extra))
                    ok += 1
                else:
                    print("[FAIL] %-16s %-8s #%d %s" % (fid, label, i, r.get("reason")))
                    fail += 1
            except Exception as e:  # noqa: BLE001
                fail += 1
                print("[FAIL] %-16s %-8s #%d %s: %s" % (fid, label, i, type(e).__name__, e))
    print("\nok=%d fail=%d" % (ok, fail))
    print("成片目录:", vk.video_dir())
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))