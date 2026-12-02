# -*- coding: utf-8 -*-
"""深蓝（深色）科技风 · 多配色样例

同一套版式，只换底色/车名色/面板/胜方色，一次出多套供挑选。
探索样例，不接正式链路；验收通过后再固化进生产绘制层。
"""
import csv
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE = r"D:\work\副业\ai_-car\新探索"
MASTER = os.path.join(BASE, "02_参数库", "车型配置总表.csv")
IMGS = os.path.join(BASE, "01_素材库", "车图")
OUT = os.path.join(BASE, "03_对比方案", "深蓝风样例", "配色")
os.makedirs(OUT, exist_ok=True)

W, H = 1080, 1920
FB = r"C:\Windows\Fonts\msyhbd.ttc"
FR = r"C:\Windows\Fonts\msyh.ttc"

# 每套：背景三段渐变 / 斜光束 / 车名金 / 面板 RGBA / 胜方绿 / 标签色 / 副标色
THEMES = {
    "01_科技蓝": dict(
        top=(13, 42, 85), mid=(8, 26, 54), bot=(5, 18, 38), beam=(46, 102, 168),
        gold=(245, 197, 66), panel=(18, 44, 82, 178), win=(62, 213, 152),
        label=(191, 208, 230), sub=(150, 175, 205)),
    "02_暗夜紫": dict(
        top=(30, 22, 56), mid=(17, 12, 33), bot=(11, 8, 25), beam=(104, 78, 150),
        gold=(201, 167, 240), panel=(42, 32, 72, 178), win=(110, 231, 216),
        label=(210, 196, 235), sub=(168, 152, 200)),
    "03_墨绿青": dict(
        top=(14, 46, 42), mid=(9, 30, 27), bot=(6, 23, 20), beam=(52, 116, 104),
        gold=(232, 201, 122), panel=(21, 58, 52, 178), win=(123, 224, 163),
        label=(196, 224, 210), sub=(150, 190, 176)),
    "04_酒红运动": dict(
        top=(51, 20, 24), mid=(30, 12, 14), bot=(22, 7, 9), beam=(150, 66, 66),
        gold=(242, 166, 90), panel=(62, 30, 34, 178), win=(255, 122, 107),
        label=(235, 196, 190), sub=(200, 150, 148)),
    "05_黑金豪华": dict(
        top=(26, 21, 16), mid=(16, 13, 10), bot=(10, 8, 5), beam=(120, 96, 56),
        gold=(240, 200, 96), panel=(42, 33, 21, 178), win=(255, 226, 150),
        label=(228, 214, 180), sub=(190, 172, 138)),
}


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
    return (r.get("长*宽*高(mm)") or "").replace("*", "×").replace(" ", "")


def make_bg(t):
    im = Image.new("RGB", (W, H), t["bot"])
    d = ImageDraw.Draw(im)
    for y in range(H):
        k = y / H
        if k < 0.5:
            p = k / 0.5
            c = tuple(int(t["top"][i] + (t["mid"][i] - t["top"][i]) * p) for i in range(3))
        else:
            p = (k - 0.5) / 0.5
            c = tuple(int(t["mid"][i] + (t["bot"][i] - t["mid"][i]) * p) for i in range(3))
        d.line([(0, y), (W, y)], fill=c)
    beam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(beam)
    for x0 in (-200, 180, 520, 860):
        bd.polygon([(x0, 0), (x0 + 130, 0), (x0 - 260, H), (x0 - 390, H)],
                   fill=t["beam"] + (26,))
    im = Image.alpha_composite(im.convert("RGBA"), beam).convert("RGB")
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((W / 2 - 420, -260, W / 2 + 420, 360),
                                 fill=t["beam"] + (40,))
    glow = glow.filter(ImageFilter.GaussianBlur(60))
    return Image.alpha_composite(im.convert("RGBA"), glow).convert("RGB")


def render(name, t, ra, rb, items):
    im = make_bg(t)
    d = ImageDraw.Draw(im)
    INK = (255, 255, 255)

    ctext(d, W / 2, 108, "20万级 凯美瑞和亚洲龙怎么选？",
          fit(d, "20万级 凯美瑞和亚洲龙怎么选？", 950, 48), INK)
    ctext(d, W / 2, 182, "油电混动 · 中型轿车 · 双擎对比", font(24, False), t["sub"])

    ctext(d, 270, 250, "凯美瑞双擎", fit(d, "凯美瑞双擎", 420, 36), t["gold"])
    ctext(d, 810, 250, "亚洲龙双擎", fit(d, "亚洲龙双擎", 420, 36), t["gold"])
    d.line([(96, 312), (444, 312)], fill=t["beam"] + (255,), width=4)
    d.line([(636, 312), (984, 312)], fill=t["beam"] + (255,), width=4)
    vs = font(52)
    bb = d.textbbox((0, 0), "VS", font=vs)
    vw, vh = bb[2] - bb[0], bb[3] - bb[1]
    d.text((W / 2 - vw / 2 - bb[0], 268 - vh / 2 - bb[1]), "VS", font=vs,
           fill=INK, stroke_width=2, stroke_fill=t["beam"])

    for r, cx, fn in ((ra, 270, "丰田_凯美瑞_45.png"), (rb, 810, "丰田_亚洲龙_45.png")):
        p = os.path.join(IMGS, fn)
        if os.path.exists(p):
            car = Image.open(p).convert("RGBA")
            car.thumbnail((430, 250), Image.LANCZOS)
            im.paste(car, (int(cx - car.width / 2), 360 + (250 - car.height) // 2), car)
        ctext(d, cx, 330, "轴距 %smm" % r["轴距(mm)"], font(22, False), t["sub"])
        ctext(d, cx, 628, hex_list(r), font(22, False), t["sub"])

    panel_top, panel_bot = 700, 1490
    d.rounded_rectangle((24, panel_top, 516, panel_bot), radius=26, fill=t["panel"])
    d.rounded_rectangle((564, panel_top, 1056, panel_bot), radius=26, fill=t["panel"])

    n = len(items)
    rh = int((panel_bot - panel_top - 40) / n)
    y = panel_top + 20
    for label, va, vb, win in items:
        vy = y + (rh - 40) / 2
        rtext(d, 428, vy, va, fit(d, va, 300, 27, True), t["win"] if win < 0 else INK)
        d.text((652, vy - 2), vb, font=fit(d, vb, 300, 27, True),
               fill=t["win"] if win > 0 else INK)
        lf = fit(d, label, 170, 21, True)
        lb = d.textbbox((0, 0), label, font=lf)
        lw = lb[2] - lb[0]
        d.rounded_rectangle((W / 2 - lw / 2 - 16, vy - 2, W / 2 + lw / 2 + 16, vy + 44),
                            radius=22, fill=(10, 30, 58, 220), outline=t["beam"], width=1)
        d.text((W / 2 - lw / 2 - lb[0], vy + (44 - (lb[3] - lb[1])) / 2 - lb[1]),
               label, font=lf, fill=t["label"])
        y += rh
        if y < panel_bot:
            d.line([(120, y - 14), (960, y - 14)], fill=t["beam"], width=1)

    ctext(d, W / 2, 1530, "凯美瑞胜 5 · 亚洲龙胜 1 · 持平 3", font(26), INK)
    ctext(d, W / 2, 1600, "评论区说说你选哪台", font(26, False), t["sub"])

    out = os.path.join(OUT, "深蓝风_%s.png" % name)
    im.save(out)
    print("saved:", out)


def main():
    rows = load_rows()
    ra = pick(rows, "丰田凯美瑞", "2.0HGVP")
    rb = pick(rows, "丰田亚洲龙", "臻选版",
              prefer=lambda r: "双擎" in (r.get("trim") or "") and r.get("液晶仪表尺寸") == "7英寸")
    items = [
        ("车型/价格", "%s  %s" % (ra["trim"].split(" ")[-1], ra["price"]),
         "%s  %s" % (rb["trim"].split(" ")[-1], rb["price"]), 0),
        ("动力系统", "2.0L 双擎 油电混动", "2.0L 双擎 油电混动", 0),
        ("百公里油耗", "%s L (WLTC)" % ra["WLTC综合油耗(L/100km)"],
         "%s L (WLTC)" % rb["WLTC综合油耗(L/100km)"], -1),
        ("系统功率", "%s kW" % ra["系统综合功率(kW)"], "%s kW" % rb["系统综合功率(kW)"], 0),
        ("辅助驾驶", "L2  倒车影像", "L2  无影像", -1),
        ("隔音玻璃", "前排+后排", "无", -1),
        ("仪表", "%s" % (ra.get("液晶仪表尺寸") or "—"),
         "%s" % (rb.get("液晶仪表尺寸") or "—"), -1),
        ("中控屏", "%s" % ra["中控屏幕尺寸"], "%s" % rb["中控屏幕尺寸"], -1),
        ("座椅", "仿皮 前排电动", "真皮仿皮 前排加热", 1),
    ]
    for name, t in THEMES.items():
        render(name, t, ra, rb, items)


if __name__ == "__main__":
    main()
