# -*- coding: utf-8 -*-
"""深蓝科技风对比卡样例（独立脚本，不并入生产链路）

对标：深蓝渐变 + 斜向光束背景；金色车名 + 立体 VS；透明车图悬浮 + 简化尺寸标注；
左右深蓝半透明面板三栏参数；胜方绿色高亮。仅出样例核对观感。
"""
import csv
import os
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE = r"D:\work\副业\ai_-car\新探索"
MASTER = os.path.join(BASE, "02_参数库", "车型配置总表.csv")
IMGS = os.path.join(BASE, "01_素材库", "车图")
OUT = os.path.join(BASE, "03_对比方案", "深蓝风样例")
os.makedirs(OUT, exist_ok=True)

W, H = 1080, 1920

FB = r"C:\Windows\Fonts\msyhbd.ttc"
FR = r"C:\Windows\Fonts\msyh.ttc"

# 配色
BG_TOP = (13, 42, 85)
BG_MID = (8, 26, 54)
BG_BOT = (5, 18, 38)
GOLD = (245, 197, 66)
INK = (255, 255, 255)
SUB = (150, 175, 205)
LABEL = (191, 208, 230)
WIN_GREEN = (62, 213, 152)
PANEL = (18, 44, 82, 178)
LINE = (60, 96, 140)
BEAM = (46, 102, 168)


def font(size, bold=True):
    try:
        return ImageFont.truetype(FB if bold else FR, size)
    except Exception:
        return ImageFont.load_default()


def fit(d, s, maxw, size, bold=True, floor=12):
    while size > floor:
        ft = font(size, bold)
        bb = d.textbbox((0, 0), s, font=ft)
        if bb[2] - bb[0] <= maxw:
            return ft
        size -= 1
    return font(floor, bold)


def ctext(d, cx, y, s, ft, fill):
    bb = d.textbbox((0, 0), s, font=ft)
    d.text((cx - (bb[2] - bb[0]) / 2 - bb[0], y), s, font=ft, fill=fill)


def rtext(d, rx, y, s, ft, fill):
    bb = d.textbbox((0, 0), s, font=ft)
    d.text((rx - (bb[2] - bb[0]) - bb[0], y), s, font=ft, fill=fill)


def load_rows():
    return list(csv.DictReader(open(MASTER, encoding="utf-8-sig", newline="")))


def pick(rows, car, trim_key, prefer=None):
    hit = [r for r in rows if r["car"] == car and trim_key in (r.get("trim") or "")]
    if prefer:
        for r in hit:
            if prefer(r):
                return r
    return hit[0] if hit else None


def hex_list(r):
    v = r.get("长*宽*高(mm)") or ""
    return v.replace("*", "×").replace(" ", "")


def make_bg():
    """深蓝竖向渐变 + 斜向光束"""
    im = Image.new("RGB", (W, H), BG_BOT)
    d = ImageDraw.Draw(im)
    for y in range(H):
        t = y / H
        if t < 0.5:
            k = t / 0.5
            c = tuple(int(BG_TOP[i] + (BG_MID[i] - BG_TOP[i]) * k) for i in range(3))
        else:
            k = (t - 0.5) / 0.5
            c = tuple(int(BG_MID[i] + (BG_BOT[i] - BG_MID[i]) * k) for i in range(3))
        d.line([(0, y), (W, y)], fill=c)
    # 斜向光束（半透明叠层）
    beam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(beam)
    for i, x0 in enumerate((-200, 180, 520, 860)):
        bd.polygon([(x0, 0), (x0 + 130, 0), (x0 - 260, H), (x0 - 390, H)],
                   fill=BEAM + (26,))
    im.paste(Image.alpha_composite(im.convert("RGBA"), beam).convert("RGB"), (0, 0))
    # 顶部径向亮光
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((W / 2 - 420, -260, W / 2 + 420, 360), fill=(90, 150, 220, 40))
    glow = glow.filter(ImageFilter.GaussianBlur(60))
    im = Image.alpha_composite(im.convert("RGBA"), glow).convert("RGB")
    return im


def main():
    rows = load_rows()
    ra = pick(rows, "丰田凯美瑞", "2.0HGVP")
    rb = pick(rows, "丰田亚洲龙", "臻选版",
              prefer=lambda r: "双擎" in (r.get("trim") or "") and r.get("液晶仪表尺寸") == "7英寸")

    # ---- 对比行：(标签, 左值, 右值, 胜方 -1左 / 1右 / 0平) ----
    items = [
        ("车型/价格", "%s  %s" % (ra["trim"].split(" ")[-1], ra["price"]),
         "%s  %s" % (rb["trim"].split(" ")[-1], rb["price"]), 0),
        ("动力系统", "2.0L 双擎 油电混动", "2.0L 双擎 油电混动", 0),
        ("百公里油耗", "%s L (WLTC)" % ra["WLTC综合油耗(L/100km)"],
         "%s L (WLTC)" % rb["WLTC综合油耗(L/100km)"], -1),
        ("系统功率", "%s kW" % ra["系统综合功率(kW)"], "%s kW" % rb["系统综合功率(kW)"], 0),
        ("辅助驾驶", "L2  倒车影像", "L2  无影像", -1),
        ("隔音玻璃", "前排+后排", "无", -1),
        ("仪表", "%s" % (ra.get("液晶仪表尺寸") or "—"), "%s" % (rb.get("液晶仪表尺寸") or "—"), -1),
        ("中控屏", "%s" % ra["中控屏幕尺寸"], "%s" % rb["中控屏幕尺寸"], -1),
        ("座椅", "仿皮 前排电动", "真皮仿皮 前排加热", 1),
    ]

    im = make_bg()
    d = ImageDraw.Draw(im)

    # 标题
    ctext(d, W / 2, 108, "20万级 凯美瑞和亚洲龙怎么选？", fit(d, "20万级 凯美瑞和亚洲龙怎么选？", 950, 48), INK)
    ctext(d, W / 2, 182, "油电混动 · 中型轿车 · 双擎对比", font(24, False), SUB)

    # 车名 + 立体 VS
    ctext(d, 270, 250, "凯美瑞双擎", fit(d, "凯美瑞双擎", 420, 36), GOLD)
    ctext(d, 810, 250, "亚洲龙双擎", fit(d, "亚洲龙双擎", 420, 36), GOLD)
    # 车名下蓝色横线
    d.line([(96, 312), (444, 312)], fill=BEAM + (255,), width=4)
    d.line([(636, 312), (984, 312)], fill=BEAM + (255,), width=4)
    vs = font(52)
    bb = d.textbbox((0, 0), "VS", font=vs)
    vw, vh = bb[2] - bb[0], bb[3] - bb[1]
    vx, vy = W / 2, 268
    d.text((vx - vw / 2 - bb[0], vy - vh / 2 - bb[1]), "VS", font=vs, fill=INK,
           stroke_width=2, stroke_fill=BEAM)

    # 车图 + 简化尺寸标注
    cars = ((ra, 270, "丰田_凯美瑞_45.png"), (rb, 810, "丰田_亚洲龙_45.png"))
    for r, cx, fn in cars:
        p = os.path.join(IMGS, fn)
        if os.path.exists(p):
            car = Image.open(p).convert("RGBA")
            car.thumbnail((430, 250), Image.LANCZOS)
            x = int(cx - car.width / 2)
            y = 360 + (250 - car.height) // 2
            im.paste(car, (x, y), car)
        # 轴距（车图上方）
        ctext(d, cx, 330, "轴距 %smm" % r["轴距(mm)"], font(22, False), SUB)
        # 长宽高（车图下方）
        ctext(d, cx, 628, hex_list(r), font(22, False), SUB)

    # 双面板
    panel_top, panel_bot = 700, 1490
    d.rounded_rectangle((24, panel_top, 516, panel_bot), radius=26, fill=PANEL)
    d.rounded_rectangle((564, panel_top, 1056, panel_bot), radius=26, fill=PANEL)

    n = len(items)
    rh = int((panel_bot - panel_top - 40) / n)
    y = panel_top + 20
    for label, va, vb, win in items:
        vy = y + (rh - 40) / 2
        fa = fit(d, va, 300, 27, bold=True)
        fb = fit(d, vb, 300, 27, bold=True)
        rtext(d, 428, vy, va, fa, WIN_GREEN if win < 0 else INK)
        d.text((652, vy - 2), vb, font=fb, fill=WIN_GREEN if win > 0 else INK)
        # 中间标签
        lf = fit(d, label, 170, 21, bold=True)
        lb = d.textbbox((0, 0), label, font=lf)
        lw = lb[2] - lb[0]
        d.rounded_rectangle((W / 2 - lw / 2 - 16, vy - 2, W / 2 + lw / 2 + 16, vy + 44),
                            radius=22, fill=(10, 30, 58, 220), outline=LINE, width=1)
        d.text((W / 2 - lw / 2 - lb[0], vy + (44 - (lb[3] - lb[1])) / 2 - lb[1]),
               label, font=lf, fill=LABEL)
        y += rh
        if y < panel_bot:
            d.line([(120, y - 14), (960, y - 14)], fill=LINE, width=1)

    # 底部定性 + CTA
    ctext(d, W / 2, 1530, "凯美瑞胜 5 · 亚洲龙胜 1 · 持平 3", font(26), INK)
    ctext(d, W / 2, 1600, "评论区说说你选哪台", font(26, False), SUB)

    out = os.path.join(OUT, "深蓝风样例_凯美瑞vs亚洲龙.png")
    im.save(out)
    print("saved:", out)
    return out


if __name__ == "__main__":
    main()
