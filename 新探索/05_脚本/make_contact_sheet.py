# -*- coding: utf-8 -*-
"""把成品车图拼成对照总览（可按文件名前缀筛选品牌），用于人工验收换牌效果

用法：python make_contact_sheet.py --prefix "吉利" --out "吉利25款_换牌效果总览.png"
"""
import argparse
import os
from PIL import Image, ImageDraw, ImageFont

BASE = r"D:\work\副业\ai_-car\新探索"
SRC = os.path.join(BASE, "01_素材库", "车图")
OUT_DIR = os.path.join(BASE, "06_文档")

COLS = 5
CELL_W, CELL_H = 372, 248
LABEL_H = 34
PAD = 10
FONT_PATH = r"C:\Windows\Fonts\msyh.ttc"


def load_font(size):
    try:
        return ImageFont.truetype(FONT_PATH, size)
    except Exception:
        return ImageFont.load_default()


ap = argparse.ArgumentParser()
ap.add_argument("--prefix", default="", help="逗号分隔的文件名前缀，留空=全部")
ap.add_argument("--out", required=True)
args = ap.parse_args()

prefixes = [p.strip() for p in args.prefix.split(",") if p.strip()]
files = [f for f in sorted(os.listdir(SRC))
         if f.lower().endswith(".png") and (not prefixes or any(f.startswith(p) for p in prefixes))]

rows = (len(files) + COLS - 1) // COLS
W = COLS * (CELL_W + PAD) + PAD
H = rows * (CELL_H + LABEL_H + PAD) + PAD
sheet = Image.new("RGB", (W, H), (242, 242, 242))
draw = ImageDraw.Draw(sheet)
font = load_font(20)

for i, name in enumerate(files):
    r, c = divmod(i, COLS)
    x = PAD + c * (CELL_W + PAD)
    y = PAD + r * (CELL_H + LABEL_H + PAD)
    im = Image.open(os.path.join(SRC, name)).convert("RGBA")
    im.thumbnail((CELL_W, CELL_H), Image.LANCZOS)
    bg = Image.new("RGBA", (CELL_W, CELL_H), (255, 255, 255, 255))
    bg.alpha_composite(im, ((CELL_W - im.width) // 2, (CELL_H - im.height) // 2))
    sheet.paste(bg.convert("RGB"), (x, y))
    label = name.replace("_45.png", "").replace(".png", "")
    draw.text((x + 6, y + CELL_H + 4), label, font=font, fill=(30, 30, 30))

os.makedirs(OUT_DIR, exist_ok=True)
out = os.path.join(OUT_DIR, args.out)
sheet.save(out)
print("保存:", out, sheet.size, "共", len(files), "张")
