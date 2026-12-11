# -*- coding: utf-8 -*-
"""review_rank 成片：图由 render 出好，文案与合成走 _kit（≤10 秒 / 动效轮换 / BGM 分派）。

回退：AI_CAR_LEGACY_VIDEO=1 时用旧 8 秒固定链路。
"""
import os

import make_week_videos as V
from core import media

from forms._kit import video_kit

_LEGACY = os.environ.get("AI_CAR_LEGACY_VIDEO", "") == "1"


def compose_video(rec, idx, force=False, bgm=None, mode=None):
    if _LEGACY:
        bgm = bgm or media.bgm_for(idx, (rec.get("BGM") or "").strip())
        return V.compose_one(rec, idx, bgm=bgm, force=force, mode=mode or "wipe")
    return video_kit.compose_by_rec("review_rank", rec, idx, force=force, bgm=bgm, mode=mode)
