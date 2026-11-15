# -*- coding: utf-8 -*-
"""合成能力：一张图 + 一段配音 + 一首 BGM → 8 秒成片。

    from api import compose, compose_one
    code, err = compose("图.png", "出.mp4", voice="配音.mp3", bgm="曲.mp3", mode="wipe")
    r = compose_one(rec, index=6, force=True)   # 按台账一条，含配音与封面帧
"""
import random
import os
import sys

_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)

import week_config as C  # noqa: E402
import make_week_videos as V  # noqa: E402
from .image import load_rows, key_of  # noqa: E402


def duration(path):
    """探一段音频/视频的时长（秒）"""
    return V.fp_dur(path)


def bgm_tracks():
    """BGM 曲库清单（绝对路径）"""
    return V.bgm_pool()


def bgm_for(index, name=None):
    """按条号取 BGM；name 非空时按曲目名指定（铁律 49：高端条固定「无人扶我青云志」）"""
    pool = V.bgm_pool()
    if name:
        key = str(name).strip()
        for p in pool:
            stem = os.path.splitext(os.path.basename(p))[0]
            if stem == key or key in stem:
                return p
        print("[!] 指定的 BGM 未找到：%s，退回随机轮询" % key)
    random.seed(C.SEED)
    random.shuffle(pool)
    return pool[index % len(pool)]


def compose(image, out, voice, *, mode="wipe", is_e=False, bgm=None):
    """纯合成，不做配音。返回 (ffmpeg 退出码, 错误尾巴)。

    image : 对比图路径（1080×1920）
    out   : 输出 mp4
    voice : 配音音频路径
    mode  : "wipe" 逐行揭幕 / "drop" 依次弹入
    is_e  : 是否三车版面（决定 drop 的分镜带宽）
    bgm   : BGM 路径，默认取曲库第一首
    成片时长/帧率/语速上限由 week_config 决定，不在这里传。
    """
    bgm = bgm or bgm_for(0)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    return V.build(image, voice, out, V.fp_dur(voice), bgm, mode, is_e)


def compose_one(rec, index=0, bgm=None, force=False, mode=None):
    """做成一条完整成片：配音 → 合成 → 抽封面帧。返回结果 dict。

    rec   : 台账行 dict
    index : 该条在整周里的序号（决定配音音色、尾句、BGM）
    force : True 时即使同名成片已存在也重建（默认存在即复用）
    mode  : None 时按版面随机（E 固定 drop）
    返回 {ok, out, cover, mode, voice_dur, backend, chars, size, bgm, skipped, reason}
    """
    return V.compose_one(rec, index, bgm or bgm_for(index, (rec.get("BGM") or "").strip()), force=force, mode=mode)


def compose_by_key(key, sched=None, force=False, mode=None):
    """按台账 key 做成一条成片（自动定位序号）"""
    for i, rec in enumerate(load_rows(sched)):
        if key_of(rec) == key:
            return compose_one(rec, i, force=force, mode=mode)
    raise KeyError("台账里没有 %s" % key)
