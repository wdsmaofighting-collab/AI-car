r"""把本周排期的对比图做成 8 秒成片

配音：剪映 SAMI 的 zh_male_huoli（榜单视频同款男声）
画面动效：每条二选一随机
  wipe = 表格逐行揭幕（fx09，所有版面通用）
  drop = 依次弹入（fx11；三车图=三车依次滑入底带，其它版面=五条横带依次落位）
BGM：用户自备目录，每条随机一首，从 0s 取开头高潮段
封面：视频正中间那一帧
"""
import os
import csv
import sys
import random
import subprocess
import asyncio

from PIL import Image, ImageDraw

BASE = r"D:\work\副业\ai_-car\新探索"
SCHED = os.path.join(BASE, "02_参数库", "排期台账_本周.csv")
IMGDIR = os.path.join(BASE, "03_对比方案", "本周_2026-11-13至11-15")
OUTDIR = os.path.join(BASE, "04_成片", "本周_2026-11-13至11-15")
AUDDIR = os.path.join(OUTDIR, "audio")
COVDIR = os.path.join(OUTDIR, "_封面")

FF = r"C:\ffmpeg\bin\ffmpeg.exe"
FP = r"C:\ffmpeg\bin\ffprobe.exe"

SKILL = r"C:\Users\peace\AppData\Local\Doubao\User Data\Default\.doubao\agent_mode\workspace\.user_skills\jianying-editor"
sys.path.insert(0, os.path.join(SKILL, "scripts"))
from universal_tts import generate_voice  # noqa: E402

BGM_DIR = r"D:\work\副业\配音"
TOTAL = 8.0          # 成片总长 8 秒
FPS = 30
NFRAME = int(TOTAL * FPS)
LEAD = 0.25          # 人声延后，先让封面图独立出现
MAXVO = 7.3          # 人声上限，超出则加速
SPEAKER = "zh_male_huoli"

# 三车版面的固定坐标（draw_E 模板）
E_XS = [350, 588, 836]
E_COLW = 238
E_TOP, E_BOT = 344, 660
E_BAND = (24, 318, 1056, 660)

TAILS = [
    "评论区说说你选哪台。",
    "你选哪个，评论区见。",
    "换成你，你买哪台？",
]


def bgm_pool():
    """取出所有可用音频，由调用方逐条随机分配"""
    files = sorted(f for f in os.listdir(BGM_DIR) if f.lower().endswith(".mp3"))
    if not files:
        raise SystemExit("配音目录没有 mp3：%s" % BGM_DIR)
    good = []
    for f in files:
        p = os.path.join(BGM_DIR, f)
        r = subprocess.run([FP, "-v", "error", "-select_streams", "a",
                            "-show_entries", "stream=codec_name",
                            "-of", "default=nw=1:nk=1", p],
                           capture_output=True, text=True)
        if r.stdout.strip():
            good.append(p)
    if not good:
        raise SystemExit("配音目录里没有可用的音频流")
    print("[BGM] 可用 %d 首：%s" % (len(good), " / ".join(os.path.basename(x) for x in good)))
    return good


def fp_dur(p):
    r = subprocess.run([FP, "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=nw=1:nk=1", p], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except Exception:
        return 0.0


def tts(text, out):
    p = asyncio.run(generate_voice(text, out, speaker=SPEAKER, backend="sami"))
    if p and os.path.exists(p) and os.path.getsize(p) > 1000:
        return p, "sami"
    p = asyncio.run(generate_voice(text, out, speaker=SPEAKER, backend=None))
    if p and os.path.exists(p) and os.path.getsize(p) > 1000:
        return p, "edge"
    return None, None


def gen_frames(path, mode, is_e):
    """逐帧生成画面。mode: wipe 逐行揭幕 / drop 依次弹入"""
    img = Image.open(path).convert("RGB")
    W, H = img.size
    bg = img.getpixel((6, 6))          # 每张图自己的底色

    if mode == "wipe":
        sec = 3.5
        for n in range(NFRAME):
            im = img.copy()
            y = int(H * min(1.0, (n / FPS) / sec))
            if y < H:
                ImageDraw.Draw(im).rectangle((0, y, W, H), fill=bg)
            yield im
        return

    if is_e:
        sprites = [img.crop((x - E_COLW // 2, E_TOP, x + E_COLW // 2, E_BOT)) for x in E_XS]
        delay, slide = int(0.6 * FPS), FPS
        for n in range(NFRAME):
            im = img.copy()
            ImageDraw.Draw(im).rectangle(E_BAND, fill=(255, 255, 255))
            for i, (x, sp) in enumerate(zip(E_XS, sprites)):
                t = n - i * delay
                if t < 0:
                    continue
                ease = 1 - (1 - min(1.0, t / slide)) ** 3
                off = int(120 * (1 - ease))
                top = E_TOP + off
                vis_top = max(E_TOP, top)
                vis_bot = min(E_BOT, top + sp.height)
                if vis_bot <= vis_top:
                    continue
                im.paste(sp.crop((0, vis_top - top, E_COLW, vis_bot - top)),
                         (x - E_COLW // 2, vis_top))
            yield im
        return

    # 其它版面：五条横带依次从下方落位
    band_h = H // 5
    delay, slide = int(0.23 * FPS), int(0.5 * FPS)
    for n in range(NFRAME):
        im = Image.new("RGB", (W, H), bg)
        for i in range(5):
            y0 = i * band_h
            y1 = H if i == 4 else (i + 1) * band_h
            t = n - i * delay
            if t < 0:
                continue
            ease = 1 - (1 - min(1.0, t / slide)) ** 3
            off = int(46 * (1 - ease))
            src = img.crop((0, y0, W, y1))
            top, vis_top, vis_bot = y0 + off, max(y0, y0 + off), min(y1, y1 + off)
            if vis_bot <= vis_top:
                continue
            im.paste(src.crop((0, vis_top - top, W, vis_bot - top)), (0, vis_top))
        yield im


def build(img, voice, out, vd, bgm, mode, is_e):
    rate = 1.0
    if vd > MAXVO:
        rate = min(1.5, vd / MAXVO)
    atempo = ("atempo=%.3f," % rate) if rate > 1.001 else ""
    lead_ms = int(LEAD * 1000)

    fc = (
        "[0:v]format=yuv420p[v];"
        "[1:a]%sadelay=%d|%d[a1];"
        "[2:a]volume=0.13,atrim=0:%s,asetpts=N/SR/TB[a2];"
        "[a1][a2]amix=inputs=2:duration=longest:dropout_transition=0[a]"
    ) % (atempo, lead_ms, lead_ms, TOTAL)

    cmd = [FF, "-y", "-v", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", "1080x1920", "-r", str(FPS), "-i", "-",
           "-i", voice,
           "-stream_loop", "-1", "-i", bgm,
           "-filter_complex", fc,
           "-map", "[v]", "-map", "[a]",
           "-t", str(TOTAL),
           "-c:v", "libx264", "-preset", "medium", "-crf", "19",
           "-pix_fmt", "yuv420p", "-r", str(FPS),
           "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
           "-movflags", "+faststart", out]

    # stderr 必须落到文件：用 PIPE 又不读会让 ffmpeg 写满缓冲后死锁
    logp = out + ".fflog"
    with open(logp, "wb") as lf:
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=lf)
        try:
            for f in gen_frames(img, mode, is_e):
                p.stdin.write(f.tobytes())
            p.stdin.close()
        except Exception as e:                               # noqa: BLE001
            p.kill()
            return 1, str(e)
        p.wait()
    err = open(logp, "rb").read().decode("utf-8", "ignore")[-400:]
    if p.returncode == 0:
        try:
            os.remove(logp)
        except OSError:
            pass
    return p.returncode, err


def cover_of(video, out, t=None):
    """封面取视频正中间那一帧"""
    t = TOTAL / 2 if t is None else t
    subprocess.run([FF, "-y", "-v", "error", "-ss", "%.2f" % t, "-i", video,
                    "-frames:v", "1", out], capture_output=True, text=True)
    return os.path.exists(out) and os.path.getsize(out) > 1000


def main():
    sys.stdout.reconfigure(line_buffering=True)
    start, limit = 0, 0
    for a in sys.argv[1:]:
        if a.startswith("--start="):
            start = int(a.split("=", 1)[1])
        elif a.startswith("--limit="):
            limit = int(a.split("=", 1)[1])

    os.makedirs(AUDDIR, exist_ok=True)
    os.makedirs(COVDIR, exist_ok=True)
    recs = list(csv.DictReader(open(SCHED, encoding="utf-8-sig")))
    if limit:
        recs = recs[start:start + limit]
        print("分批模式：第 %d 起共 %d 条" % (start, len(recs)))
    else:
        recs = recs[start:]
    print("台账 %d 条，输出 %s，时长 %.0fs，封面 %.1fs" % (len(recs), OUTDIR, TOTAL, TOTAL / 2))
    pool = bgm_pool()
    # 固定种子：分批跑时曲目顺序稳定，保证 9 条各配一首不重样
    random.seed(20261113)
    random.shuffle(pool)
    ok, fail = 0, []
    for i, rec in enumerate(recs):
        bgm = pool[(start + i) % len(pool)]
        img = os.path.join(IMGDIR, rec.get("成图") or "")
        if not (rec.get("成图") and os.path.exists(img)):
            fail.append((rec["日期"], "缺图", rec.get("成图")))
            print("  FAIL %s 缺成图 %s" % (rec["日期"], rec.get("成图")))
            continue

        is_e = (rec.get("对比方式") or "").strip().upper() == "E"
        # 三车弹入只有三车版面做得出来，所以 E 固定用它；其余版面随机二选一
        mode = "drop" if is_e else random.choice(["wipe", "drop"])
        tag = {"wipe": "逐行揭幕", "drop": ("三车弹入" if is_e else "横带落位")}[mode]

        base = "%s_%s" % (rec["日期"], rec["时点"].replace(":", ""))
        theme = (rec.get("短标题") or rec.get("标题") or "").replace(" ", "")
        out = os.path.join(OUTDIR, "%s_%s_8s.mp4" % (base, theme))
        cov = os.path.join(COVDIR, "%s_%s_封面.png" % (base, theme))

        if os.path.exists(out) and os.path.getsize(out) > 1_000_000:
            cover_of(out, cov)
            print("  SKIP %s %s（已存在）" % (rec["日期"], rec["时点"]))
            ok += 1
            continue

        txt = (rec.get("配音") or "").strip().rstrip("。") + "。" + TAILS[i % len(TAILS)]
        voice = os.path.join(AUDDIR, base + ".mp3")
        vp, backend = tts(txt, voice)
        if not vp:
            fail.append((rec["日期"], "TTS失败", txt))
            print("  FAIL %s TTS 失败" % rec["日期"])
            continue
        vd = fp_dur(vp)

        code, err = build(img, vp, out, vd, bgm, mode, is_e)
        if code != 0 or not os.path.exists(out):
            fail.append((rec["日期"], "ffmpeg", err))
            print("  FAIL %s ffmpeg rc=%d %s" % (rec["日期"], code, err[:160]))
            continue

        cover_of(out, cov)
        sz = os.path.getsize(out) / 1024
        print("  OK %s %s | %s | 配音 %.2fs(%s) %d字 | %.0fKB | BGM %s" % (
            rec["日期"], rec["时点"], tag, vd, backend, len(txt), sz, os.path.basename(bgm)))
        ok += 1

    print("完成 %d/%d，失败 %d" % (ok, len(recs), len(fail)))
    for f in fail:
        print("  失败：", f)


if __name__ == "__main__":
    main()
