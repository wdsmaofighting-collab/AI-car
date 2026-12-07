# -*- coding: utf-8 -*-
"""review_rank rows 结构化快照：台账存不下 dict 列表，落 json 快照回填。

台账行只存 `rows_ref`（快照文件名）；出图/成片前由 `resolve_rows` 回填。
快照可再生（重新读清单即可），口径同现役 rank 榜单快照缓存。
"""
import json
import os

from core import config as C

SNAP_DIR = os.path.join(C.BASE, "02_参数库", "榜单快照")


def _safe(name):
    return "".join(ch for ch in name if ch.isalnum() or ch in "-_")


def save(rows, date, time, label=""):
    """把榜单行写入快照，返回快照文件名（rows_ref）。"""
    os.makedirs(SNAP_DIR, exist_ok=True)
    fn = "review_rank_%s_%s_%s.json" % (
        _safe(date), _safe(time.replace(":", "")), _safe(label)[:12])
    with open(os.path.join(SNAP_DIR, fn), "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False)
    return fn


def load(rows_ref):
    """按快照文件名读回榜单行；缺失/损坏返回空 list。"""
    if not rows_ref:
        return []
    p = os.path.join(SNAP_DIR, rows_ref)
    if not os.path.exists(p):
        return []
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return []


def resolve_rows(rec):
    """优先用内存 rows；为空则按 rows_ref 读快照回填。"""
    rows = rec.get("rows")
    if rows:
        return rows
    return load(rec.get("rows_ref", ""))
