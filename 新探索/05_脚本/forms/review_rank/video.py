# -*- coding: utf-8 -*-
"""review_rank 成片：配音 → 合成 → 封面帧，复用现役周成片链路。"""
import make_week_videos as V
from core import media


def compose_video(rec, idx, force=False, bgm=None, mode=None):
    bgm = bgm or media.bgm_for(idx, (rec.get("BGM") or "").strip())
    return V.compose_one(rec, idx, bgm=bgm, force=force, mode=mode or "wipe")
