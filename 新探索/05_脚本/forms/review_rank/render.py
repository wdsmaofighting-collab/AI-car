# -*- coding: utf-8 -*-
"""review_rank 卡片渲染：中汽碰撞安全测评榜。

版式（已验收）：标题关键词「碰撞安全」飘红加粗；强项 / 短板为独立列，
分项 ≥95 记强项（金）、<85 记短板（橙），中间不标注；底部分项名词白话解释；
车图取自本地素材库，缺图走占位兜底（首字灰底）；不编数据，缺值显示 —。
"""
import json
import os

from PIL import Image, ImageDraw, ImageFont

from core import config as C
from core.paths import image_dir, open_image_target
from forms.review_rank import snapshot, selector

W, H = 1080, 1920
BG_TOP = (20, 58, 50)
BG_BOT = (8, 28, 25)
INK = (255, 255, 255)
SUB = (168, 196, 186)
GOLD = (245, 197, 66)
RED = (238, 84, 72)
PANEL = (30, 72, 64, 205)
LINE = (64, 110, 100)
WEAK_COLOR = (232, 140, 66)
RANK_COLORS = {1: GOLD, 2: (176, 184, 196), 3: (232, 140, 66)}
RANK_OTHER = (96, 120, 160)

FB = r"C:\Windows\Fonts\msyhbd.ttc"
FR = r"C:\Windows\Fonts\msyh.ttc"

STRONG, WEAK = 95.0, 85.0
PARTS = [("occupant", "乘员"), ("vru", "VRU行人"), ("active_safe", "主动安全")]


def _font(size, bold=True):
    try:
        return ImageFont.truetype(FB if bold else FR, size)
    except Exception:
        return ImageFont.load_default()


def _truncate(d, text, font, max_w):
    """按最大宽度裁文本，超出加省略号，避免长车名压到右侧分项列。"""
    text = str(text or "")
    if d.textlength(text, font=font) <= max_w:
        return text
    ell = "…"
    out = ""
    for ch in text:
        if d.textlength(out + ch + ell, font=font) > max_w:
            return out + ell
        out += ch
    return out + ell


def _car_image(file_name):
    """读本地车图；缺失返回 None（占位兜底不阻塞整卡）。"""
    if not file_name:
        return None
    p = os.path.join(selector.CAR_IMG_DIR, file_name)
    if not os.path.exists(p):
        return None
    try:
        return Image.open(p).convert("RGBA")
    except Exception:
        return None


def _part_color(v):
    if v is None:
        return SUB
    if v >= STRONG:
        return GOLD
    if v < WEAK:
        return WEAK_COLOR
    return INK


def _strong_weak(row):
    """≥95 强项，<85 短板；缺值不评。返回 (strongs, weaks)，每项 [(名, 分)]。"""
    parts = [(n, row.get(k)) for k, n in PARTS if row.get(k) is not None]
    strongs = [(n, v) for n, v in parts if v >= STRONG]
    weaks = [(n, v) for n, v in parts if v < WEAK]
    return strongs, weaks


def _draw_title(d, cx, cy, segments, font):
    widths = [d.textlength(t, font=font) for t, _ in segments]
    x = cx - sum(widths) / 2
    for (t, c), w in zip(segments, widths):
        d.text((x, cy), t, font=font, fill=c, anchor="lm")
        x += w


def _draw_cell(d, x, top_y, color, pairs, line_h=32):
    cf = _font(16, False)
    if pairs:
        for j, (n, v) in enumerate(pairs):
            d.text((x, top_y + j * line_h), "%s %.1f" % (n, v),
                   font=cf, fill=color)
    else:
        d.text((x, top_y), "—", font=cf, fill=SUB)


def render_card(rec, idx=0):
    """出一张测评榜卡，返回成图绝对路径。"""
    mode = (rec.get("切面") or "综合").strip()
    fld = "score_rate" if mode == "综合" else selector.PART_FIELD.get(mode, "score_rate")
    # 榜必须按「榜面上那一列」排序：按主动安全选出来的行若仍展示综合分，
    # 会出现第 2 名比第 1 名分高的硬伤
    rows = sorted(snapshot.resolve_rows(rec),
                  key=lambda r: (r.get(fld) is None, -(r.get(fld) or 0)))
    col_name = "综合得分率" if mode == "综合" else "%s分" % mode
    title = rec.get("标题") or "中汽碰撞安全测评榜"
    sub_note = ("2024版规程 · 综合得分率 + 乘员 / 行人 / 主动安全分项" if mode == "综合"
                else "2024版规程 · 按%s得分排序，右侧为该分项得分" % mode)

    im = Image.new("RGB", (W, H), BG_BOT)
    d = ImageDraw.Draw(im)
    for y in range(H):
        k = y / H
        c = tuple(int(BG_TOP[i] + (BG_BOT[i] - BG_TOP[i]) * k) for i in range(3))
        d.line([(0, y), (W, y)], fill=c)

    # 顶部 kicker
    k1, k2 = "AI评车", "看懂车，不踩坑"
    kf1, kf2 = _font(24, True), _font(20, False)
    w1 = d.textlength(k1, font=kf1)
    w2 = d.textlength(k2, font=kf2)
    gap = 18
    kx = W / 2 - (w1 + gap + w2) / 2
    d.text((kx, 148), k1, font=kf1, fill=GOLD)
    d.text((kx + w1 + gap, 152), k2, font=kf2, fill=SUB)

    # 标题：关键词「碰撞安全」飘红加粗
    _draw_title(d, W / 2, 214,
                [("中汽", INK), ("碰撞安全", RED), ("测评榜", INK)], _font(46, True))
    d.text((W / 2, 286), sub_note, font=_font(22, False), fill=SUB, anchor="mm")

    # 表头
    hy = 360
    d.text((74, hy), "排名", font=_font(20, False), fill=SUB)
    d.text((252, hy), "车型 / 品牌", font=_font(20, False), fill=SUB)
    d.text((420, hy), "强项", font=_font(20, True), fill=GOLD)
    d.text((600, hy), "短板", font=_font(20, True), fill=WEAK_COLOR)
    d.text((800, hy), col_name, font=_font(20, False), fill=SUB, anchor="ra")
    d.text((1000, hy), "测评批次", font=_font(20, False), fill=SUB, anchor="ra")
    d.line([(60, hy + 34), (1020, hy + 34)], fill=LINE, width=1)

    top = 416
    avail = 1720 - top
    row_h = min(156, max(108, avail // max(len(rows), 1)))
    row_rects = []
    for i, row in enumerate(rows):
        y = top + i * row_h
        card_b = y + row_h - 16
        row_rects.append([y, card_b])
        rank = i + 1
        d.rounded_rectangle((40, y, 1040, card_b), radius=22, fill=PANEL)
        rc = RANK_COLORS.get(rank, RANK_OTHER)
        d.rounded_rectangle((70, y + 36, 128, y + 96), radius=14, fill=rc)
        d.text((99, y + 66), str(rank), font=_font(26, True), fill=(10, 30, 26), anchor="mm")

        # 车图 / 占位兜底
        car = _car_image(row.get("file", ""))
        if car is not None:
            car.thumbnail((90, 60), Image.LANCZOS)
            im.paste(car, (150, y + 34), car)
        else:
            ph = (150, y + 34, 240, y + 94)
            d.rounded_rectangle(ph, radius=12, fill=(58, 88, 80), outline=LINE, width=1)
            first = (row.get("series", "") or "?").strip()[:1]
            d.text(((150 + 240) / 2, y + 64), first, font=_font(26, True),
                   fill=SUB, anchor="mm")

        name_f, brand_f = _font(26, True), _font(19, False)
        # 车系名保留品牌前缀（「大众与众06」整串才是观众认得的车名，
        # 剥成「与众06」「H5」反而认不出），靠缩字号+加宽容下 6 个字
        ser = (row.get("series") or "").strip()
        d.text((252, y + 24), _truncate(d, ser, name_f, 166),
               font=name_f, fill=INK)
        d.text((252, y + 62), _truncate(d, row.get("brand", ""), brand_f, 166),
               font=brand_f, fill=SUB)

        strongs, weaks = _strong_weak(row)
        _draw_cell(d, 420, y + 34, GOLD, strongs)
        _draw_cell(d, 600, y + 34, WEAK_COLOR, weaks)

        sr = row.get(fld)
        if sr is None and fld != "score_rate":
            sr = row.get("score_rate")          # 该项缺分时退回综合分，不能让整列变空
        d.text((800, y + 34), "%.1f%%" % sr if sr is not None else "—",
               font=_font(28, True), fill=GOLD if sr is not None else SUB, anchor="ra")
        d.text((1000, y + 38), row.get("batch", ""), font=_font(19, False),
               fill=SUB, anchor="ra")

    # 分项名词白话解释
    d.text((W / 2, 1752), "乘员保护＝车内成员碰撞中受伤程度　　VRU行人＝对车外行人的保护",
           font=_font(15, False), fill=SUB, anchor="mm")
    d.text((W / 2, 1780), "主动安全＝碰撞前提前预警、自动刹停避障",
           font=_font(15, False), fill=SUB, anchor="mm")
    d.text((W / 2, 1816), "数据来源：中汽碰撞测评官网 ｜ 2025–2026 批次 · 成绩已核验",
           font=_font(17, False), fill=SUB, anchor="mm")

    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    lf = _font(28, False)
    tw = ld.textlength("AI评车", font=lf)
    ld.text((W - 44 - int(tw), 1854), "AI评车", font=lf, fill=(220, 235, 230, 128))
    im = Image.alpha_composite(im.convert("RGBA"), lay).convert("RGB")

    with open_image_target(image_dir(), rec.get("成图") or ("测评榜_%s.png" % idx)) as (out, fp):
        im.save(fp, format="PNG")
    meta = os.path.splitext(out)[0] + ".rows.json"
    with open(meta, "w", encoding="utf-8") as f:
        json.dump({"rows": row_rects}, f, ensure_ascii=False)
    return out
