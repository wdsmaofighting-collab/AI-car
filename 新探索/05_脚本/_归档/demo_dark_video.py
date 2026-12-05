# -*- coding: utf-8 -*-
"""探索样片：深蓝科技风卡片 + 参数表逐行落位（路线 A）。

仅出样片验收，不接正式链路。行坐标取自 demo_deepblue_themes.render 的
panel_top/panel_bot/pad/行数；正式并入由绘制层回传，不在视频层猜（铁律 66）。

用法：
    $env:PYTHONIOENCODING='utf-8'
    python 05_脚本/demo_dark_video.py
"""
import os
import sys
import itertools
import subprocess

from PIL import Image, ImageDraw

_HERE = os.path.dirname(os.path.abspath(__file__))
_HERE not in sys.path and sys.path.insert(0, _HERE)
import week_config as C  # noqa: E402
import make_week_videos as V  # noqa: E402

# ---- 样片素材：01 科技蓝 ----
IMG = os.path.join(C.BASE, "03_对比方案", "深蓝风样例", "配色", "深蓝风_01_科技蓝.png")
VOICE_TXT = ("20万级凯美瑞和亚洲龙怎么选？凯美瑞18.98万，亚洲龙20.68万，"
             "逐项对比，你选哪台？")

# 揭幕节奏（沿用生产 wipe：3.5s 从上往下揭开）
WIPE_SEC = 3.5

OUTDIR = os.path.join(C.BASE, "03_对比方案", "深蓝风样例", "视频")
VOICE = os.path.join(OUTDIR, "_样例配音.mp3")
OUT = os.path.join(OUTDIR, "深蓝风01科技蓝_揭幕.mp4")
PREVIEW = os.path.join(OUTDIR, "深蓝风01科技蓝_预览帧.png")


def pick_bgm():
    pool = sorted(f for f in os.listdir(C.BGM_DIR) if f.lower().endswith(".mp3"))
    if not pool:
        raise SystemExit("BGM 目录无 mp3：%s" % C.BGM_DIR)
    return os.path.join(C.BGM_DIR, pool[0])


def gen_frames(img):
    W, H = img.size
    bg = img.getpixel((6, 6))
    lead = int(C.CARD_LEAD * C.FPS)

    # 开头整图静置：首帧/封面必须是完整对比卡（铁律 28/55）
    for _ in range(lead):
        yield img.copy()

    # wipe 揭幕：从上往下揭开（生产已验证，深色面板/胶囊结构下不穿帮）
    for n in range(C.NFRAME - lead):
        im = img.copy()
        y = int(H * min(1.0, (n / C.FPS) / WIPE_SEC))
        if y < H:
            ImageDraw.Draw(im).rectangle((0, y, W, H), fill=bg)
        yield im


def build(img, voice, out, bgm):
    vd = V.fp_dur(voice)
    rate = 1.0
    if vd > C.MAXVO:
        rate = min(1.5, vd / C.MAXVO)
    atempo = ("atempo=%.3f," % rate) if rate > 1.001 else ""
    lead_ms = int(C.LEAD * 1000)

    fc = (
        "[0:v]format=yuv420p[v];"
        "[1:a]%sadelay=%d|%d,asetpts=N/SR/TB[a1];"
        "[2:a]volume=0.13,atrim=0:%s,asetpts=N/SR/TB[a2];"
        "[a1][a2]amix=inputs=2:duration=longest:dropout_transition=0,asetpts=N/SR/TB[a]"
    ) % (atempo, lead_ms, lead_ms, C.TOTAL)

    cmd = [C.FF, "-y", "-v", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", "1080x1920", "-r", str(C.FPS), "-i", "-",
           "-i", voice,
           "-stream_loop", "-1", "-i", bgm,
           "-filter_complex", fc,
           "-map", "[v]", "-map", "[a]",
           "-t", str(C.TOTAL),
           "-c:v", "libx264", "-preset", "medium", "-crf", "19",
           "-pix_fmt", "yuv420p", "-r", str(C.FPS),
           "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
           "-movflags", "+faststart", out]

    logp = out + ".fflog"
    with open(logp, "wb") as lf:
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=lf)
        try:
            for f in itertools.islice(gen_frames(img), C.NFRAME):
                p.stdin.write(f.tobytes())
            p.stdin.close()
        except Exception as e:  # noqa: BLE001
            p.kill()
            raise
        p.wait()
    err = open(logp, "rb").read().decode("utf-8", "ignore")[-400:]
    if p.returncode != 0:
        raise SystemExit("ffmpeg 失败：%s" % err)
    try:
        os.remove(logp)
    except OSError:
        pass
    return vd


def main():
    os.makedirs(OUTDIR, exist_ok=True)
    if not os.path.exists(IMG):
        raise SystemExit("缺对比图：%s" % IMG)

    # 样例配音（已存在则复用，不重复 TTS）
    if not (os.path.exists(VOICE) and os.path.getsize(VOICE) > 1000):
        vp, backend = V.tts(VOICE_TXT, VOICE)
        if not vp:
            raise SystemExit("TTS 失败")
        print("配音后端：%s" % backend)

    img = Image.open(IMG).convert("RGB")
    if img.size != (1080, 1920):
        img = img.resize((1080, 1920), Image.LANCZOS)
    bgm = pick_bgm()
    vd = build(img, VOICE, OUT, bgm)

    subprocess.run([C.FF, "-y", "-v", "error", "-ss", "3.5", "-i", OUT,
                    "-frames:v", "1", PREVIEW], capture_output=True, text=True)
    print("样片：%s" % OUT)
    print("预览帧：%s" % PREVIEW)
    print("配音 %.2fs | BGM %s" % (vd, os.path.basename(bgm)))


if __name__ == "__main__":
    main()
