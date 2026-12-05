# -*- coding: utf-8 -*-
"""对图能力：出一张形态图。

    from api import render, render_by_key
    path = render(rec)                       # 用台账行
    path = render_by_key("2026-11-15_0700")  # 用 key

形态分发：台账行 `形态` 字段决定走哪个插件；缺省按 compare（旧行为不变，铁律 68）。
"""
import csv
import os
import sys

_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)

import week_config as C  # noqa: E402
import forms  # noqa: E402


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


def _form_of(rec):
    return forms.get_form((rec.get("形态") or "compare").strip().lower())


def render(rec, mode=None, out_name=None, idx=None):
    """出一条形态图，返回绝对路径。

    rec      : 台账行 dict
    mode     : 旧口径对比方式（A/C/D/E/G），由 compare 插件内部使用
    out_name : 指定落盘文件名（台账「成图」列），默认按脚本规则命名
    idx      : 变体序号；不给则按台账行序号定位
    """
    if idx is None:
        idx = _index_of(rec)
    path = _form_of(rec).render(rec, idx)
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
