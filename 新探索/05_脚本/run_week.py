# -*- coding: utf-8 -*-
r"""一周流水线一键串跑

固定顺序调用子脚本，**任一步失败立即停止**，不静默继续、不吞错误码。

用法：
  python run_week.py --dry                # 只打印将要执行的命令
  python run_week.py                      # 全跑：出图 → 成片 → 封面 → 发布版 → 清单 → 自检
  python run_week.py --from 03            # 从「封面」开始
  python run_week.py --only 05            # 只跑「发布清单」
  python run_week.py --skip 02            # 跳过成片（复用已有视频）
"""
import argparse
import os
import subprocess
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import week_config as C  # noqa: E402  统一配置

BASE = C.BASE
SCRIPTS = os.path.join(BASE, "05_脚本")
PY = os.environ.get("CAR_PY") or os.path.join(os.path.dirname(BASE), ".venv", "Scripts", "python.exe")

# (编号, 名称, 脚本, 附加参数)
STEPS = [
    ("01", "出图",   "gen_schedule_images.py", []),
    ("02", "成片",   "make_week_videos.py", []),
    ("03", "封面",   "make_covers.py", ["--time", "%.1f" % C.COVER_AT, "--also-3x4"]),
    ("04", "发布版", "make_video_cover.py", []),
    ("05", "清单",   "make_publish_sheet.py", []),
    ("06", "自检",   "check_schedule.py", ["--all"]),
]


def run(step, dry):
    sid, name, script, extra = step
    cmd = [PY, os.path.join(SCRIPTS, script)] + extra
    print("\n[%s] %s  →  %s" % (sid, name, " ".join(os.path.basename(x) if i < 2 else x for i, x in enumerate(cmd))))
    if dry:
        return True
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    r = subprocess.run(cmd, env=env, cwd=BASE)
    if r.returncode != 0:
        print("\n[STOP] 第 %s 步「%s」退出码 %d，后续步骤不再执行。" % (sid, name, r.returncode))
        return False
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--from", dest="frm", default="")
    ap.add_argument("--only", default="")
    ap.add_argument("--skip", default="", help="逗号分隔的步骤编号")
    a = ap.parse_args()

    if not os.path.exists(PY):
        print("找不到虚拟环境 Python：%s" % PY)
        return 2

    skips = [s.strip() for s in a.skip.split(",") if s.strip()]
    selected = []
    started = not a.frm
    for st in STEPS:
        sid = st[0]
        if a.only and sid != a.only:
            continue
        if not a.only and a.frm and not started:
            if sid != a.frm:
                continue
            started = True
        if sid in skips:
            print("[跳过] %s %s" % (sid, st[1]))
            continue
        selected.append(st)

    if not selected:
        print("没有选中任何步骤（检查 --from / --only / --skip）")
        return 1

    print("=" * 58)
    print("本周流水线：%d 步  %s" % (len(selected), "（dry 模式，不执行）" if a.dry else ""))
    print("=" * 58)

    for st in selected:
        if not run(st, a.dry):
            return 1

    print("\n" + "=" * 58)
    print("全部完成。" if not a.dry else "dry 结束，未执行任何步骤。")
    print("=" * 58)
    return 0


if __name__ == "__main__":
    sys.exit(main())
