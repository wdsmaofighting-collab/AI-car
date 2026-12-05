# -*- coding: utf-8 -*-
"""合成能力：一张图 + 一段配音 + 一首 BGM → 8 秒成片。

    from api import compose, compose_one
    code, err = compose("图.png", "出.mp4", voice="配音.mp3", bgm="曲.mp3", mode="wipe")
    r = compose_one(rec, index=6, force=True)   # 按台账一条，含配音与封面帧

形态分发：台账行 `形态` 字段决定走哪个插件；缺省 compare（旧行为不变，铁律 68）。
"""
import os
import sys

_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)

import week_config as C  # noqa: E402
import forms  # noqa: E402
from core import media  # noqa: E402
from .image import load_rows, key_of  # noqa: E402


def duration(path):
    """探一段音频/视频的时长（秒）"""
    return media.duration(path)


def bgm_tracks():
    """BGM 曲库清单（绝对路径）"""
    return media.bgm_pool()


def bgm_for(index, name=None):
    """按条号取 BGM；name 非空按曲目名指定（铁律 49）"""
    return media.bgm_for(index, name)


def compose(image, out, voice, *, mode="wipe", is_e=False, bgm=None):
    """纯合成，不做配音。返回 (ffmpeg 退出码, 错误尾巴)。"""
    return media.compose(image, out, voice, mode=mode, is_e=is_e, bgm=bgm)


def _form_of(rec):
    return forms.get_form((rec.get("形态") or "compare").strip().lower())


def compose_one(rec, index=0, bgm=None, force=False, mode=None):
    """做成一条完整成片：配音 → 合成 → 抽封面帧。返回结果 dict。"""
    return _form_of(rec).compose_video(
        rec, index, force=force, bgm=bgm or bgm_for(index, (rec.get("BGM") or "").strip()), mode=mode)


def compose_by_key(key, sched=None, force=False, mode=None):
    """按台账 key 做成一条成片（自动定位序号）"""
    for i, rec in enumerate(load_rows(sched)):
        if key_of(rec) == key:
            return compose_one(rec, i, force=force, mode=mode)
    raise KeyError("台账里没有 %s" % key)
