# -*- coding: utf-8 -*-
"""稳定任务 ID：同一期次同一内容只允许存在一个生产任务。"""
import uuid


def content_task_id(period, week, key):
    raw = "ai-car:content:%s:%s:%s" % (period, week, key)
    return uuid.uuid5(uuid.NAMESPACE_URL, raw).hex


def weekly_task_id(period, week):
    raw = "ai-car:weekly:%s:%s" % (period, week)
    return uuid.uuid5(uuid.NAMESPACE_URL, raw).hex
