# -*- coding: utf-8 -*-
"""corp_rank 卡片渲染：总览榜 / 集团分层卡 / 车型全览卡。

- 只渲染总表/快照实有字段，缺值留 "—"，不编数据（铁律 58/60）。
- 每行 / 每行两格落 [y0,y1] 坐标 sidecar，供视频 rows 逐行动效对齐（铁律 66）。
- 成图输出到 C.IMGDIR；文件名取 rec["成图"]，不写死路径（铁律 47/39）。
"""
import json
import math
import os

from PIL import Image, ImageDraw, ImageFont

from core import config as C
from core.paths import image_dir, open_image_target
from forms.corp_rank import assets, snapshot

W, H = 1080, 1920
BG_TOP = (20, 58, 50)
BG_BOT = (8, 28, 25)
INK = (255, 255, 255)
SUB = (168, 196, 186)
GOLD = (245, 197, 66)
PANEL = (30, 72, 64, 205)
LINE = (64, 110, 100)
LOGO_BG = (58, 88, 80)
RANK_COLORS = {1: GOLD, 2: (176, 184, 196), 3: (232, 140, 66)}
RANK_OTHER = (96, 120, 160)

FB = r"C:\Windows\Fonts\msyhbd.ttc"
FR = r"C:\Windows\Fonts\msyh.ttc"

MAX_CELLS = 12
# 原型验收期水印；合入主干置 False（口径行保留“本地车型库，非销量”说明）
_PROTO_WARN = False


def _font(size, bold=True):
    try:
        return ImageFont.truetype(FB if bold else FR, size)
    except Exception:
        return ImageFont.load_default()


def _truncate(draw, text, font, max_w):
    text = text or ""
    if draw.textlength(text, font=font) <= max_w:
        return text
    out = text
    while out and draw.textlength(out + "…", font=font) > max_w:
        out = out[:-1]
    return out + "…"


def _price_txt(p):
    return "%.2f万起" % p if p is not None else "—"


def _bg(im):
    d = ImageDraw.Draw(im)
    for y in range(H):
        k = y / H
        c = tuple(int(BG_TOP[i] + (BG_BOT[i] - BG_TOP[i]) * k) for i in range(3))
        d.line([(0, y), (W, y)], fill=c)


def _kicker(d, d_img):
    k1, k2 = "AI评车", "看懂车，不踩坑"
    kf1, kf2 = _font(24, True), _font(20, False)
    w1 = d.textlength(k1, font=kf1)
    w2 = d.textlength(k2, font=kf2)
    gap = 18
    kx = W / 2 - (w1 + gap + w2) / 2
    d.text((kx, 132), k1, font=kf1, fill=GOLD)
    d.text((kx + w1 + gap, 136), k2, font=kf2, fill=SUB)


def _footer(d_img, d):
    lay = Image.new("RGBA", d_img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    lf = _font(28, False)
    tw = ld.textlength("AI评车", font=lf)
    ld.text((W - 44 - int(tw), 1854), "AI评车", font=lf, fill=(220, 235, 230, 128))
    return Image.alpha_composite(d_img.convert("RGBA"), lay).convert("RGB")


def _warn_lines(d):
    d.text((W / 2, 1752), "车系数＝当前在售车系数量（同车系不同动力合并计一个），反映产品布局宽度，不代表销量",
           font=_font(15, False), fill=SUB, anchor="mm")
    last = "数据来源：本地车型配置总表聚合 · 数据经本地台账核算，转载注明来源" if _PROTO_WARN \
        else "数据来源：本地车型配置总表聚合"
    d.text((W / 2, 1788), last, font=_font(17, False), fill=SUB, anchor="mm")


def _paste_fallback(d, d_img, logo, rep_img, box, name):
    x0, y0, x1, y1 = box
    im = logo if logo is not None else rep_img
    if im is not None:
        px = x0 + (x1 - x0 - im.width) // 2
        py = y0 + (y1 - y0 - im.height) // 2
        d_img.paste(im, (px, py), im)
    else:
        d.rounded_rectangle(box, radius=12, fill=LOGO_BG, outline=LINE, width=1)
        d.text(((x0 + x1) // 2, (y0 + y1) // 2), (name or "?").strip()[:1],
               font=_font(26, True), fill=SUB, anchor="mm")


def _save(im, out_name, row_rects):
    with open_image_target(image_dir(), out_name) as (out, fp):
        im.save(fp, format="PNG")
    meta = os.path.splitext(out)[0] + ".rows.json"
    with open(meta, "w", encoding="utf-8") as f:
        json.dump({"rows": row_rects}, f, ensure_ascii=False)
    return out


# ---------- 总览榜 ----------

def _render_overview(rec, rows):
    im = Image.new("RGB", (W, H), BG_BOT)
    d = ImageDraw.Draw(im)
    d._image = im
    _bg(im)
    _kicker(d, im)
    title = rec.get("标题") or "各品牌在售车系盘点"
    d.text((W / 2, 196), title, font=_font(46, True), fill=INK, anchor="mm")
    d.text((W / 2, 262), "按在售车系多少排序 · 本地车型库聚合，非销量",
           font=_font(22, False), fill=SUB, anchor="mm")

    hy = 340
    d.text((74, hy), "排名", font=_font(20, False), fill=SUB)
    d.text((252, hy), "品牌 / 集团", font=_font(20, False), fill=SUB)
    d.text((560, hy), "旗下品牌", font=_font(20, False), fill=SUB)
    d.text((820, hy), "在售车系", font=_font(20, False), fill=SUB, anchor="ra")
    d.line([(60, hy + 34), (1020, hy + 34)], fill=LINE, width=1)

    top, row_h = 396, 122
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
        logo = assets.pick_logo(row["members"], row["corp"])
        rep_img, _ = assets.brand_image(row["members"][0])
        _paste_fallback(d, im, logo, rep_img, (150, y + 30, 238, y + 94), row["corp"])
        d.text((252, y + 18), _truncate(d, row["corp"], _font(27, True), 250),
               font=_font(27, True), fill=INK)
        d.text((252, y + 54), _truncate(d, row["full_name"], _font(17, False), 250),
               font=_font(17, False), fill=SUB)
        # 这一列放「旗下品牌」而不是剥了前缀的车系名：车系名会被清洗成 03/06、M9/S，
        # 观众读不出是什么车；品牌名本身信息清楚
        subs = row.get("members") or []
        sub_txt = "/".join(subs[:2]) + ("…" if len(subs) > 2 else "")
        d.text((560, y + 40), _truncate(d, sub_txt, _font(15, False), 150),
               font=_font(15, False), fill=SUB)
        d.text((820, y + 30), "%d 个" % row["series_count"], font=_font(28, True),
               fill=GOLD, anchor="ra")
        share = row["series_count"] / (sum(r["series_count"] for r in rows) or 1) * 100
        d.text((1000, y + 34), "%.1f%%" % share, font=_font(20, False), fill=SUB, anchor="ra")

    _warn_lines(d)
    im = _footer(im, d)
    return _save(im, rec["成图"], row_rects)


# ---------- 集团分层卡 ----------

def _render_branches(rec, rows):
    im = Image.new("RGB", (W, H), BG_BOT)
    d = ImageDraw.Draw(im)
    d._image = im
    _bg(im)
    _kicker(d, im)
    group_name = rec.get("主体名") or rec.get("标题", "").replace("品牌布局", "")
    total = sum(b["count"] for b in rows)
    d.text((W / 2, 196), "%s品牌布局" % group_name, font=_font(42, True),
           fill=INK, anchor="mm")
    d.text((W / 2, 258), "共 %d 个车系 · %d 个子品牌 · 本地车型库，非销量" % (total, len(rows)),
           font=_font(22, False), fill=SUB, anchor="mm")

    top, bot, gap = 340, 1640, 24
    n = len(rows)
    row_h = max(180, (bot - top - (n - 1) * gap) // n)
    row_rects = []
    for i, b in enumerate(rows):
        y = top + i * (row_h + gap)
        card_b = y + row_h
        row_rects.append([y, card_b])
        d.rounded_rectangle((40, y, 1040, card_b), radius=22, fill=PANEL)
        logo = assets.brand_logo(b["brand"], (76, 76))
        rep_img, _ = assets.brand_image(b["brand"])
        _paste_fallback(d, im, logo, rep_img, (72, y + 28, 156, y + 104), b["brand"])
        d.text((180, y + 30), _truncate(d, b["brand"], _font(30, True), 420),
               font=_font(30, True), fill=INK)
        d.text((180, y + 74), _truncate(d, b.get("sample") or "", _font(16, False), 420),
               font=_font(16, False), fill=SUB)
        d.text((1000, y + 30), "在售", font=_font(16, False), fill=SUB, anchor="ra")
        d.text((1000, y + 58), "%d 个" % b["count"], font=_font(32, True),
               fill=GOLD, anchor="ra")
        d.text((1000, y + 100), "新能源 %d 个" % b["ne"], font=_font(17, False),
               fill=SUB, anchor="ra")
        models = b.get("models", [])
        my = y + 132
        mw, mgap = 210, 16
        for j, m in enumerate(models):
            mx = 72 + j * (mw + mgap)
            car_im, _ = assets.series_image(m["name"], (200, 96))
            if car_im is not None:
                im.paste(car_im, (mx + (mw - car_im.width) // 2, my), car_im)
            else:
                d.rounded_rectangle((mx + mw // 2 - 34, my + 10,
                                     mx + mw // 2 + 34, my + 78),
                                    radius=10, fill=LOGO_BG, outline=LINE, width=1)
                d.text((mx + mw // 2, my + 44), (m["name"] or "?")[0],
                       font=_font(22, True), fill=SUB, anchor="mm")
            d.text((mx + mw // 2, my + 96),
                   _truncate(d, m["name"], _font(14, False), mw - 10),
                   font=_font(14, False), fill=SUB, anchor="mm")

    _warn_lines(d)
    im = _footer(im, d)
    return _save(im, rec["成图"], row_rects)


# ---------- 车型全览卡 ----------

def _render_detail(rec, items):
    im = Image.new("RGB", (W, H), BG_BOT)
    d = ImageDraw.Draw(im)
    d._image = im
    _bg(im)
    _kicker(d, im)
    subject = rec.get("主体名") or rec.get("标题", "").replace("在售车型全览", "")
    title = "%s在售车型全览" % subject
    tf = _font(42, True)
    logo = assets.brand_logo(subject, (56, 56))
    if logo is not None:
        lw = 56
        tx0 = W / 2 - d.textlength(title, font=tf) / 2
        im.paste(logo, (int(tx0 - lw - 14), 196 - lw // 2), logo)
    d.text((W / 2, 196), title, font=tf, fill=INK, anchor="mm")

    page = int(rec.get("页码", 1))
    total_pages = int(rec.get("总页数", 1))
    start = (page - 1) * MAX_CELLS
    shown = items[start:start + MAX_CELLS]
    page_tag = "第 %d/%d 页 · " % (page, total_pages) if total_pages > 1 else ""
    d.text((W / 2, 258), "共 %d 个车系 · %s本地车型库，非销量" % (len(items), page_tag),
           font=_font(22, False), fill=SUB, anchor="mm")

    cols = 2
    grid_top, grid_bot = 330, 1640
    cell_w = (1080 - 80 - 30) // cols
    rows = math.ceil(len(shown) / cols)
    gapy = 18
    cell_h = max(150, (grid_bot - grid_top - (rows - 1) * gapy) // rows)
    row_rects = []
    for r in range(rows):
        y0 = grid_top + r * (cell_h + gapy)
        row_rects.append([y0, y0 + cell_h])
    for idx, it in enumerate(shown):
        name = it["name"]
        r, c = divmod(idx, cols)
        x0 = 40 + c * (cell_w + 30)
        y0 = grid_top + r * (cell_h + gapy)
        d.rounded_rectangle((x0, y0, x0 + cell_w, y0 + cell_h), radius=20, fill=PANEL)
        img_h = cell_h - 92
        car_im, _ = assets.series_image(name, (cell_w - 40, img_h))
        if car_im is not None:
            px = x0 + (cell_w - car_im.width) // 2
            py = y0 + 14 + (img_h - car_im.height) // 2
            im.paste(car_im, (px, py), car_im)
        else:
            d.rounded_rectangle((x0 + cell_w // 2 - 40, y0 + 22,
                                 x0 + cell_w // 2 + 40, y0 + 22 + 72),
                                radius=12, fill=LOGO_BG, outline=LINE, width=1)
            d.text((x0 + cell_w // 2, y0 + 58), (name or "?").strip()[:1],
                   font=_font(26, True), fill=SUB, anchor="mm")
        d.text((x0 + cell_w // 2, y0 + cell_h - 52),
               _truncate(d, name, _font(20, True), cell_w - 24),
               font=_font(20, True), fill=INK, anchor="mm")
        tag_txt = "%s·%s" % (it.get("energy") or "—", it.get("level") or "—")
        d.text((x0 + 22, y0 + cell_h - 24),
               _truncate(d, tag_txt, _font(16, False), cell_w - 150),
               font=_font(16, False), fill=SUB)
        price_txt = _price_txt(it.get("price"))
        pw = d.textlength(price_txt, font=_font(16, False))
        d.text((x0 + cell_w - 22 - pw, y0 + cell_h - 24), price_txt,
               font=_font(16, False), fill=GOLD)

    _warn_lines(d)
    im = _footer(im, d)
    return _save(im, rec["成图"], row_rects)


def render_card(rec, idx=0):
    """按 卡型 分派出图，返回成图绝对路径。"""
    data = snapshot.resolve(rec)
    rows, items = data["rows"], data["items"]
    kind = rec.get("卡型")
    if kind == "branches":
        return _render_branches(rec, rows)
    if kind == "detail":
        return _render_detail(rec, items)
    return _render_overview(rec, rows)
