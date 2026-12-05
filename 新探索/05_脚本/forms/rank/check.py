# -*- coding: utf-8 -*-
"""销量榜专属自检（通用项由 core.gate 统一跑）。"""
from forms.rank import selector, snapshot


def check(rec, prof=None):
    problems = []
    rows = snapshot.resolve_rows(rec)
    if not (5 <= len(rows) <= 10):
        problems.append("榜单行数 %d，要求 5~10 行" % len(rows))
    if not rec.get("数据月份"):
        problems.append("未标注数据月份")
    month = rec.get("数据月份") or rec.get("月份参数") or "500"
    ok, reason = selector.check_timeliness(month)
    if not ok:
        problems.append(reason)
    return problems
