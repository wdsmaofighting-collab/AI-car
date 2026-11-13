# -*- coding: utf-8 -*-
"""封面与发布版能力。

    from api import cover
    cover.frame("成片.mp4", "封面.png")          # 第 6.0 秒帧
    cover.to_3x4("封面.png", "封面3x4.png")      # 1080×1440
    cover.card("封面3x4.png", "卡片.png")        # 片头封面卡 1080×1920
    cover.publish("成片.mp4", "卡片.png", "发布版.mp4")  # 0.3s 卡 + 8s 正片
"""
import os
import sys

_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)

import week_config as C  # noqa: E402
import make_covers as MC  # noqa: E402
import make_video_cover as MV  # noqa: E402


def frame(video, out, t=None):
    """从成片抽一帧作封面。t 默认 C.COVER_AT（6.0 秒，铁律 28）。返回 (ok, 错误)。"""
    t = C.COVER_AT if t is None else t
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    return MC.extract_frame(video, out, t)


def to_3x4(src, dst, w=1080, h=1440):
    """竖屏 3:4 版（视频号卡片用），返回文件字节数。"""
    return MC.make_3x4(src, dst, w, h)


def card(png3x4, out):
    """生成片头卡片（1080×1920，含标题与水印）。返回卡片路径。"""
    return MV.make_card(png3x4, out)


def publish(video, card_path, out, lead=None):
    """合成发布版：片头卡 lead 秒 + 原 8 秒正片。返回 (路径, 错误)。"""
    lead = C.CARD_LEAD if lead is None else lead
    return MV.build(video, card_path, out, lead)


def probe(path):
    """读分辨率/帧数/时长，一行字符串。"""
    return MV.probe(path)
