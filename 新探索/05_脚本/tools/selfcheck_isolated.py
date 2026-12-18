# -*- coding: utf-8 -*-
"""隔离回归：把 12 个专题形态的出图目录切到临时目录再跑 selfcheck。

    python tools/selfcheck_isolated.py [--keep]

为什么需要它：仓库里 `新探索/03_对比方案/本周_*` 下有被 Git 跟踪的历史样图，
`selfcheck.py` 直接跑会命中 F9 防覆盖（ImageTargetExists）而 12 项全红。
这不是缺陷，是防覆盖在干净检出下的必然结果。

本脚本只做一件事：用 `core.paths.image_dir_scope` 把出图目录固定到一个
**仓库外**的全新临时目录，再执行原版 `selfcheck.main`，因此：
- 不删任何历史样图；
- 不关闭 F9 防覆盖；
- 不修改任何阈值；
- 仓库内不产生新文件（跑完比对 mtime 清单）。
"""
import argparse
import io
import json
import os
import shutil
import sys
import tempfile
import time
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
sys.path.insert(0, SCRIPTS)

from core import paths as P          # noqa: E402
from tools import selfcheck          # noqa: E402

REPO = os.path.abspath(os.path.join(SCRIPTS, "..", ".."))


def _snapshot(root):
    """仓库相关目录的文件名→mtime 快照，用来证明没写进仓库。"""
    out = {}
    for sub in (os.path.join("新探索", "03_对比方案"), os.path.join("新探索", "04_成片")):
        d = os.path.join(root, sub)
        for dirpath, _dirnames, names in os.walk(d):
            for n in names:
                p = os.path.join(dirpath, n)
                try:
                    out[p] = os.stat(p).st_mtime
                except OSError:
                    pass
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true", help="保留临时出图目录")
    ap.add_argument("--root", default=r"D:\work\wt_out\009r1_selfcheck")
    args = ap.parse_args(argv)

    stamp = time.strftime("%Y%m%d_%H%M%S")
    outdir = os.path.join(args.root, stamp)
    os.makedirs(outdir, exist_ok=False)
    imgdir = os.path.join(outdir, "图")
    os.makedirs(imgdir)

    before = _snapshot(REPO)
    buf = io.StringIO()
    with P.image_dir_scope(imgdir):
        with redirect_stdout(buf):
            rc = selfcheck.main([])
    text = buf.getvalue()
    after = _snapshot(REPO)

    touched = [p for p in after if before.get(p) != after[p]]
    lines = text.splitlines()
    ok = sum(1 for l in lines if l.startswith("[OK"))
    warn = sum(1 for l in lines if l.startswith("[WARN"))
    fail = sum(1 for l in lines if l.startswith("[FAIL"))
    produced = sum(len(fs) for _r, _d, fs in os.walk(imgdir))

    print(text)
    print("隔离目录 :", outdir)
    print("出图数量 :", produced)
    print("OK/WARN/FAIL : %d/%d/%d" % (ok, warn, fail))
    print("仓库被写入 :", touched or "无")

    report = {
        "run_dir": outdir,
        "image_dir": imgdir,
        "return_code": rc,
        "ok": ok, "warn": warn, "fail": fail,
        "images_produced": produced,
        "repo_touched": touched,
        "output": text,
    }
    with open(os.path.join(outdir, "selfcheck_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    if not args.keep:
        shutil.rmtree(imgdir, ignore_errors=True)
    return 0 if rc == 0 and not touched else 1


if __name__ == "__main__":
    sys.exit(main())
