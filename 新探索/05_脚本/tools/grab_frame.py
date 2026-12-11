# -*- coding: utf-8 -*-
"""从 mp4 里按帧号精确取一帧（-ss 会落到关键帧，这里用 rawvideo 逐帧读）。

用法：python _grab.py <mp4> <帧号> <输出png>
"""
import subprocess
import sys

import core.config as C
from PIL import Image


def grab(mp4, n, out, w=1080, h=1920):
    p = subprocess.Popen(
        [C.FF, "-v", "error", "-i", mp4, "-vf", "format=rgb24",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        stdout=subprocess.PIPE)
    size = w * h * 3
    got = None
    for i in range(n + 1):
        buf = p.stdout.read(size)
        if len(buf) < size:
            break
        if i == n:
            got = buf
    p.kill()
    if not got:
        print("帧号超出范围")
        return False
    Image.frombytes("RGB", (w, h), got).save(out)
    return True


if __name__ == "__main__":
    mp4, n, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    print("ok" if grab(mp4, n, out) else "fail")