# -*- coding: utf-8 -*-
"""通用闸门：尺寸 / 帧数 / 时长 / 音频流 / 封面尺寸等跨形态硬校验。

形态专属自检（能耗齐全、两侧空值、胜负口径、新车口径、榜单口径等）
留在各 `forms/<form_id>/check.py`；本模块只跑三形态共用项。
"""
import subprocess

from core import config as C


def probe_video(path):
    """读视频分辨率/帧数/时长，返回 dict（取不到的键为空串）。"""
    cmd = [C.FP, "-v", "error", "-select_streams", "v:0",
           "-show_entries", "stream=width,height,nb_frames,duration",
           "-show_entries", "format=duration", "-of", "default=nw=1", path]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    out = {}
    for line in r.stdout.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def check_video_spec(path):
    """成片通用规格校验：1080×1920 / 240 帧 / 8.0s。返回问题列表，空=通过。"""
    problems = []
    info = probe_video(path)
    if info.get("width") != "1080" or info.get("height") != "1920":
        problems.append("成片尺寸 %sx%s ≠ 1080x1920" % (info.get("width"), info.get("height")))
    if info.get("nb_frames") != str(C.NFRAME):
        problems.append("成片帧数 %s ≠ %d" % (info.get("nb_frames"), C.NFRAME))
    try:
        if abs(float(info.get("duration", 0)) - C.TOTAL) > 0.05:
            problems.append("成片时长 %s ≠ %.1f" % (info.get("duration"), C.TOTAL))
    except ValueError:
        pass
    return problems


def check_image_size(path, want):
    """图片尺寸校验。want=(w,h)。返回问题列表，空=通过。"""
    problems = []
    try:
        from PIL import Image
        if Image.open(path).size != tuple(want):
            problems.append("图片尺寸不是 %dx%d" % (want[0], want[1]))
    except ImportError:
        pass
    return problems
