# -*- coding: utf-8 -*-
"""单车速览专属自检（通用项由 core.gate 统一跑）。"""
import datetime
import os

from forms.single.selector import _parse_date, FRESH_DAYS
from core.data import find_material


def check(rec, prof=None):
    problems = []
    d = _parse_date(rec.get("上市时间", ""))
    today = datetime.date.today()
    if not d or (today - d).days > FRESH_DAYS:
        problems.append("非上市 60 天内新车（%s）" % rec.get("上市时间", ""))

    file_name = (rec.get("file") or "").strip()
    if not find_material(file_name):
        problems.append("素材库匹配不到车图")

    # 字段不超总表、不编数据：渲染层只取总表实有列，空值跳过；此处留口径钩子。
    return problems
