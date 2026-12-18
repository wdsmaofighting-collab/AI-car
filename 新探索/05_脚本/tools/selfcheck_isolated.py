# -*- coding: utf-8 -*-
"""隔离回归：把 12 个专题形态的出图目录切到临时目录再跑 selfcheck。

    python tools/selfcheck_isolated.py [--keep] [--root D:\\work\\wt_out\\009r2_selfcheck]

为什么需要它：仓库里 `新探索/03_对比方案/本周_*` 下有被 Git 跟踪的历史样图，
`selfcheck.py` 直接跑会命中 F9 防覆盖（ImageTargetExists）而 12 项全红。
这不是缺陷，是防覆盖在干净检出下的必然结果。

本脚本只做一件事：用 `core.paths.image_dir_scope` 把出图目录固定到一个
**仓库外**的全新临时目录，再执行原版 `selfcheck.main`，因此：
- 不删任何历史样图；
- 不关闭 F9 防覆盖；
- 不修改任何阈值；
- 仓库内不产生新文件（跑完对比全树快照：新增/修改/删除分别按扩展名计数）。
"""
import argparse
import io
import json
import os
import shutil
import sys
import time
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
sys.path.insert(0, SCRIPTS)

import forms                        # noqa: E402
from core import paths as P         # noqa: E402
from tools import selfcheck         # noqa: E402

REPO = os.path.abspath(os.path.join(SCRIPTS, "..", ".."))

# .git 是仓库自己的元数据，跑测试时 git 索引/日志本来就会变，不算「仓库文件被写」
_IGNORE_DIRS = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
_IGNORE_FILES = {".DS_Store"}


def _snapshot(root):
    """相对路径 → (size, mtime_ns)。git 目录与缓存目录排除在外。"""
    out = {}
    root = os.path.abspath(root)
    for dirpath, dirnames, names in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in _IGNORE_DIRS]
        for n in names:
            if n in _IGNORE_FILES:
                continue
            p = os.path.join(dirpath, n)
            try:
                st = os.stat(p)
            except OSError:
                continue
            out[os.path.relpath(p, root)] = (st.st_size, st.st_mtime_ns)
    return out


def _ext(path):
    ext = os.path.splitext(path)[1].lower()
    return ext or "(无扩展名)"


def _by_ext(paths):
    counts = {}
    for p in paths:
        counts[_ext(p)] = counts.get(_ext(p), 0) + 1
    return dict(sorted(counts.items()))


def diff_snapshots(before, after):
    """新增 / 修改 / 删除三分类，每类附按扩展名的计数。"""
    added = sorted(set(after) - set(before))
    deleted = sorted(set(before) - set(after))
    modified = sorted(k for k in set(before) & set(after) if before[k] != after[k])
    return {
        "added": added, "modified": modified, "deleted": deleted,
        "added_by_ext": _by_ext(added),
        "modified_by_ext": _by_ext(modified),
        "deleted_by_ext": _by_ext(deleted),
        "touched": sorted(set(added) | set(modified) | set(deleted)),
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true", help="保留临时出图目录")
    ap.add_argument("--root", default=r"D:\work\wt_out\009r2_selfcheck")
    args = ap.parse_args(argv)

    stamp = time.strftime("%Y%m%d_%H%M%S")
    outdir = os.path.join(args.root, stamp)
    os.makedirs(outdir, exist_ok=False)
    imgdir = os.path.join(outdir, "图")
    os.makedirs(imgdir)

    expect_forms = len(list(forms.all_forms()))
    expect_topics = len(list(forms.topic_forms()))
    registered = {"forms": expect_forms, "topics": expect_topics}

    before = _snapshot(REPO)
    buf = io.StringIO()
    with P.image_dir_scope(imgdir):
        with redirect_stdout(buf):
            rc = selfcheck.main([])
    after = _snapshot(REPO)

    diff = diff_snapshots(before, after)
    text = buf.getvalue()
    lines = text.splitlines()
    ok = sum(1 for l in lines if l.startswith("[OK"))
    warn = sum(1 for l in lines if l.startswith("[WARN"))
    fail = sum(1 for l in lines if l.startswith("[FAIL"))
    produced_files = []
    for _r, _d, fs in os.walk(imgdir):
        produced_files.extend(fs)
    by_ext = _by_ext(produced_files)

    print(text)
    print("隔离目录 :", outdir)
    print("注册形态 : %d（专题 %d）" % (expect_forms, expect_topics))
    print("出图数量 : %d %s" % (len(produced_files), by_ext))
    print("OK/WARN/FAIL : %d/%d/%d" % (ok, warn, fail))
    print("仓库新增/修改/删除 : %d/%d/%d %s"
          % (len(diff["added"]), len(diff["modified"]), len(diff["deleted"]),
             diff["touched"][:5] or "无"))

    report = {
        "run_dir": outdir,
        "image_dir": imgdir,
        "return_code": rc,
        "ok": ok, "warn": warn, "fail": fail,
        "registered_forms": registered,
        "images_produced": len(produced_files),
        "images_by_ext": by_ext,
        "repo_diff": diff,
        "repo_touched": diff["touched"],
        "output": text,
    }
    with open(os.path.join(outdir, "selfcheck_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    if not args.keep:
        shutil.rmtree(imgdir, ignore_errors=True)
    return 0 if rc == 0 and not diff["touched"] else 1


if __name__ == "__main__":
    sys.exit(main())
