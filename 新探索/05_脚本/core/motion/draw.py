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


# 静态层缓存：渐变底、面板、水印在整段 288 帧里完全相同，
# 每帧重画一遍是纯浪费（1080×1920 逐行渐变尤其贵）。缓存的是「图层」，
# 不是整帧——整帧绝不缓存，否则 288 帧就是 1.2GB。
_BG_CACHE = {}
_PANEL_CACHE = {}
_WATERMARK_CACHE = {}


def _build_bg():
    img = Image.new("RGB", (T.W, T.H), T.BG_TOP)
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
    return Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")


def bg(img):
    """竖向渐变底 + 细网格（整段视频共用一张缓存底图）。"""
    key = (T.W, T.H, T.BG_TOP, T.BG_BOTTOM)
    base = _BG_CACHE.get(key)
    if base is None:
        base = _build_bg()
        _BG_CACHE[key] = base
    img.paste(base, (0, 0))


def panel(img, box, fill=None, outline=None, radius=28, width=2):
    """圆角面板：按尺寸+配色缓存图层，只把这一小块合成到画布上。"""
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    w, h = x1 - x0, y1 - y0
    if w <= 0 or h <= 0:
        return
    fill = fill or (T.PANEL[0], T.PANEL[1], T.PANEL[2], 255)
    outline = outline or (T.PANEL_EDGE[0], T.PANEL_EDGE[1], T.PANEL_EDGE[2], 255)
    key = (w, h, fill, outline, radius, width)
    tile = _PANEL_CACHE.get(key)
    if tile is None:
        tile = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        td = ImageDraw.Draw(tile)
        td.rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=fill,
                             outline=outline, width=width)
        _PANEL_CACHE[key] = tile
    region = img.crop((x0, y0, x1, y1)).convert("RGBA")
    img.paste(Image.alpha_composite(region, tile).convert("RGB"), (x0, y0))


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
    """右下角半透明水印：图层缓存一次，只合成文字所在的一小块。"""
    s = text_str or T.WATERMARK
    key = (s, alpha)
    item = _WATERMARK_CACHE.get(key)
    if item is None:
        f = _font(40, True)
        box = f.getbbox(s)
        w, h = box[2] - box[0], box[3] - box[1]
        pad = 8
        layer = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        d.text((pad - box[0], pad - box[1]), s, font=f, fill=(255, 255, 255, alpha))
        pos = (T.W - 64 - w - pad, T.H - 96 - pad)
        item = (layer, pos)
        _WATERMARK_CACHE[key] = item
    layer, pos = item
    x0, y0 = max(0, pos[0]), max(0, pos[1])
    x1, y1 = min(T.W, pos[0] + layer.width), min(T.H, pos[1] + layer.height)
    region = img.crop((x0, y0, x1, y1)).convert("RGBA")
    sub = layer.crop((x0 - pos[0], y0 - pos[1], x1 - pos[0], y1 - pos[1]))
    img.paste(Image.alpha_composite(region, sub).convert("RGB"), (x0, y0))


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
