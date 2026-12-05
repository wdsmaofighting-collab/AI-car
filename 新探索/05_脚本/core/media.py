# -*- coding: utf-8 -*-
"""媒体合成层：图 + 配音 + BGM → 成片；封面帧 / 3:4 / 片头卡 / 探测。

底层复用现役脚本与 short-video-kit 通用能力，不在此重写 ffmpeg 模板。
"""
import os
import random

from core import config as C
import make_week_videos as _V
import make_covers as _MC
import make_video_cover as _MV


def bgm_pool():
    """BGM 曲库清单（绝对路径）。"""
    return _V.bgm_pool()


def bgm_for(index, name=None):
    """按条号取 BGM；name 非空按曲目名指定（高端条固定「无人扶我青云志」，铁律 49）。"""
    pool = bgm_pool()
    if name:
        key = str(name).strip()
        for p in pool:
            stem = os.path.splitext(os.path.basename(p))[0]
            if stem == key or key in stem:
                return p
        print("[!] 指定 BGM 未找到：%s，退回随机轮询" % key)
    random.seed(C.SEED)
    random.shuffle(pool)
    return pool[index % len(pool)]


def compose(image, out, voice, *, mode="wipe", is_e=False, bgm=None):
    """纯合成（不做配音）。返回 (ffmpeg 退出码, 错误尾巴)。"""
    bgm = bgm or bgm_for(0)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    return _V.build(image, voice, out, _V.fp_dur(voice), bgm, mode, is_e)


def frame(video, out, t=None):
    """从成片抽第 t 秒帧作封面，默认 C.COVER_AT（6.0s，铁律 28）。返回 (ok, 错误)。"""
    t = C.COVER_AT if t is None else t
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    return _MC.extract_frame(video, out, t)


def to_3x4(src, dst, w=1080, h=1440):
    """竖屏 3:4 版（视频号卡片用），返回文件字节数。"""
    return _MC.make_3x4(src, dst, w, h)


def card(png3x4, out):
    """生成片头卡片（1080×1920）。返回卡片路径。"""
    return _MV.make_card(png3x4, out)


def publish(video, card_path, out, lead=None):
    """合成发布版：片头卡 lead 秒 + 原 8 秒正片。返回 (路径, 错误)。"""
    lead = C.CARD_LEAD if lead is None else lead
    return _MV.build(video, card_path, out, lead)


def probe(path):
    """读分辨率/帧数/时长，一行字符串。"""
    return _MV.probe(path)


def duration(path):
    """探一段音频/视频时长（秒）。"""
    return _V.fp_dur(path)
