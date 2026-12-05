# -*- coding: utf-8 -*-
"""跨形态配置真源入口。

现役配置仍由 `week_config.py` 维护（路径/时长/帧率/封面帧/音色/BGM 目录等），
本模块做统一对外再暴露，避免形态插件各自直接 import week_config。
换周只改环境变量或 week_config，不在插件里硬编码路径。
"""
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
