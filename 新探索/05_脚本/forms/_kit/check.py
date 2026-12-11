# -*- coding: utf-8 -*-
"""_kit.check —— 通用自检：数据饱满度 + 合规底线。

每期出图前后都跑一次，替代各形态各写一份 check。
"""
from .text import BANNED_WORDS


def density(rows, min_rows=8, min_fill=0.85):
    """数据饱满度：行数够不够、非空单元格占比。返回问题列表。"""
    problems = []
    if len(rows) < min_rows:
        problems.append("行数 %d < %d，图片会有空洞" % (len(rows), min_rows))
    if not rows:
        return problems
    cells = filled = 0
    for r in rows:
        vals = r.get("vals")
        fields = vals if isinstance(vals, (list, tuple)) else list(r.values())
        for v in fields:
            cells += 1
            if v not in (None, "", "—", "NA"):
                filled += 1
    rate = filled / cells if cells else 0
    if rate < min_fill:
        problems.append("关键字段填充率 %.0f%% < %.0f%%，存在明显缺失" % (rate * 100, min_fill * 100))
    return problems


def banned(strings):
    hits = []
    for s in strings:
        for w in BANNED_WORDS:
            if w and w in (s or ""):
                hits.append("违禁表述「%s」出现于：%s" % (w, s))
    return hits


def footprint(notes):
    """脚注合规：必须带数据源、必须带待核验。"""
    joined = "".join(notes)
    problems = []
    if "数据源" not in joined and "来源" not in joined:
        problems.append("脚注缺数据源")
    if "待核验" not in joined and "禁止发布" not in joined:
        problems.append("脚注缺核验标注")
    return problems


def run(rows, notes=(), min_rows=8, min_fill=0.85, texts=()):
    return (density(rows, min_rows, min_fill)
            + banned(list(texts) + list(notes))
            + footprint(notes))