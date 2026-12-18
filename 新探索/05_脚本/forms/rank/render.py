# -*- coding: utf-8 -*-
"""销量榜卡片渲染：深墨绿科技风，5~10 行榜单（排名分级 + 车图 + 车名品牌 + 销量 + 占比）。

卡面标注数据月份；不标注外部数据来源；只渲染总表/接口实有字段，不编数据。
占比 = 该车销量 / 本期前 N 名合计销量（本地算，不依赖接口 share 字段）。
"""
import hashlib
import io
import json
import os
import urllib.request

from PIL import Image, ImageDraw, ImageFont

from core import config as C
from core.paths import image_dir, open_image_target
from forms.rank import snapshot

W, H = 1080, 1920
# 深墨绿主题
BG_TOP = (20, 58, 50)
BG_BOT = (8, 28, 25)
INK = (255, 255, 255)
SUB = (168, 196, 186)
GOLD = (245, 197, 66)
PANEL = (30, 72, 64, 205)
LINE = (64, 110, 100)

IMG_CACHE = os.path.join(C.BASE, "01_素材库", "rank_images")
os.makedirs(IMG_CACHE, exist_ok=True)

_IMG_TIMEOUT = 20
_IMG_RETRY = 3

FB = r"C:\Windows\Fonts\msyhbd.ttc"
FR = r"C:\Windows\Fonts\msyh.ttc"

# 排名分级配色：1 金 / 2 银 / 3 橙 / 4~10 蓝紫
RANK_COLORS = {1: (245, 197, 66), 2: (176, 184, 196), 3: (232, 140, 66)}
RANK_OTHER = (96, 120, 160)


def _font(size, bold=True):
    try:
        return ImageFont.truetype(FB if bold else FR, size)
    except Exception:
        return ImageFont.load_default()


def _download(url):
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36",
        "Referer": "https://www.dongchedi.com/",
    })
    with urllib.request.urlopen(req, timeout=_IMG_TIMEOUT) as r:
        return r.read()


def _car_image(url):
    """下载/缓存榜单车图，返回 PIL 图；超时/失败返回 None（留空不阻塞整卡）。

    串行下载避免 Windows SSL 握手排队超时；缓存先校验可被 PIL 打开，损坏即清除重下。
    """
    if not url:
        return None
    fn = os.path.join(IMG_CACHE, hashlib.md5(url.encode("utf-8")).hexdigest()[:12] + ".png")
    if os.path.exists(fn):
        try:
            return Image.open(fn).convert("RGBA")
        except Exception:
            try:
                os.remove(fn)
            except OSError:
                pass
    data = None
    for _ in range(_IMG_RETRY):
        try:
            data = _download(url)
            if data:
                break
        except Exception:  # noqa: BLE001
            data = None
    if not data:
        return None
    try:
        im = Image.open(io.BytesIO(data)).convert("RGBA")
        with open(fn, "wb") as f:
            f.write(data)
        return im
    except Exception:  # noqa: BLE001
        return None


def _fmt_count(n):
    return "{:,}".format(int(n or 0))


def _rank_color(rank):
    return RANK_COLORS.get(rank, RANK_OTHER)


def render_card(rec, idx=0):
    """出一张榜单卡，返回成图绝对路径。"""
    rows = snapshot.resolve_rows(rec)
    label = rec.get("维度标签") or ""
    title = rec.get("标题") or ("%s销量榜" % label if label else "销量榜")
    month = rec.get("数据月份") or ""

    im = Image.new("RGB", (W, H), BG_BOT)
    d = ImageDraw.Draw(im)
    # 纵向渐变背景
    for y in range(H):
        k = y / H
        c = tuple(int(BG_TOP[i] + (BG_BOT[i] - BG_TOP[i]) * k) for i in range(3))
        d.line([(0, y), (W, y)], fill=c)

    # 顶部：kicker（两段整体居中）+ 大标题 + 副标 + 口径行
    k1, k2 = "AI评车", "看懂车，不踩坑"
    kf1, kf2 = _font(24, True), _font(20, False)
    w1 = d.textlength(k1, font=kf1)
    w2 = d.textlength(k2, font=kf2)
    gap = 18
    kx = W / 2 - (w1 + gap + w2) / 2
    d.text((kx, 148), k1, font=kf1, fill=GOLD)
    d.text((kx + w1 + gap, 152), k2, font=kf2, fill=SUB)

    d.text((W / 2, 214), title, font=_font(46, True), fill=INK, anchor="mm")
    sub = "%s · 全国零售量" % month if month else "全国零售量"
    d.text((W / 2, 286), sub, font=_font(22, False), fill=SUB, anchor="mm")
    d.text((W / 2, 326), "占比 = 该车型占前 %d 名合计销量的比例" % len(rows),
           font=_font(18, False), fill=SUB, anchor="mm")

    # 合计销量（算占比）
    total = sum(int(r.get("count") or 0) for r in rows) or 1

    # 表头
    hy = 384
    d.text((90, hy), "排名", font=_font(20, False), fill=SUB)
    d.text((300, hy), "车型 / 品牌", font=_font(20, False), fill=SUB)
    d.text((800, hy), "销量(辆)", font=_font(20, False), fill=SUB, anchor="ra")
    d.text((1000, hy), "占比", font=_font(20, False), fill=SUB, anchor="ra")
    d.line([(60, hy + 34), (1020, hy + 34)], fill=LINE, width=1)

    top = 440
    bottom = 1520                      # 列表区下边界，留 1520~1854 给页脚
    # 行高按条数自适应：5 行时撑到 210，8 行以上收到 104，避免少条时下半张全是空
    row_h = max(104, min(210, int((bottom - top) / max(1, len(rows)))))
    row_rects = []
    for i, row in enumerate(rows):
        y = top + i * row_h
        hh = row_h - 16
        cy = y + hh // 2               # 行内所有元素按中线对齐
        row_rects.append([y, y + hh])
        rank = i + 1  # 展示序号按榜单顺序重排，不沿用接口原始排名（剔车后会跳号）
        # 行卡片
        d.rounded_rectangle((40, y, 1040, y + hh), radius=22, fill=PANEL)
        # 排名方块
        rc = _rank_color(rank)
        d.rounded_rectangle((74, cy - 30, 134, cy + 30), radius=14, fill=rc)
        d.text((104, cy), str(rank), font=_font(26, True), fill=(10, 30, 26), anchor="mm")
        # 车图缩略
        car = _car_image(row.get("image"))
        if car is not None:
            car.thumbnail((110, 70), Image.LANCZOS)
            im.paste(car, (170, cy - car.height // 2), car)
        # 车名 + 品牌
        d.text((300, cy - 19), row.get("series_name", ""), font=_font(28, True), fill=INK, anchor="lm")
        d.text((300, cy + 19), row.get("brand_name", ""), font=_font(19, False), fill=SUB, anchor="lm")
        # 销量（金）
        d.text((800, cy), _fmt_count(row.get("count")), font=_font(28, True),
               fill=GOLD, anchor="rm")
        # 占比（本地算）
        share = int(row.get("count") or 0) / total * 100
        d.text((1000, cy), "%.1f%%" % share, font=_font(20, False), fill=SUB, anchor="rm")

    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    # 行数少时下方会空一大片，这里放口径说明把版面补满
    src = (rec.get("数据来源") or "懂车帝销量榜").split("；")[0][:44]
    ld.text((W / 2, 1700), "同车系不同动力合并计一款 · 剔除非在售与平台处罚车型",
            font=_font(17, False), fill=(200, 220, 214, 150), anchor="mm")
    ld.text((W / 2, 1740), "数据来源：%s" % src,
            font=_font(17, False), fill=(200, 220, 214, 150), anchor="mm")
    lf = _font(28, False)
    tw = ld.textlength("AI评车", font=lf)
    ld.text((W - 44 - int(tw), 1854), "AI评车", font=lf, fill=(220, 235, 230, 128))
    im = Image.alpha_composite(im.convert("RGBA"), lay).convert("RGB")

    with open_image_target(image_dir(), rec.get("成图") or ("榜单_%s.png" % idx)) as (out, fp):
        im.save(fp, format="PNG")
    # 落榜单行坐标 sidecar，供视频「逐行弹出」动画对齐
    meta = os.path.splitext(out)[0] + ".rows.json"
    with open(meta, "w", encoding="utf-8") as f:
        json.dump({"rows": row_rects}, f, ensure_ascii=False)
    return out
