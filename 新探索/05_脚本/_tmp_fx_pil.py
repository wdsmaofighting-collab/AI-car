# -*- coding: utf-8 -*-
"""动效对比样片 #9-#11：逐帧重绘，仍本地完成，不走模型"""
import os
import subprocess
from PIL import Image, ImageDraw, ImageFont

BASE = r"D:\work\副业\ai_-car\新探索"
D = os.path.join(BASE, "03_对比方案", "本周_2026-11-13至11-15")
OUT = os.path.join(BASE, "04_成片", "_动效对比")
FF = r"C:\ffmpeg\bin\ffmpeg.exe"
FPS, DUR = 30, 6
N = FPS * DUR
W, H = 1080, 1920
BG = (244, 242, 237)
FONT = r"C:\Windows\Fonts\msyhbd.ttc"

os.makedirs(OUT, exist_ok=True)


def encode(name, frames):
    out = os.path.join(OUT, name + ".mp4")
    cmd = [FF, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-",
           "-c:v", "libx264", "-preset", "medium", "-crf", "20",
           "-pix_fmt", "yuv420p", "-r", str(FPS), "-movflags", "+faststart", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    for f in frames:
        p.stdin.write(f.tobytes())
    p.stdin.close()
    p.wait()
    ok = os.path.exists(out) and os.path.getsize(out) > 50000
    print("  %s %-16s %.1fKB" % ("OK" if ok else "FAIL", name,
                                (os.path.getsize(out) / 1024) if ok else 0))
    return ok


# ---------- fx09 逐行揭幕：表格一行行刷出来 ----------
def fx09():
    img = Image.open(os.path.join(D, "11-13_0800_A_大众朗逸vs日产轩逸.png")).convert("RGB")
    REVEAL_SEC = 3.0
    def frame(n):
        im = img.copy()
        p = min(1.0, n / (FPS * REVEAL_SEC))
        y = int(H * p)
        if y < H:
            ImageDraw.Draw(im).rectangle((0, y, W, H), fill=BG)
        return im
    return encode("fx09_逐行揭幕", (frame(n) for n in range(N)))


# ---------- fx10 数字滚动：冠军数字从 0 滚到位 ----------
def fx10():
    img = Image.open(os.path.join(D, "11-14_1800_D_10万内_后备厢.png")).convert("RGB")
    TARGET, LABEL = 2360, "冠军后备厢"
    f_big = ImageFont.truetype(FONT, 86)
    f_sm = ImageFont.truetype(FONT, 26)
    def frame(n):
        im = img.copy()
        d = ImageDraw.Draw(im)
        p = min(1.0, n / 60.0)
        val = int(round(TARGET * (1 - (1 - p) ** 3)))
        txt = "%dL" % val
        w = d.textlength(txt, font=f_big)
        d.text(((W - w) / 2, 1340), txt, font=f_big, fill=(45, 45, 45))
        lw = d.textlength(LABEL, font=f_sm)
        d.text(((W - lw) / 2, 1300), LABEL, font=f_sm, fill=(130, 120, 105))
        return im
    return encode("fx10_数字滚动", (frame(n) for n in range(N)))


# ---------- fx11 三车依次弹入：车一台台砸进底带 ----------
def fx11():
    img = Image.open(os.path.join(D, "11-13_1130_E_深蓝S05vs比亚迪海狮05EVvs比亚迪元PLUS.png")).convert("RGB")
    XS = [350, 588, 836]
    COLW = 238
    TOP, BOT = 344, 660
    BAND = (24, 318, 1056, 660)
    sprites = [img.crop((x - COLW // 2, TOP, x + COLW // 2, BOT)) for x in XS]
    DELAY, SLIDE = 18, 30     # 每台间隔 0.6s，滑入 1s
    def frame(n):
        im = img.copy()
        d = ImageDraw.Draw(im)
        d.rectangle(BAND, fill=(255, 255, 255))
        for i, (x, sp) in enumerate(zip(XS, sprites)):
            t = n - i * DELAY
            if t < 0:
                continue
            prog = min(1.0, t / SLIDE)
            ease = 1 - (1 - prog) ** 3
            off = int(120 * (1 - ease))
            box = (x - COLW // 2, TOP + off)
            # 只贴落在底带内的那一截，避免压到下面表格
            y0 = max(TOP, box[1])
            y1 = min(BOT, box[1] + sp.height)
            if y1 <= y0:
                continue
            src = sp.crop((0, y0 - box[1], COLW, y1 - box[1]))
            im.paste(src, (box[0], y0))
        return im
    return encode("fx11_三车依次弹入", (frame(n) for n in range(N)))


r = [fx09(), fx10(), fx11()]
print("PIL 动效 %d/3 成功" % sum(1 for x in r if x))
