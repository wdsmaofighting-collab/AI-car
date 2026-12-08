# -*- coding: utf-8 -*-
"""corp_rank 成片：配音 → 合成 → 封面帧。

复用 `make_week_videos.compose_one`；网格车型卡按行分组落 rows.json sidecar，
走 rows 逐行弹入动效（首帧为完整网格卡）。规格沿用 8.0s / 30fps / 240 帧。
"""
import make_week_videos as V
from core import media


def compose_video(rec, idx, force=False, bgm=None, mode=None):
    bgm = bgm or media.bgm_for(idx, (rec.get("BGM") or "").strip())
    # 有 rows.json sidecar 即走 rows 逐行弹出；mode 显式指定时以指定为准
    return V.compose_one(rec, idx, bgm=bgm, force=force, mode=mode or "rows")
