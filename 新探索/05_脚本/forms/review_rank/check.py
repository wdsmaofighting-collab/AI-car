# -*- coding: utf-8 -*-
"""review_rank 专属自检（通用项由 core.gate / check_schedule 统一跑）。"""
from forms.review_rank import snapshot, selector


def check(rec, prof=None):
    problems = []
    rows = snapshot.resolve_rows(rec)
    if not (selector.MIN_ROWS <= len(rows) <= selector.MAX_ROWS):
        problems.append("榜单行数 %d，要求 %d~%d 行" % (len(rows), selector.MIN_ROWS, selector.MAX_ROWS))
    if not rec.get("数据批次"):
        problems.append("未标注测评批次年份")

    mode = rec.get("切面") or "综合"
    if mode not in selector.MODES:
        problems.append("切面非法：%s" % mode)

    for r in rows:
        if r.get("score_rate") is None:
            problems.append("%s 缺综合得分率" % r.get("series", "?"))
        if r.get("img_status") == "缺图":
            problems.append("%s 仍为缺图，不应入片" % r.get("series", "?"))

    # 单项榜：冠军行对应分项得分不能为空，否则口播无指标可取
    if mode != "综合" and rows:
        field = selector.PART_FIELD.get(mode)
        if field and rows[0].get(field) is None:
            problems.append("冠军 %s 缺%s分项得分" % (rows[0].get("series", "?"), mode))
    return problems
