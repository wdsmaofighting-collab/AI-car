# -*- coding: utf-8 -*-
"""按指定文案重绘某张图的车牌（用于「懂车帝车系名」与实际车型名不一致、或需修正重复字）

用法：
  python relabel_plate.py --src 奇瑞QQ_QQ3EV_45.png --out 奇瑞QQ_QQ3EV_45.png --plate 奇瑞QQ3EV
不传参数时走内置的 瑞虎8 → 瑞虎8PRO 示例。
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PIL import Image, ImageDraw

import fetch_and_replate as fr


def replate(src_stem, out_stem, plate):
    im = Image.open(os.path.join(fr.DIR_RAW, src_stem)).convert("RGBA")
    th = (185, 135, 115)
    box = fr.find_plate(im, th=th)
    if not box:
        th = (170, 120, 130)
        box = fr.find_plate(im, th=th)
    if not box:
        raise SystemExit("车牌未定位: %s" % src_stem)

    bg = fr.pick_bg(im, box, th)
    draw = ImageDraw.Draw(im)
    pad = max(1, int(2 * im.size[0] / 640))
    draw.rounded_rectangle((box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad),
                           radius=int((box[3] - box[1]) * 0.12), fill=bg)
    fr.draw_text(draw, im, box, plate)
    out = os.path.join(fr.DIR_FINAL, out_stem)
    im.save(out)
    print("saved:", out, "bbox:", box, "plate:", plate)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="奇瑞_瑞虎8_45.png")
    ap.add_argument("--out", default="奇瑞_瑞虎8PRO_45.png")
    ap.add_argument("--plate", default="奇瑞瑞虎8PRO")
    args = ap.parse_args()
    replate(args.src, args.out, args.plate)


if __name__ == "__main__":
    main()
