# -*- coding: utf-8 -*-
"""对图能力：出一张形态图。

    from api import render, render_by_key
    path = render(rec)                       # 用台账行
    path = render_by_key("2026-11-15_0700")  # 用 key

形态分发：台账行 `形态` 字段决定走哪个插件；缺省按 compare（旧行为不变，铁律 68）。
"""
import csv
import json
import os
import sys

_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)

import week_config as C  # noqa: E402
import forms  # noqa: E402
from core.paths import (  # noqa: E402
    ImageTargetExists, image_dir_scope, settle_target,
)


def _settle(path, out_name=None, imgdir=None):
    """把脚本落盘的名字改成调用方要的名字（台账「成图」列就是唯一真源）

    目标已存在则抛 ImageTargetExists（fail closed），不做覆盖、不删旧文件。
    改名走硬链接/独占复制，不用可覆盖既有文件的 os.replace。
    """
    if not out_name or os.path.basename(path) == out_name:
        return path
    target_dir = imgdir or os.path.dirname(path) or C.IMGDIR
    dst = settle_target(path, os.path.join(target_dir, out_name))
    # 逐行动效的 sidecar 跟着改名，否则视频层按新名找不到行坐标，只能整图揭幕
    side_src = os.path.splitext(path)[0] + ".rows.json"
    side_dst = os.path.splitext(dst)[0] + ".rows.json"
    if os.path.exists(side_src) and os.path.abspath(side_src) != os.path.abspath(side_dst):
        try:
            settle_target(side_src, side_dst)
        except ImageTargetExists:
            # sidecar 冲突不影响主图；保留旧 sidecar，只记录不覆盖
            pass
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


def render(rec, mode=None, out_name=None, idx=None, imgdir=None):
    """出一条形态图，返回绝对路径。

    rec      : 台账行 dict
    mode     : 旧口径对比方式（A/C/D/E/G），由 compare 插件内部使用
    out_name : 指定落盘文件名（台账「成图」列），默认按脚本规则命名
    idx      : 变体序号；不给则按台账行序号定位
    imgdir   : 本次出图的目标目录（绝对路径）。任务工作流传任务冻结目录；
               省略时回落到 C.IMGDIR，仅用于无任务上下文的临时调用。
    """
    if idx is None:
        idx = _index_of(rec)
    if imgdir:
        # 用作用域声明目标目录，避免临时改全局配置造成并发串扰。
        with image_dir_scope(os.path.abspath(imgdir)):
            path = _form_of(rec).render(rec, idx)
    else:
        path = _form_of(rec).render(rec, idx)
    return _settle(path, out_name or rec.get("成图"), imgdir)


# 台账把这些字段写成 JSON 串（rows/items 是渲染用的结构化数据，left/right 是双栏卡），
# 回读时必须还原成 list/dict，否则插件把字符串当字典用会直接 AttributeError。
JSON_COLS = ("rows", "items", "left", "right", "xs", "series", "cols", "notes",
             "槽位", "品牌们", "members", "参数", "color")


def _deep(o):
    """PIL 只认 int / tuple 颜色，JSON 里的 [r,g,b] 要还原成 tuple。"""
    if isinstance(o, dict):
        c = o.get("color")
        if isinstance(c, (list, tuple)) and len(c) == 3:
            o["color"] = tuple(c)
        for v in o.values():
            _deep(v)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            if isinstance(v, list) and len(v) == 3 and all(isinstance(x, int) for x in v):
                o[i] = tuple(v)          # notes 里存的是 (文字, (r,g,b))
            else:
                _deep(v)
    return o


def _revive(r):
    for k in JSON_COLS:
        v = r.get(k)
        if isinstance(v, str) and v[:1] in ("[", "{"):
            try:
                r[k] = json.loads(v)
            except ValueError:
                pass
    return _deep(r)


def load_rows(sched=None):
    sched = sched or C.SCHED
    with open(sched, encoding="utf-8-sig") as f:
        return [_revive(dict(r)) for r in csv.DictReader(f)]


def key_of(rec):
    return "%s_%s" % (rec["日期"], rec["时点"].replace(":", ""))


def list_keys(sched=None):
    return [key_of(r) for r in load_rows(sched)]


def render_by_key(key, sched=None, mode=None, imgdir=None):
    """按台账 key（如 2026-11-15_0700）出图"""
    for i, rec in enumerate(load_rows(sched)):
        if key_of(rec) == key:
            return render(rec, mode=mode, idx=i, imgdir=imgdir)
    raise KeyError("台账里没有 %s" % key)
