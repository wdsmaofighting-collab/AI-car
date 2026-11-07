# -*- coding: utf-8 -*-
"""把 W46 的 14 张榜单预览图拼成一张 1080×1920 总览图，用于检查配色分布"""
import json, os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
DEMO = os.path.join(HERE, "anim_demo")
PLAN = os.path.join(HERE, "weeks", "2026-W46", "plan.json")
THEME_CN = {"purple": "深紫金", "blackgold": "曜石黑金", "ocean": "深海蓝金",
            "jade": "翡翠绿金", "wine": "酒红鎏金"}
# 最终配色分配（第1条保持已验收的黑金，第2条改深紫；其余按 5 套循环，相邻不重复）
THEMES = ["blackgold", "purple", "ocean", "jade", "wine", "purple", "blackgold", "ocean",
          "jade", "wine", "purple", "blackgold", "ocean", "jade"]

CELL_W, CELL_H, COLS = 270, 480, 4
W, H = CELL_W * COLS, CELL_H * 4


def main():
    slots = json.load(open(PLAN, encoding="utf-8"))["slots"]
    canvas = Image.new("RGB", (W, H), (8, 8, 10))
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 15)
        font_big = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 17)
    except Exception:
        font = font_big = ImageFont.load_default()

    for i, slot in enumerate(slots):
        png = os.path.join(DEMO, "%s_预览.png" % slot["file"])
        x, y = (i % COLS) * CELL_W, (i // COLS) * CELL_H
        if os.path.exists(png):
            im = Image.open(png).convert("RGB").resize((CELL_W, CELL_H), Image.LANCZOS)
            canvas.paste(im, (x, y))
        label = "%02d %s" % (i + 1, THEME_CN[THEMES[i]])
        bar = Image.new("RGBA", (CELL_W, 24), (0, 0, 0, 190))
        canvas.paste(Image.new("RGB", (CELL_W, 24), (0, 0, 0)),
                     (x, y), bar.split()[3])
        draw.text((x + 8, y + 3), label, font=font_big, fill=(240, 200, 120))
        draw.text((x + 8, y + CELL_H - 3), slot["date"][5:] + " " + slot["publish"][:1],
                  font=font, fill=(200, 200, 200), anchor="ls")
        draw.rectangle([x, y, x + CELL_W - 1, y + CELL_H - 1], outline=(60, 60, 66))

    out = os.path.join(DEMO, "W46_14条配色总览.png")
    canvas.save(out, quality=92)
    print("OK %s  %d×%d" % (out, W, H))
    for i, t in enumerate(THEMES, 1):
        print("  %02d %s %s" % (i, slots[i - 1]["file"], THEME_CN[t]))


if __name__ == "__main__":
    main()
