# -*- coding: utf-8 -*-
"""按指定文案重绘某张图的车牌。

两种取图模式：
  raw    读 车图_原图 目录的未换牌原图（牌面最干净，最适合一次成型）
  final  读 车图 目录的已换牌成品，在原牌位置重贴（原图已删除后的替代方案）

不传 --mode 时自动判断：原图在就用 raw，不在就回落 final。

用法：
  python relabel_plate.py --src 吉利豪越L_2026款_45.png --plate 吉利豪越L --mode final
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PIL import Image, ImageDraw

import fetch_and_replate as fr

# 车牌黄底的三档判定阈值，从严到宽依次尝试
THRESHOLDS = [(185, 135, 115), (170, 120, 130), (150, 110, 120)]


def locate(im):
    for th in THRESHOLDS:
        box = fr.find_plate(im, th=th)
        if box:
            return box, th
    return None, None


def parse_bg(s):
    """'#FED400' 或 '254,212,0' → (254,212,0)"""
    s = s.strip().lstrip("#")
    if "," in s:
        return tuple(int(v) for v in s.split(","))
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


def replate(src_stem, out_stem, plate, mode=None, dry=False, box=None, bg_hex=None):
    raw_path = os.path.join(fr.DIR_RAW, src_stem)
    final_path = os.path.join(fr.DIR_FINAL, src_stem)
    # 允许传绝对路径（便于输出到临时目录做验证，不污染交付图）
    if os.path.isabs(src_stem):
        raw_path = final_path = src_stem

    if mode is None:
        mode = "raw" if os.path.exists(raw_path) else "final"
    src = raw_path if mode == "raw" else final_path
    if not os.path.exists(src):
        raise SystemExit("找不到源图(%s): %s" % (mode, src))

    im = Image.open(src).convert("RGBA")
    if box:
        th = THRESHOLDS[-1]
    else:
        box, th = locate(im)
    if not box:
        raise SystemExit("车牌未定位: %s" % src_stem)

    # 底色默认沿用原牌采样色；传 --bg 时强制统一为素材库标准黄，
    # 避免不同车原牌照偏米黄/偏橙，一批图里牌色不统一
    bg = parse_bg(bg_hex) if bg_hex else fr.pick_bg(im, box, th)
    draw = ImageDraw.Draw(im)
    # 成品模式只外扩 1px：牌边缘本身已是干净的圆角矩形，多扩会反复吃掉车身
    pad = max(1, int(2 * im.size[0] / 640)) if mode == "raw" else 1
    draw.rounded_rectangle(
        (box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad),
        radius=int((box[3] - box[1]) * 0.12),
        fill=bg,
    )
    fr.draw_text(draw, im, box, plate)

    if dry:
        print("dry-run mode=%s bbox=%s plate=%s" % (mode, box, plate))
        return None

    out = out_stem if os.path.isabs(out_stem) else os.path.join(fr.DIR_FINAL, out_stem)
    im.save(out)
    print("saved: %s  mode=%s  bbox=%s  plate=%s" % (out, mode, box, plate))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", default=None, help="默认覆盖源文件")
    ap.add_argument("--plate", required=True)
    ap.add_argument("--mode", choices=["raw", "final"], default=None)
    ap.add_argument("--box", help="手动车牌框 x1,y1,x2,y2（logo 小牌自动定位失败时用）")
    ap.add_argument("--bg", help="强制车牌照底色，如 #FED400 或 254,212,0；不传则沿用原牌采样色")
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    box = tuple(int(v) for v in args.box.split(",")) if args.box else None
    replate(args.src, args.out or args.src, args.plate, args.mode, args.dry, box, args.bg)


if __name__ == "__main__":
    main()
