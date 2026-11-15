# -*- coding: utf-8 -*-
r"""车型对比流水线 · 能力 API

这里是对外可调用的「能力本体」，脚本只是它们的薄壳。
要重做某张图 / 某条视频 / 某个封面，**先查 `06_文档\功能API说明.md`**，直接调这里的函数或 CLI，
不需要读任何脚本源码。

能力一览：
    image.render(rec|key, ...)        出一张对比图
    voice.speak(text, out, ...)       生成配音
    video.compose(...)                把一张图 + 一段配音 + BGM 合成 8 秒成片
    video.compose_one(rec|key, ...)   做成一条完整成片（含配音与封面帧）
    cover.frame(video, out, ...)      抽第 6 秒帧作封面
    cover.to_3x4(...) / cover.card(...) / cover.publish(...)  3:4 版、片头卡、发布版
    pipeline.rebuild(key, what=...)    按台账一条重做全套
"""
from .image import render, render_by_key, list_keys
from .voice import speak, voices
from .video import compose, compose_one, compose_by_key, duration, bgm_tracks, bgm_for
from .cover import frame, to_3x4, card, publish, probe
from .pipeline import rebuild

__all__ = [
    "render", "render_by_key", "list_keys",
    "speak", "voices",
    "compose", "compose_one", "compose_by_key", "duration", "bgm_tracks", "bgm_for",
    "frame", "to_3x4", "card", "publish", "probe",
    "rebuild",
]
