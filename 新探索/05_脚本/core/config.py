# -*- coding: utf-8 -*-
"""跨形态配置真源入口。

现役配置仍由 `week_config.py` 维护（路径/时长/帧率/封面帧/音色/BGM 目录等），
本模块做统一对外再暴露，避免形态插件各自直接 import week_config。
换周只改环境变量或 week_config，不在插件里硬编码路径。
"""
import os
from pathlib import Path

import week_config as _C  # noqa: F401

# 显式再暴露常用常量与函数
BASE = _C.BASE
PERIOD = _C.PERIOD
WEEK = _C.WEEK
NEXT_WEEK = _C.NEXT_WEEK
SCHED = _C.SCHED
MASTER = _C.MASTER
IMGDIR = _C.IMGDIR
OUTDIR = _C.OUTDIR
AUDDIR = _C.AUDDIR
COVDIR = _C.COVDIR
PUBDIR = _C.PUBDIR
BAKDIR = _C.BAKDIR

FF = _C.FF
FP = _C.FP
BGM_DIR = _C.BGM_DIR
JIANYING_SKILL = _C.JIANYING_SKILL

TOTAL = _C.TOTAL
FPS = _C.FPS
NFRAME = _C.NFRAME
LEAD = _C.LEAD
MAXVO = _C.MAXVO
COVER_AT = _C.COVER_AT
CARD_LEAD = _C.CARD_LEAD

SEED = _C.SEED
SPEAKERS = _C.SPEAKERS
SPEAKER_FALLBACK = _C.SPEAKER_FALLBACK
SPEAKER_MODE = _C.SPEAKER_MODE

speaker_for = _C.speaker_for
ensure_dirs = _C.ensure_dirs


def runtime_dir():
    """任务运行时目录：报告/日志等落到 Git 工作区之外。"""
    override = os.environ.get("AI_CAR_RUNTIME_DIR", "").strip()
    if override:
        return os.path.abspath(os.path.expanduser(override))
    return str(Path.home() / ".ai-car" / "runtime")


def task_report_path(task_id, name):
    """任务专属报告路径：绝不写进仓库工作区，也不覆盖受跟踪文件。"""
    if not task_id:
        raise ValueError("task_id 不能为空")
    safe = "".join(ch for ch in str(task_id) if ch.isalnum() or ch in "-_")
    if not safe or safe != str(task_id):
        # 不做静默改名：不合法的 task_id 一律拒绝，避免报告落到预期之外的目录。
        raise ValueError("task_id 不合法：%r" % (task_id,))
    return os.path.join(runtime_dir(), "reports", safe, name)
