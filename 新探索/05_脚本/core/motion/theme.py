# -*- coding: utf-8 -*-
"""视觉基调：色板、字体、字号阶梯。

配色走「深色底 + 一个强调色」，避免传统参数表那种白底黑字的观感。
字体只用系统自带中文字体，找不到就直接报错，不允许静默降级成方块。
"""
import os

# 画布
W = 1080
H = 1920
FPS = 30
SECONDS = 9.6
NFRAME = int(round(FPS * SECONDS))  # 288

# 色板（深色底，强调色只用一个，避免花）
BG_TOP = (14, 20, 32)
BG_BOTTOM = (26, 36, 54)
PANEL = (30, 41, 59)
PANEL_EDGE = (56, 74, 99)
INK = (244, 247, 252)
INK_DIM = (163, 178, 198)
ACCENT = (255, 168, 74)      # 琥珀：结论 / 交点
ACCENT_COOL = (86, 190, 255)  # 冷蓝：续航 / 混动
WARN = (240, 100, 92)
OK = (110, 220, 150)

FONT_CANDIDATES = {
    "bold": [
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\msyhbd.ttf",
        r"C:\Windows\Fonts\DengXian Bold.ttf",
        r"C:\Windows\Fonts\simhei.ttf",
    ],
    "regular": [
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\msyh.ttf",
        r"C:\Windows\Fonts\simhei.ttf",
    ],
}

WATERMARK = "AI 评车"


class FontError(RuntimeError):
    pass


def font_path(kind="regular"):
    for p in FONT_CANDIDATES.get(kind, []):
        if os.path.exists(p):
            return p
    raise FontError("找不到可用的中文字体（%s），拒绝用默认字体渲染中文" % kind)
