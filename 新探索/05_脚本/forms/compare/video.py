# -*- coding: utf-8 -*-
"""对比族成片：配音 → 合成 → 封面帧。成片本体复用通用 `make_week_videos.compose_one`。"""
import make_week_videos as V
from core import media


def compose_video(rec, idx, force=False, bgm=None, mode=None):
    bgm = bgm or media.bgm_for(idx, (rec.get("BGM") or "").strip())
    return V.compose_one(rec, idx, bgm=bgm, force=force, mode=mode)
