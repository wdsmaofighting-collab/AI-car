# -*- coding: utf-8 -*-
"""探索样片：参数表逐行落位（路线 A，整行条带依次上移落位）。

仅出样片验收，不接正式链路。正式并入时把行坐标由绘制层回传，
替换这里硬编码的 ROW_TOP/ROW_BOT/N_ROWS。

用法：
    $env:PYTHONIOENCODING='utf-8'
    python 05_脚本/demo_row_anim.py
"""
import os
import sys
import itertools
import subprocess

from PIL import Image, ImageDraw

_HERE = os.path.dirname(os.path.abspath(__file__))
_HERE not in sys.path and sys.path.insert(0, _HERE)
import week_config as C  # noqa: E402

# ---- 样片素材（本周 A 型两车对比卡）----
IMG = os.path.join(C.IMGDIR, "12-02_0700_A_吉利博越Lvs零跑B10.png")
VOICE = os.path.join(C.AUDDIR, "2026-12-02_0700.mp3")

# 参数表纵向区间与行数（与 make_vs_modes._V2_ROW_TOP/BOT、本卡 items 数对齐）
ROW_TOP, ROW_BOT = 624, 1470
N_ROWS = 8

# 逐行节奏
GAP = 0.28          # 每行起始间隔（秒）
SLIDE = 0.35        # 单行落位时长（秒）
DROP = 40           # 单行初始下移偏移（px）

OUTDIR = os.path.join(C.BASE, "03_对比方案", "逐行动效样片")
OUT = os.path.join(OUTDIR, "逐行落位_吉利博越Lvs零跑B10.mp4")
PREVIEW = os.path.join(OUTDIR, "逐行落位_预览帧.png")


def fp_dur(p):
    r = subprocess.run([C.FP, "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=nw=1:nk=1", p], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except Exception:
        return 0.0


def pick_bgm():
    pool = sorted(f for f in os.listdir(C.BGM_DIR) if f.lower().endswith(".mp3"))
    if not pool:
        raise SystemExit("BGM 目录无 mp3：%s" % C.BGM_DIR)
    return os.path.join(C.BGM_DIR, pool[0])


def gen_frames(img):
    W, H = img.size
    bg = img.getpixel((6, 6))
    rh = (ROW_BOT - ROW_TOP) // N_ROWS
    lead = int(C.CARD_LEAD * C.FPS)
    gap_f, slide_f = int(GAP * C.FPS), int(SLIDE * C.FPS)

    # 开头整图静置：首帧/封面必须是完整对比卡（铁律 28/55）
    for _ in range(lead):
        yield img.copy()

    for n in range(C.NFRAME - lead):
        im = img.copy()
        dr = ImageDraw.Draw(im)
        for i in range(N_ROWS):
            y0 = ROW_TOP + i * rh
            y1 = ROW_TOP + (i + 1) * rh
            t = n - i * gap_f
            if t < 0:
                dr.rectangle((0, y0, W, y1), fill=bg)   # 未到：底色盖住该行
                continue
            ease = 1 - (1 - min(1.0, t / slide_f)) ** 3
            off = int(DROP * (1 - ease))
            im.paste(img.crop((0, y0, W, y1)), (0, y0 + off))
        yield im


def build(img, voice, out, bgm):
    vd = fp_dur(voice)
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
    if not os.path.exists(VOICE):
        raise SystemExit("缺配音：%s" % VOICE)

    img = Image.open(IMG).convert("RGB")
    if img.size != (1080, 1920):
        img = img.resize((1080, 1920), Image.LANCZOS)
    bgm = pick_bgm()
    vd = build(img, VOICE, OUT, bgm)

    # 抽一张全落位后的预览帧（3.5s，早于封面 6.0s 口径）
    subprocess.run([C.FF, "-y", "-v", "error", "-ss", "3.5", "-i", OUT,
                    "-frames:v", "1", PREVIEW], capture_output=True, text=True)
    print("样片：%s" % OUT)
    print("预览帧：%s" % PREVIEW)
    print("配音 %.2fs | BGM %s" % (vd, os.path.basename(bgm)))


if __name__ == "__main__":
    main()
