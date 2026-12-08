# -*- coding: utf-8 -*-
"""榜单/车型明细结构化快照：CSV 台账存不下 dict 列表，落 json 快照回填。

台账行只存 `rows_ref`（快照文件名）；出图/成片前由 resolve 回填。
快照可再生（重跑总表聚合即可），不入库，口径同 rank_images 缓存。
"""
import json
import os

from core import config as C

SNAP_DIR = os.path.join(C.BASE, "02_参数库", "集团榜快照")


def _safe(name):
    return "".join(ch for ch in name if ch.isalnum() or ch in "-_")


def save(rows, items, date, time, label=""):
    """把榜单行 / 车型明细写入快照，返回快照文件名（rows_ref）。"""
    os.makedirs(SNAP_DIR, exist_ok=True)
    fn = "%s_%s_%s.json" % (_safe(date), _safe(time.replace(":", "")), _safe(label)[:12])
    with open(os.path.join(SNAP_DIR, fn), "w", encoding="utf-8") as f:
        json.dump({"rows": rows or [], "items": items or []}, f, ensure_ascii=False)
    return fn


def load(rows_ref):
    """按快照文件名读回；缺失/损坏返回空 dict。"""
    if not rows_ref:
        return {"rows": [], "items": []}
    p = os.path.join(SNAP_DIR, rows_ref)
    if not os.path.exists(p):
        return {"rows": [], "items": []}
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {"rows": [], "items": []}


def resolve(rec):
    """优先用内存 rows/items；为空则按 rows_ref 读快照回填。"""
    if rec.get("rows") is not None or rec.get("items") is not None:
        return {"rows": rec.get("rows") or [], "items": rec.get("items") or []}
    return load(rec.get("rows_ref", ""))
