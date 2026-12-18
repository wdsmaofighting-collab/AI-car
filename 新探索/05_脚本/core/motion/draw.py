# -*- coding: utf-8 -*-
"""基础绘制件：渐变底、圆角面板、自动缩字号的中文文本、条形、标注、水印。

所有函数都作用在同一个 ImageDraw 上，坐标一律 1080×1920 画布内。
"""
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

from core.motion import theme as T


@lru_cache(maxsize=64)
def _font(size, bold=False):
    return ImageFont.truetype(T.font_path("bold" if bold else "regular"), int(size))


def text_size(s, size, bold=False):
    f = _font(size, bold)
    box = f.getbbox(s or " ")
    return box[2] - box[0], box[3] - box[1]


def fit_size(s, max_w, size, bold=False, floor=18):
    """按宽度自动降字号，返回实际可用字号（不换行）。"""
    cur = int(size)
    while cur > floor and text_size(s, cur, bold)[0] > max_w:
        cur -= 2
    return cur


def bg(img):
    """竖向渐变底 + 细网格。"""
    d = ImageDraw.Draw(img)
    top, bot = T.BG_TOP, T.BG_BOTTOM
    for y in range(T.H):
        k = y / float(T.H - 1)
        d.line([(0, y), (T.W, y)], fill=(
            int(top[0] + (bot[0] - top[0]) * k),
            int(top[1] + (bot[1] - top[1]) * k),
            int(top[2] + (bot[2] - top[2]) * k)))
    grid = (255, 255, 255, 10)
    layer = Image.new("RGBA", (T.W, T.H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(layer)
    for x in range(0, T.W, 90):
        gd.line([(x, 0), (x, T.H)], fill=grid)
    for y in range(0, T.H, 90):
        gd.line([(0, y), (T.W, y)], fill=grid)
    img.paste(Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB"), (0, 0))


def panel(img, box, fill=None, outline=None, radius=28, width=2):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle(box, radius=radius, fill=fill or (T.PANEL[0], T.PANEL[1], T.PANEL[2], 255),
                        outline=outline or (T.PANEL_EDGE[0], T.PANEL_EDGE[1], T.PANEL_EDGE[2], 255),
                        width=width)
    img.paste(Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB"), (0, 0))


def text(d, xy, s, size, color=T.INK, bold=False, anchor="la", max_w=None):
    """写一段文本；给了 max_w 就自动降字号，绝不溢出。"""
    size = fit_size(s, max_w, size, bold) if max_w else size
    d.text(xy, s, font=_font(size, bold), fill=color, anchor=anchor)
    return size


def bar(d, x, y, w, h, ratio, color, back=(60, 76, 99), radius=None):
    r = h // 2 if radius is None else radius
    d.rounded_rectangle([x, y, x + w, y + h], radius=r, fill=back)
    ww = max(0, int(w * max(0.0, min(1.0, ratio))))
    if ww > 4:
        d.rounded_rectangle([x, y, x + ww, y + h], radius=r, fill=color)


def dim_arrow_h(d, x1, x2, y, color, label=None, size=34, bold=True, above=True):
    """水平双箭头 + 中间文字（尺寸标注用）。"""
    d.line([(x1, y), (x2, y)], fill=color, width=3)
    for xx, sgn in ((x1, 1), (x2, -1)):
        d.line([(xx, y), (xx + 16 * sgn, y - 10)], fill=color, width=3)
        d.line([(xx, y), (xx + 16 * sgn, y + 10)], fill=color, width=3)
    if label:
        cx = (x1 + x2) / 2
        ty = y - 46 if above else y + 14
        text(d, (cx, ty), label, size, color=color, bold=bold, anchor="ma")


def watermark(img, alpha=90, text_str=None):
    """右下角半透明水印，所有实验样片统一带上。"""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    s = text_str or T.WATERMARK
    f = _font(40, True)
    w = f.getbbox(s)[2] - f.getbbox(s)[0]
    d.text((T.W - 64 - w, T.H - 96), s, font=f, fill=(255, 255, 255, alpha))
    img.paste(Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB"), (0, 0))


def footnote(d, lines, y=None, size=26):
    y = y or (T.H - 210)
    for i, line in enumerate(lines):
        text(d, (64, y + i * 38), line, size, color=T.INK_DIM)


def header(d, kicker, title, subtitle=None):
    text(d, (64, 96), kicker, 30, color=T.ACCENT, bold=True)
    y = 146
    for line in _wrap(title, 15):
        used = text(d, (64, y), line, 74, bold=True, max_w=T.W - 128)
        y += int(used * 1.22) + 6
    if subtitle:
        y += 6
        for line in _wrap(subtitle, 20):
            used = text(d, (64, y), line, 38, color=T.INK_DIM, max_w=T.W - 128)
            y += int(used * 1.3)
    return y


def _wrap(s, per_line):
    s = s or ""
    return [s[i:i + per_line] for i in range(0, len(s), per_line)] or [""]
