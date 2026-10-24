#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
双车对比图渲染（compare_card.py 首版 · A档 45°/正前 同方位单角度对比）
版式：竖版 1080×1440，顶部钩子标题 + A块(车名/指导价/车图/尺寸4项) + B块(同上)
复用深紫金体系；数据从 compare_<A>_<B>.json 读取（真实数据，含 source）。
用法：
  python3 compare_card.py --json data/compare_tank700_m9.json --out compare_tank700_m9.png
"""
import argparse, json, os
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920

def font(size, bold=False):
    cands = [
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/Helvetica.ttc",
    ]
    for p in cands:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                continue
    return ImageFont.load_default()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", required=True)
    ap.add_argument("--out", default="compare_card.png")
    args = ap.parse_args()
    d = json.load(open(args.json, encoding="utf-8"))
    A, B = d["A"], d["B"]

    # 深紫金背景
    img = Image.new("RGB", (W, H), "#120d22")
    # 顶部渐变（径向近似：分层色带）
    draw = ImageDraw.Draw(img)
    for i in range(H):
        r = 18 + 34 * (i / H); g = 13 + 24 * (i / H); b = 34 + 13 * (i / H)
        draw.line([(0, i), (W, i)], fill=(int(r), int(g), int(b)))

    def center_text(dr, y, text, size, color, bold=True, x0=0, x1=W):
        f = font(size, bold)
        w = dr.textlength(text, font=f)
        dr.text(((x0 + x1 - w) / 2, y), text, font=f, fill=color)

    # 品牌区
    center_text(draw, 40, "AI评车 · 看懂车，不踩坑", 26, "#ffd76a")
    # 钩子标题
    title = d.get("title", "双车对比")
    center_text(draw, 96, title, 44, "#ffffff")
    sub = d.get("subtitle", "")
    if sub:
        center_text(draw, 160, sub, 24, (255, 255, 255, 140))

    # 每辆车块：车图(等宽 900×506) + 车名/指导价 + 尺寸4格
    block_y0, block_h = 230, 760
    for i, car in enumerate([A, B]):
        y = block_y0 + i * block_h
        # 车名 + 指导价
        nm = car["name"]
        price = car["price"]  # 例 "50.80万起"
        f_nm = font(40, True)
        f_pr = font(26, True)
        draw.text((60, y), nm, font=f_nm, fill="#ffffff")
        w_pr = draw.textlength(price, font=f_pr)
        draw.text((W - 60 - w_pr, y + 12), price, font=f_pr, fill="#ffd76a")
        # 车图
        im = Image.open(car["image"]).convert("RGB")
        # 统一裁切为 16:9 并等宽显示（同方位观感）
        tw, th = 900, 506
        iw, ih = im.size
        scale = max(tw / iw, th / ih)
        nw, nh = int(iw * scale), int(ih * scale)
        im = im.resize((nw, nh), Image.LANCZOS)
        x0 = (nw - tw) // 2; y0 = (nh - th) // 2
        im = im.crop((x0, y0, x0 + tw, y0 + th))
        img.paste(im, (60, y + 80))
        # 尺寸4项
        dims = car["dims"]  # [["车长",5105],["车宽",2061],["车高",1985],["轴距",3000]]
        cell_w = (W - 120 - 3 * 12) // 4
        for j, (k, v) in enumerate(dims):
            cx = 60 + j * (cell_w + 12)
            cy = y + 650
            draw.rounded_rectangle([cx, cy, cx + cell_w, cy + 96], radius=12,
                                   fill=(255, 255, 255, 20) if False else (46, 33, 80))
            f_k = font(20); f_v = font(34, True)
            kw = draw.textlength(k, font=f_k)
            draw.text((cx + (cell_w - kw) / 2, cy + 12), k, font=f_k, fill=(203, 184, 255))
            vv = f"{v}mm"
            vw = draw.textlength(vv, font=f_v)
            draw.text((cx + (cell_w - vw) / 2, cy + 44), vv, font=f_v, fill=(255, 215, 106))

    # 数据来源
    center_text(draw, H - 56, d.get("source", "数据来源：懂车帝公开数据"), 20, (255, 255, 255, 107))
    img.save(args.out)
    print("OK:", args.out, img.size)

if __name__ == "__main__":
    main()
