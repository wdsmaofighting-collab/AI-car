# -*- coding: utf-8 -*-
r"""给 9:16 的对比图补一套 3:4 封面（1080×1440），供视频号信息流 / 个人主页卡片使用

做法：整图等比缩放到高 1440，居中放在 1080×1440 象牙底画布上，两侧补同色边。
不变形、不裁内容——硬裁 3:4 会把顶部标题切掉。

输出：04_成片\本周_2026-11-13至11-15\_封面\*_封面3x4.png
"""
import os
import glob

from PIL import Image

BASE = r"D:\work\副业\ai_-car\新探索"
COV = os.path.join(BASE, "04_成片", "本周_2026-11-13至11-15", "_封面")
W, H = 1080, 1440
BG = (244, 242, 237)  # 与图内底色 #F4F2ED 一致


def make(src, dst):
    im = Image.open(src).convert("RGB")
    scale = H / im.height
    nw = int(round(im.width * scale))
    im2 = im.resize((nw, H), Image.LANCZOS)
    canvas = Image.new("RGB", (W, H), BG)
    canvas.paste(im2, ((W - nw) // 2, 0))
    canvas.save(dst, "PNG", optimize=True)
    return nw, os.path.getsize(dst)


srcs = sorted(glob.glob(os.path.join(COV, "*_封面.png")))
print("找到 %d 张 9:16 封面" % len(srcs))
for s in srcs:
    dst = s.replace("_封面.png", "_封面3x4.png")
    nw, size = make(s, dst)
    print("  %s  (竖图宽 %d, %.0f KB)" % (os.path.basename(dst), nw, size / 1024))
print("完成：3:4 封面 %d 张，1080×1440" % len(srcs))
