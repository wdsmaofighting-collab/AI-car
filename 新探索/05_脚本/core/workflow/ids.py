# -*- coding: utf-8 -*-
"""稳定任务 ID：同一期次同一内容只允许存在一个生产任务。

快照重建：排期 CSV 变化后不允许原地改写旧任务的快照，只能用 snapshot 参数
生成一个带快照指纹的新任务 ID（旧任务保持原样，便于审计与回滚）。
"""
import uuid


def content_task_id(period, week, key, snapshot=None):
    raw = "ai-car:content:%s:%s:%s" % (period, week, key)
    if snapshot:
        raw = "%s:snapshot:%s" % (raw, snapshot)
    return uuid.uuid5(uuid.NAMESPACE_URL, raw).hex


def weekly_task_id(period, week, snapshot=None):
    raw = "ai-car:weekly:%s:%s" % (period, week)
    if snapshot:
        raw = "%s:snapshot:%s" % (raw, snapshot)
    return uuid.uuid5(uuid.NAMESPACE_URL, raw).hex
