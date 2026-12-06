# -*- coding: utf-8 -*-
"""排期台账自检：文案合规 + 文件落盘 + 命名规范

用法：
    python check_schedule.py            # 本周
    python check_schedule.py --week next
    python check_schedule.py --all      # 两份都查

检查项：
  1 标题 ≤20 字、无标点
  2 短标题 6~16 字符、无标点
  3 配音稿 ≤30 字、无小数价格
  4 描述 2~3 个精准话题
  5 时点必须在 07:00 / 11:00 / 19:00
  6 成片/封面文件存在、命名匹配 日期_HHMM_方式_主题_8s
退出码：0 全部通过；1 有问题（问题逐条打印）
"""
import argparse
import csv
import os
import re
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import week_config as C  # noqa: E402  统一配置

BASE = C.BASE
WEEKS = {
    "this": (C.SCHED, C.OUTDIR),
    "next": (os.path.join(BASE, "02_参数库", "排期台账_下周.csv"),
             os.path.join(BASE, "04_成片", "本周_" + C.NEXT_WEEK)),
}
ALLOWED = set("0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
              "一二三四五六七八九十百千万亿年月日款级对比"
              "万级车型SUVMPV新能源纯电插混燃油轿车背厢销量榜累计半近年个选荣放轩逸朗逸"
              " ")


def allowed_chars(s):
    """只允许中文、数字、字母、空格；榜单标签允许中点 ·"""
    bad = []
    for ch in s:
        if not ("\u4e00" <= ch <= "\u9fff" or ch.isdigit() or ch.isalpha() or ch == " " or ch == "·"):
            bad.append(ch)
    return bad


def check_week(tag):
    sched, out = WEEKS[tag]
    rows = list(csv.DictReader(open(sched, encoding="utf-8-sig")))
    cov = os.path.join(out, "_封面")
    probs = []

    for r in rows:
        key = "%s %s %s" % (r["日期"], r.get("时点"), r.get("对比方式"))
        title = (r.get("标题") or "").strip()
        short = (r.get("短标题") or "").strip()
        vo = (r.get("配音") or "").strip()
        desc = (r.get("描述") or "").strip()
        tp = (r.get("时点") or "").strip()

        if tp not in ("07:00", "11:00", "19:00"):
            probs.append("%s 时点不合规：%s" % (key, tp))
        if len(title) > 20:
            probs.append("%s 标题超 20 字（%d）" % (key, len(title)))
        if title and allowed_chars(title):
            probs.append("%s 标题含标点：%s" % (key, "".join(allowed_chars(title))))
        if short and not (6 <= len(short) <= 16):
            probs.append("%s 短标题 %d 字，超 6~16" % (key, len(short)))
        if short and allowed_chars(short):
            probs.append("%s 短标题含标点：%s" % (key, "".join(allowed_chars(short))))
        if vo:
            if len(vo) > 30:
                probs.append("%s 配音稿 %d 字，超 30（8 秒上限）" % (key, len(vo)))
            if re.search(r"\d+\.\d+\s*万", vo):
                probs.append("%s 配音稿含小数价格" % key)
        if desc:
            n = len([t for t in desc.split("#")[1:] if t.strip()])
            if not (2 <= n <= 3):
                probs.append("%s 描述话题 %d 个，要求 2~3" % (key, n))

        vname = (r.get("视频文件名") or "").strip()
        if vname:
            if not re.match(r"^\d{4}-\d{2}-\d{2}_\d{4}_[A-Za-z]+_", vname):
                probs.append("%s 成片命名不合规：%s" % (key, vname))
            if not vname.endswith("_8s.mp4"):
                probs.append("%s 成片名未以 _8s.mp4 结尾：%s" % (key, vname))
            vpath = os.path.join(out, vname)
            cpath = os.path.join(cov, vname.replace("_8s.mp4", "_封面.png"))
            if not os.path.exists(vpath):
                probs.append("%s 成片缺失：%s" % (key, vname))
            if os.path.isdir(out) and os.path.exists(vpath) and not os.path.exists(cpath):
                probs.append("%s 封面缺失：%s" % (key, os.path.basename(cpath)))

    print("== %s：%d 条，问题 %d 项 ==" % (tag, len(rows), len(probs)))
    for p in probs:
        print("  ! " + p)
    return probs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--week", choices=["this", "next"], default="this")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    tags = ["this", "next"] if a.all else [a.week]
    total = 0
    for t in tags:
        total += len(check_week(t))
    print("合计问题 %d 项" % total)
    sys.exit(1 if total else 0)


if __name__ == "__main__":
    main()
