# -*- coding: utf-8 -*-
"""单车速览选题：60 天新车筛选 + 新图校验 + 缺料清单（铁律 69）。

本期离线链路：先从总表筛「上市时间 ≤60 天 + 素材库已有车图」的候选；
联网新车参数/车图采集属第二步，未建采集前缺料车不凑数。
"""
import datetime

from core.data import load_master_rows, find_material

FRESH_DAYS = 60


def _parse_date(s):
    try:
        return datetime.date.fromisoformat((s or "")[:10])
    except ValueError:
        return None


def fresh_cars(today=None):
    """近 60 天上市车系：车名 -> 首条总表行。"""
    today = today or datetime.date.today()
    cutoff = today - datetime.timedelta(days=FRESH_DAYS)
    fresh = {}
    for r in load_master_rows():
        d = _parse_date(r.get("上市时间"))
        if d and d >= cutoff:
            fresh.setdefault(r["car"], r)
    return fresh


def candidates(used=None, today=None):
    """分两类返回：(可用候选 list[总表行], 缺料清单 list[dict])。

    缺料 = 有参数但素材库匹配不到车图；这类不进排期，转人工补料。
    """
    used = used or set()
    fresh = fresh_cars(today)
    ok, missing = [], []
    for car, r in fresh.items():
        if car in used:
            continue
        mat = find_material(r.get("file", ""))
        if mat is not None:
            ok.append(r)
        else:
            missing.append({"car": car, "上市时间": r.get("上市时间", ""), "reason": "无车图"})
    return ok, missing
