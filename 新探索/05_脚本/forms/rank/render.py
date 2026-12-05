# -*- coding: utf-8 -*-
"""销量榜卡片渲染：5~10 行榜单（排名 + 车图 + 车名/品牌 + 销量 + 份额/环比）。

卡面必须标注数据来源与月份（铁律 70）；只渲染总表/接口实有字段，不编数据。
"""
import hashlib
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutTimeout

from PIL import Image, ImageDraw, ImageFont

# 车图下载线程池：CDN 单图可能极慢，主线程 6 秒超时即放弃，留空不阻塞整卡
_IMG_EXEC = ThreadPoolExecutor(max_workers=4)
_IMG_TIMEOUT = 6

from core import config as C
from forms.rank import snapshot

W, H = 1080, 1920
BG = (244, 242, 237)
INK = (15, 23, 32)
SUB = (92, 103, 117)
TEAL = (47, 107, 99)
WHITE = (255, 255, 255)
RANK_BG = (47, 107, 99)

IMG_CACHE = os.path.join(C.BASE, "01_素材库", "rank_images")
os.makedirs(IMG_CACHE, exist_ok=True)

FB = r"C:\Windows\Fonts\msyhbd.ttc"
FR = r"C:\Windows\Fonts\msyh.ttc"


def _font(size, bold=True):
    try:
        return ImageFont.truetype(FB if bold else FR, size)
    except Exception:
        return ImageFont.load_default()


def _download(url):
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0", "Referer": "https://www.dongchedi.com/",
    })
    with urllib.request.urlopen(req, timeout=_IMG_TIMEOUT) as r:
        return r.read()


def _car_image(url):
    """下载/缓存榜单车图，返回 PIL 图；超时/失败返回 None（留空不阻塞整卡）。"""
    if not url:
        return None
    fn = os.path.join(IMG_CACHE, hashlib.md5(url.encode("utf-8")).hexdigest()[:12] + ".png")
    if not os.path.exists(fn):
        try:
            data = _IMG_EXEC.submit(_download, url).result(timeout=_IMG_TIMEOUT)
            if not data:
                return None
            with open(fn, "wb") as f:
                f.write(data)
        except (FutTimeout, Exception):
            return None
    try:
        return Image.open(fn).convert("RGBA")
    except Exception:
        return None


def _fmt_count(n):
    return "{:,}".format(int(n or 0))


def render_card(rec, idx=0):
    """出一张榜单卡，返回成图绝对路径。"""
    rows = snapshot.resolve_rows(rec)
    label = rec.get("维度标签") or ""
    title = rec.get("标题") or ("%s销量榜" % label if label else "销量榜")
    source = "数据来源：%s · %s" % (rec.get("数据来源") or "懂车帝", rec.get("数据月份") or "")

    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)

    # 标题区
    d.text((60, 70), title, font=_font(46, True), fill=INK)
    d.text((60, 140), source, font=_font(22, False), fill=SUB)

    # 行区
    top = 230
    n = len(rows)
    row_h = 128 if n >= 8 else 140
    for i, row in enumerate(rows):
        y = top + i * row_h
        # 排名圆标
        d.ellipse((70, y + 34, 126, y + 90), fill=RANK_BG)
        d.text((98, y + 62), str(i + 1), font=_font(26, True), fill=WHITE, anchor="mm")
        # 车图
        car = _car_image(row.get("image"))
        if car is not None:
            car.thumbnail((120, 80), Image.LANCZOS)
            im.paste(car, (170, y + (row_h - car.height) // 2), car)
        # 车名 + 品牌
        d.text((320, y + 34), row.get("series_name", ""), font=_font(28, True), fill=INK)
        d.text((320, y + 74), row.get("brand_name", ""), font=_font(20, False), fill=SUB)
        # 销量 + 份额
        d.text((1010, y + 34), _fmt_count(row.get("count")), font=_font(28, True), fill=INK, anchor="ra")
        share = row.get("share")
        if share:
            d.text((1010, y + 74), "份额 %s%%" % share, font=_font(20, False), fill=SUB, anchor="ra")
        # 环比
        last = row.get("last_rank") or 0
        cur = row.get("rank", i + 1)
        try:
            if int(last) > 0 and int(cur) < int(last):
                d.text((320, y + 100), "排名上升 %d 位" % (int(last) - int(cur)), font=_font(18, False), fill=TEAL)
            elif int(last) > 0 and int(cur) > int(last):
                d.text((320, y + 100), "排名下降 %d 位" % (int(cur) - int(last)), font=_font(18, False), fill=SUB)
        except (TypeError, ValueError):
            pass

    # 水印
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    lf = _font(28, False)
    tw = ld.textlength("AI评车", font=lf)
    ld.text((W - 44 - int(tw), 1854), "AI评车", font=lf, fill=(45, 45, 45, 128))
    im = Image.alpha_composite(im.convert("RGBA"), lay).convert("RGB")

    os.makedirs(C.IMGDIR, exist_ok=True)
    out = os.path.join(C.IMGDIR, rec.get("成图") or ("榜单_%s.png" % idx))
    im.save(out)
    return out
