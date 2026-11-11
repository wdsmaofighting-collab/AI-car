r"""竖屏车型对比图 v2 —— 简约白底、双车并排、10 项参数中间标签式

用法：
  python make_vs_card2.py --json 03_对比方案/A_vs_B.json --out 03_对比方案/A_vs_B_对比图.png
JSON 结构：
  { "title": "...", "sub": "...",
    "a": {"name": "...", "trim": "...", "year": "...", "img": "...", "price": "11.99万"},
    "b": {...},
    "rows": [["轴距", "2825mm", "2825mm"], ...] }
"""
import argparse
import json
import os
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920

BG = (255, 255, 255)
INK = (17, 24, 39)          # 主文字
SUB = (148, 163, 184)       # 次文字
LINE = (235, 238, 242)      # 分隔线
CHIP_BG = (244, 246, 248)   # 中间标签底
CHIP_TX = (100, 116, 139)   # 中间标签字
GOLD = (155, 122, 74)       # 强调色（暗金）
PRICE = (17, 24, 39)

FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
FONT_REG = r"C:\Windows\Fonts\msyh.ttc"

def f(size, bold=True):
    try:
        return ImageFont.truetype(FONT_BOLD if bold else FONT_REG, size)
    except Exception:
        return ImageFont.load_default()


def fit(draw, s, max_w, size, bold=True, floor=13):
    """按可用宽度自动缩字号"""
    while size > floor:
        ft = f(size, bold)
        bb = draw.textbbox((0, 0), s, font=ft)
        if bb[2] - bb[0] <= max_w:
            return ft
        size -= 1
    return f(floor, bold)


def center_text(draw, cx, y, s, font, fill):
    bb = draw.textbbox((0, 0), s, font=font)
    draw.text((cx - (bb[2] - bb[0]) / 2 - bb[0], y), s, font=font, fill=fill)


def right_text(draw, rx, y, s, font, fill):
    bb = draw.textbbox((0, 0), s, font=font)
    draw.text((rx - (bb[2] - bb[0]) - bb[0], y), s, font=font, fill=fill)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    d = json.load(open(args.json, encoding="utf-8"))
    a, b = d["a"], d["b"]
    rows = d["rows"]

    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)

    # ---------- 标题 ----------
    center_text(draw, W / 2, 78, "同 级 对 比", f(26, False), SUB)
    title = d["title"]
    center_text(draw, W / 2, 122, title, fit(draw, title, 940, 54), INK)
    center_text(draw, W / 2, 200, d["sub"], f(30, False), SUB)

    # ---------- 双车并排 ----------
    cy_top, cw = 262, 520
    for item, cx in ((a, 270), (b, 810)):
        p = item["img"]
        car = Image.open(p).convert("RGBA")
        car.thumbnail((470, 300), Image.LANCZOS)
        img.paste(car, (int(cx - car.width / 2), int(cy_top + (300 - car.height) / 2)), car)

        nm_f = fit(draw, item["name"], cw - 20, 34)
        center_text(draw, cx, 578, item["name"], nm_f, INK)

        cfg = "%s %s" % (item["year"], item["trim"])
        cfg_f = fit(draw, cfg, cw - 20, 19, bold=False)
        center_text(draw, cx, 624, cfg, cfg_f, SUB)

    # 价格行
    pa_f, pb_f = f(34), f(34)
    center_text(draw, 270, 660, a["price"], pa_f, GOLD)
    center_text(draw, 810, 660, b["price"], pb_f, GOLD)

    draw.line([(120, 726), (960, 726)], fill=LINE, width=2)

    # ---------- 参数表 ----------
    y = 756
    rh = 104
    chip_w, chip_h = 176, 46
    for label, va, vb in rows:
        va_f = fit(draw, va, 300, 30)
        right_text(draw, 430, y + 2, va, va_f, INK)

        vb_f = fit(draw, vb, 310, 30)
        draw.text((650, y + 2), vb, font=vb_f, fill=INK)

        # 中间标签胶囊
        cxp = 540
        draw.rounded_rectangle((cxp - chip_w / 2, y + 6, cxp + chip_w / 2, y + chip_h + 6),
                               radius=chip_h / 2, fill=CHIP_BG)
        lab_f = fit(draw, label, chip_w - 18, 20, bold=False)
        bb = draw.textbbox((0, 0), label, font=lab_f)
        draw.text((cxp - (bb[2] - bb[0]) / 2 - bb[0], y + 6 + (chip_h - (bb[3] - bb[1])) / 2 - bb[1]),
                  label, font=lab_f, fill=CHIP_TX)

        y += rh
        draw.line([(120, y - 22), (960, y - 22)], fill=LINE, width=1)

    # ---------- 底注（用户要求去掉来源） ----------
    if d.get("foot"):
        center_text(draw, W / 2, y + 10, d["foot"], f(22, False), SUB)

    img.save(args.out)
    print("saved:", args.out, img.size, "rows=%d" % len(rows))


if __name__ == "__main__":
    main()
