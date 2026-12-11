# -*- coding: utf-8 -*-
"""主干回归：注册表加载 + 12 形态全链路（pick → check → copy → render）。

    python tools/selfcheck.py

只跑一个形态：加 --only=A1
有任何 FAIL 或 check 问题项，退出码非 0，可直接挂到提交前钩子。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
sys.path.insert(0, SCRIPTS)

import forms  # noqa: E402


def main(argv):
    only = None
    for a in argv:
        if a.startswith("--only"):
            only = {x.strip().lower() for x in a.split("=", 1)[-1].split(",") if x.strip()}

    print("ROTATION :", [f.form_id for f in forms.all_forms()])
    tf = forms.topic_forms()
    print("TOPICS   :", [f.form_id for f in tf], "共", len(tf))

    bad = 0
    for f in tf:
        if only and not any(k in f.form_id.lower() for k in only):
            continue
        try:
            label, rows = f.pick_week({}, set())
            assert isinstance(rows, list) and rows, "pick_week 未返回列表"
            rec = rows[0]
            probs = f.check(rec, None)
            cp = f.compose_copy(rec, 0)
            path = f.render(rec, 0)
            assert os.path.exists(path), "成图不存在"
            flag = "OK  " if not probs else "WARN"
            print("[%s] %-16s %-10s n=%d %s" % (flag, f.form_id, label,
                                                len(rec.get("rows") or []),
                                                os.path.basename(path)))
            for p in probs:
                print("      ! " + p)
                bad += 1
        except Exception as e:  # noqa: BLE001
            bad += 1
            print("[FAIL] %-16s %s: %s" % (f.form_id, type(e).__name__, e))
    print("\n问题项=%d" % bad)
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))