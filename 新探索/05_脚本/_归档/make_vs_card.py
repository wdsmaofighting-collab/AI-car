r"""生成竖屏车型对比图（单图双卡版式，参考 新探索/示例 方式1）

用法：
  python make_vs_card.py --json 02_参数库/ah_对比_A_vs_B.json --out 03_对比方案/xx.png
  可选 --intro "引子文案" --title "主标题" --img-a --img-b --price-a --price-b
不传 --json 时沿用内置的豪越L vs 瑞虎8 PRO 示例。
"""
import argparse
import glob
import json
import os
from PIL import Image, ImageDraw, ImageFont

BASE = r"D:\work\副业\ai_-car\新探索"
CAR_DIR = os.path.join(BASE, "01_素材库", "车图")
OUT_DIR = os.path.join(BASE, "03_对比方案")

W, H = 1080, 1920
BG_TOP, BG_BOT = (246, 247, 249), (255, 255, 255)
CARD_BG = (255, 255, 255)
CARD_BORDER = (228, 231, 236)
TEXT_DARK = (17, 17, 17)
TEXT_GREY = (130, 136, 146)
PRICE_RED = (226, 59, 46)
CAP_TOP_BG = (255, 255, 255)
CAP_TOP_LINE = (213, 216, 222)
CAP_BOT_BG = (47, 52, 59)

FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
FONT_REG = r"C:\Windows\Fonts\msyh.ttc"


def f(path, size):
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def text_center(draw, cx, y, s, font, fill):
    bb = draw.textbbox((0, 0), s, font=font)
    draw.text((cx - (bb[2] - bb[0]) / 2 - bb[0], y), s, font=font, fill=fill)


def draw_card(img, draw, top, car_png, name, price, specs):
    x0, y0, x1, y1 = 40, top, 1040, top + 680
    draw.rounded_rectangle((x0, y0, x1, y1), radius=28, fill=CARD_BG, outline=CARD_BORDER, width=2)

    fn_name = f(FONT_BOLD, 54)
    fn_price = f(FONT_BOLD, 40)
    draw.text((x0 + 44, y0 + 34), name, font=fn_name, fill=TEXT_DARK)
    bb = draw.textbbox((0, 0), price, font=fn_price)
    draw.text((x1 - 44 - (bb[2] - bb[0]), y0 + 46), price, font=fn_price, fill=PRICE_RED)

    car = Image.open(car_png).convert("RGBA")
    car.thumbnail((620, 400), Image.LANCZOS)
    px = x0 + (1000 - car.width) // 2
    py = y0 + 118 + (400 - car.height) // 2
    img.paste(car, (px, py), car)

    cap_w, cap_h, gap = 220, 100, 20
    total = cap_w * 4 + gap * 3
    sx = x0 + (1000 - total) // 2
    cy = y0 + 556
    fn_cap_l = f(FONT_REG, 27)
    fn_cap_v = f(FONT_BOLD, 40)
    for i, (label, value) in enumerate(specs):
        cx = sx + i * (cap_w + gap)
        draw.rounded_rectangle((cx, cy, cx + cap_w, cy + cap_h), radius=10, fill=CAP_BOT_BG)
        draw.rounded_rectangle((cx + 2, cy + 2, cx + cap_w - 2, cy + cap_h // 2 + 8), radius=8,
                               fill=CAP_TOP_BG)
        draw.rounded_rectangle((cx, cy, cx + cap_w, cy + cap_h), radius=10,
                               outline=CAP_TOP_LINE, width=2)
        bb = draw.textbbox((0, 0), label, font=fn_cap_l)
        draw.text((cx + (cap_w - (bb[2] - bb[0])) / 2 - bb[0], cy + 9), label, font=fn_cap_l, fill=TEXT_GREY)
        bb = draw.textbbox((0, 0), value, font=fn_cap_v)
        draw.text((cx + (cap_w - (bb[2] - bb[0])) / 2 - bb[0], cy + 52), value, font=fn_cap_v,
                  fill=(255, 255, 255))


def find_car_img(*keywords):
    """在车图目录按关键词模糊找图，返回命中的第一个"""
    names = sorted(os.listdir(CAR_DIR))
    for kw in keywords:
        hits = [n for n in names if all(k in n for k in kw.split("|"))]
        if hits:
            return os.path.join(CAR_DIR, hits[0])
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--intro", default="")
    ap.add_argument("--title", default="")
    ap.add_argument("--img-a", default="")
    ap.add_argument("--img-b", default="")
    ap.add_argument("--price-a", default="")
    ap.add_argument("--price-b", default="")
    ap.add_argument("--name-a", default="")
    ap.add_argument("--name-b", default="")
    ap.add_argument("--src", default="参数/价格：汽车之家车系参数页（免登录抓取）  车图：懂车帝官方车系图（已替换车牌）")
    args = ap.parse_args()

    if args.json:
        data = json.load(open(args.json, encoding="utf-8"))
        sa, sb = data["a"]["spec"], data["b"]["spec"]
        na = args.name_a or data["a"]["name"]
        nb = args.name_b or data["b"]["name"]
        caps_a = [tuple(x) for x in data["a"].get("caps") or []] or [
            ("车长mm", "%d" % sa["len_mm"]), ("车宽mm", "%d" % sa["width_mm"]),
            ("车高mm", "%d" % sa["height_mm"]), ("轴距mm", "%d" % sa["wheelbase_mm"])]
        caps_b = [tuple(x) for x in data["b"].get("caps") or []] or [
            ("车长mm", "%d" % sb["len_mm"]), ("车宽mm", "%d" % sb["width_mm"]),
            ("车高mm", "%d" % sb["height_mm"]), ("轴距mm", "%d" % sb["wheelbase_mm"])]
        price_a = args.price_a or ("%g万" % sa["price"])
        price_b = args.price_b or ("%g万" % sb["price"])
        intro = args.intro or "同级同价，配置差在哪？"
        title = args.title or ("%s VS %s" % (na, nb))
        img_a = args.img_a or find_car_img("缤果Pro") or find_car_img(na[-2:])
        img_b = args.img_b or find_car_img("QQ3") or find_car_img(nb.replace(" ", ""))
    else:
        sa = {"len_mm": 4865, "width_mm": 1910, "height_mm": 1770, "wheelbase_mm": 2825, "price": 8.99}
        sb = {"len_mm": 4745, "width_mm": 1860, "height_mm": 1745, "wheelbase_mm": 2710, "price": 12.99}
        na, nb = "吉利豪越L", "奇瑞瑞虎8 PRO"
        caps_a = [("车长mm", "4865"), ("车宽mm", "1910"), ("车高mm", "1770"), ("轴距mm", "2825")]
        caps_b = [("车长mm", "4745"), ("车宽mm", "1860"), ("车高mm", "1745"), ("轴距mm", "2710")]
        price_a, price_b = "8.99-13.59万", "12.99万起"
        intro = "同为4.8米级大7座SUV，到底谁更占便宜"
        title = "吉利豪越L VS 奇瑞瑞虎8 PRO"
        img_a = os.path.join(CAR_DIR, "吉利_豪越L_45.png")
        img_b = os.path.join(CAR_DIR, "奇瑞_瑞虎8PRO_45.png")

    for p in (img_a, img_b):
        if not p or not os.path.exists(p):
            raise SystemExit("找不到车图: %s" % p)

    img = Image.new("RGB", (W, H), BG_BOT)
    for y in range(H):
        t = min(1.0, y / 900.0)
        c = tuple(int(BG_TOP[i] + (BG_BOT[i] - BG_TOP[i]) * t) for i in range(3))
        ImageDraw.Draw(img).line([(0, y), (W, y)], fill=c)
    draw = ImageDraw.Draw(img)

    text_center(draw, W / 2, 96, intro, f(FONT_REG, 40), TEXT_GREY)
    text_center(draw, W / 2, 168, title, f(FONT_BOLD, 62), TEXT_DARK)

    draw_card(img, draw, 300, img_a, na, price_a, caps_a)
    draw_card(img, draw, 1010, img_b, nb, price_b, caps_b)

    fn_note = f(FONT_REG, 26)
    for i, line in enumerate(str(args.src).split("\n")):
        text_center(draw, W / 2, 1686 + i * 38, line, fn_note, TEXT_GREY)

    os.makedirs(OUT_DIR, exist_ok=True)
    out = args.out or os.path.join(OUT_DIR, "%s_vs_%s_对比图.png" % (na, nb))
    img.save(out)
    print("saved:", out, img.size)


if __name__ == "__main__":
    main()
