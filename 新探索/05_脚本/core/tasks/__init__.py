# -*- coding: utf-8 -*-
"""AI评车 2.0 本地任务中心。

仅使用 Python 标准库；任务数据库默认保存在用户目录，不写入 Git 工作区。
"""
from core.tasks.store import TaskStore, default_db_path

__all__ = ["TaskStore", "default_db_path"]
