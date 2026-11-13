# -*- coding: utf-8 -*-
r"""单条重做 CLI（薄壳：只解析参数，能力全在 05_脚本\api\）

用法：
  python rebuild_one.py --list                       # 列出本周台账里所有可选 key
  python rebuild_one.py --key 2026-11-15_0700        # 重做这一条全套（图→成片→封面→发布版→自检）
  python rebuild_one.py --date 2026-11-15 --time 07:00
  python rebuild_one.py --key 2026-11-15_0700 --what img,cover
  python rebuild_one.py --key 2026-11-15_0700 --no-backup    # 不做旧物料备份（默认备份）
  python rebuild_one.py --key 2026-11-15_0700 --dry          # 只打印计划

同样的能力可以直接在代码里调，不用起进程：
  from api import pipeline
  pipeline.rebuild("2026-11-15_0700")
"""
import argparse
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from api import image, pipeline  # noqa: E402
from api.pipeline import STEPS  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="单条重做：按台账 key 一键出全套")
    ap.add_argument("--list", action="store_true", help="列出本周所有可选 key")
    ap.add_argument("--key", default="", help="形如 2026-11-15_0700")
    ap.add_argument("--date", default="")
    ap.add_argument("--time", default="")
    ap.add_argument("--what", default=",".join(STEPS), help="逗号分隔：img,video,cover,pub,check")
    ap.add_argument("--no-backup", action="store_true", help="不备份旧物料（默认备份）")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()

    if a.list:
        rows = image.load_rows()
        print("本周可选 key（台账 %d 条）：" % len(rows))
        for r in rows:
            print("  %-18s %s  %s" % (image.key_of(r), r.get("对比方式"), r.get("短标题")))
        return

    if not a.key and not (a.date and a.time):
        raise SystemExit("需给 --key 或 --date + --time；--list 可查看")

    r = pipeline.rebuild(
        key=a.key, date=a.date, tm=a.time,
        what=[s.strip() for s in a.what.split(",") if s.strip()],
        backup=not a.no_backup, dry=a.dry,
    )
    if not r.get("ok"):
        sys.exit(2)


if __name__ == "__main__":
    main()
