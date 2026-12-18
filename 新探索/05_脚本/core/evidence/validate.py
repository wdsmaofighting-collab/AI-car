# -*- coding: utf-8 -*-
"""证据记录的最小字段与发布资格校验。"""
REQUIRED_FIELDS = ("metric", "source_ref", "observed_at", "status")
ALLOWED_STATUSES = ("verified", "provisional", "conflict", "rejected")


def validate_evidence(record):
    """返回问题列表；不猜测、不补齐缺失来源或统计口径。"""
    problems = []
    if not isinstance(record, dict):
        return ["证据记录必须是 object"]
    for key in REQUIRED_FIELDS:
        if record.get(key) in (None, ""):
            problems.append("缺少必填字段：%s" % key)
    if record.get("status") not in ALLOWED_STATUSES:
        problems.append("证据状态无效：%s" % record.get("status"))
    if record.get("period") and not record.get("definition"):
        problems.append("有统计周期但缺少统计口径 definition")
    return problems


def require_publishable_evidence(records):
    """无证据、缺字段、临时数据或冲突数据均不得进入自动发布队列。"""
    problems = []
    if not records:
        return ["没有可追溯的数据证据"]
    for index, record in enumerate(records, 1):
        for problem in validate_evidence(record):
            problems.append("证据 #%d：%s" % (index, problem))
        if not isinstance(record, dict):
            continue
        if record.get("status") != "verified":
            problems.append(
                "证据 #%d 状态为 %s，不能自动发布" %
                (index, record.get("status"))
            )
    return problems
