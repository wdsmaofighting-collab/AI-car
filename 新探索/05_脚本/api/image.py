# -*- coding: utf-8 -*-
"""对图能力：出一张对比图。

    from api import render, render_by_key
    path = render(rec)                       # 用台账行
    path = render_by_key("2026-11-15_0700")  # 用 key
"""
import csv
import os
import sys

_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)

import week_config as C  # noqa: E402
import gen_schedule_images as G  # noqa: E402

_DRAW = {"A": G.draw_pair, "C": G.draw_pair, "G": G.draw_pair, "D": None, "E": None}


def _settle(path, out_name):
    """把脚本落盘的名字改成调用方要的名字（台账「成图」列就是唯一真源）"""
    if not out_name or os.path.basename(path) == out_name:
        return path
    dst = os.path.join(C.IMGDIR, out_name)
    os.replace(path, dst)
    return dst


def _index_of(rec):
    """单条出图时按台账序号定位变体；定位不到退回 0（原配主题/核心集）"""
    k = key_of(rec)
    for i, r in enumerate(load_rows()):
        if key_of(r) == k:
            return i
    return 0


def render(rec, mode=None, out_name=None, idx=None):
    """出一条对比图，返回绝对路径。

    rec      : 台账行 dict，至少含 日期/时点/对比方式/车A/车B
    mode     : "A"/"C"/"D"/"E"/"G"，默认取 rec["对比方式"]
    out_name : 指定落盘文件名（如台账「成图」列），默认按脚本规则命名
    idx      : 变体序号（主题/色条/指标集轮换用）；不给则按台账行序号定位
    """
    mode = (mode or rec.get("对比方式") or "").strip().upper()
    if idx is None:
        idx = _index_of(rec)
    if mode == "D":
        res = G.draw_D(rec)
    elif mode == "E":
        res = G.draw_E(rec, idx)
    elif mode in ("A", "C", "G"):
        res = G.draw_pair(rec, mode, idx)
    else:
        raise ValueError("未知对比方式：%r" % mode)
    path = res[0] if isinstance(res, (tuple, list)) else res
    return _settle(path, out_name or rec.get("成图"))


def load_rows(sched=None):
    sched = sched or C.SCHED
    return list(csv.DictReader(open(sched, encoding="utf-8-sig")))


def key_of(rec):
    return "%s_%s" % (rec["日期"], rec["时点"].replace(":", ""))


def list_keys(sched=None):
    return [key_of(r) for r in load_rows(sched)]


def render_by_key(key, sched=None, mode=None):
    """按台账 key（如 2026-11-15_0700）出图"""
    for i, rec in enumerate(load_rows(sched)):
        if key_of(rec) == key:
            return render(rec, mode=mode, idx=i)
    raise KeyError("台账里没有 %s" % key)
