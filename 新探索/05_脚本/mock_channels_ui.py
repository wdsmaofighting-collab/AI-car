r"""模拟视频号全屏看图时的 UI 遮挡，用来检查版式安全区

用法：python mock_channels_ui.py --in <图> --out <输出图>
底部 280px、顶部 88px 按视频号通用遮挡高度叠半透明层 + 示意控件。
"""
import argparse
import os

from PIL import Image, ImageDraw, ImageFont

FONT = r"C:\Windows\Fonts\msyh.ttc"
TOP_BLOCK = 88
BOT_BLOCK = 280


def make(src, dst):
    im = Image.open(src).convert("RGBA")
    W, H = im.size
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # 顶部导航栏
    d.rectangle((0, 0, W, TOP_BLOCK), fill=(0, 0, 0, 150))
    d.ellipse((28, 26, 68, 66), outline=(200, 200, 200, 190), width=2)
    d.line([(36, 46), (60, 46)], fill=(200, 200, 200, 190), width=2)
    f_name = ImageFont.truetype(FONT, 26)
    d.text((90, 30), "北京市 Ai评车", font=f_name, fill=(235, 235, 235, 210))
    for i in range(3):
        d.ellipse((W - 60, 34 + i * 0, W - 36, 58), fill=(220, 220, 220, 180))

    # 底部互动区
    top = H - BOT_BLOCK
    d.rectangle((0, top, W, H), fill=(0, 0, 0, 190))
    f_txt = ImageFont.truetype(FONT, 24)
    f_small = ImageFont.truetype(FONT, 20)
    d.text((36, top + 22), "同样的钱，你买大的还是买强的？评论区说说", font=f_txt,
           fill=(235, 235, 235, 220))
    d.text((36, top + 60), "#10万级SUV  #买车怎么选  #车型对比", font=f_small,
           fill=(150, 160, 175, 210))

    # 右侧竖排互动按钮
    by = top + 96
    for i, label in enumerate(("赞 1.2w", "评 386", "转 92")):
        cx = W - 62
        d.ellipse((cx - 22, by + i * 64 - 22, cx + 22, by + i * 64 + 22),
                  fill=(255, 255, 255, 40), outline=(255, 255, 255, 70))
        d.text((cx - 20, by + i * 64 + 26), label, font=f_small, fill=(210, 215, 225, 220))

    # 底部输入框
    d.rounded_rectangle((36, H - 74, W - 36, H - 22), radius=26, fill=(255, 255, 255, 45))
    d.text((60, H - 62), "说点什么…", font=f_small, fill=(200, 205, 215, 200))

    out = Image.alpha_composite(im, ov).convert("RGB")
    out.save(dst)
    return dst


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="src", required=True)
    ap.add_argument("--out", dest="dst", required=True)
    a = ap.parse_args()
    print(make(a.src, a.dst))
