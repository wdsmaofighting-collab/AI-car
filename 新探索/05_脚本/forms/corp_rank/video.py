# -*- coding: utf-8 -*-
"""corp_rank 成片：网格车型卡/品牌树由图出好，文案与合成走 _kit。

原来走 rows 逐行弹入（8.0s 固定）；现在按配音时长定片长、动效按 idx 轮换。
回退：AI_CAR_LEGACY_VIDEO=1 时用旧 rows / 8 秒链路。
"""
import os

import make_week_videos as V
from core import media

from forms._kit import video_kit

_LEGACY = os.environ.get("AI_CAR_LEGACY_VIDEO", "") == "1"


def compose_video(rec, idx, force=False, bgm=None, mode=None):
    if _LEGACY:
        bgm = bgm or media.bgm_for(idx, (rec.get("BGM") or "").strip())
        return V.compose_one(rec, idx, bgm=bgm, force=force, mode=mode or "rows")
    return video_kit.compose_by_rec("corp_rank", rec, idx, force=force, bgm=bgm, mode=mode)
