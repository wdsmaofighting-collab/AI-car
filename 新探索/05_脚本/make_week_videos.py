r"""把本周排期的对比图做成 9 秒成片
配音：剪映 SAMI 的 zh_male_huoli（榜单视频同款男声）
画面：静态图极慢推近 + BGM 铺底，封面帧全程完整可读
"""
import os
import csv
import sys
import random
import subprocess
import asyncio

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
TOTAL = 9.0
LEAD = 0.25          # 人声延后，先让封面图独立出现
MAXVO = 8.3          # 人声上限，超出则加速
SPEAKER = "zh_male_huoli"


def bgm_pool():
    """从用户给的配音目录取出所有可用音频，每条视频各随机分一首"""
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

TAILS = [
    "评论区说说你选哪台。",
    "你选哪个，评论区见。",
    "换成你，你买哪台？",
]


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


def build(img, voice, out, vd, bgm):
    rate = 1.0
    if vd > MAXVO:
        rate = min(1.5, vd / MAXVO)
    atempo = ("atempo=%.3f," % rate) if rate > 1.001 else ""
    lead_ms = int(LEAD * 1000)
    frames = int(TOTAL * 30)

    fc = (
        "[0:v]scale=1100:1956:flags=lanczos,"
        "zoompan=z='min(zoom+0.00008,1.015)':d=%d:"
        "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30,"
        "format=yuv420p[v];"
        "[1:a]%sadelay=%d|%d[a1];"
        "[2:a]volume=0.13,atrim=0:%s,asetpts=N/SR/TB[a2];"
        "[a1][a2]amix=inputs=2:duration=longest:dropout_transition=0[a]"
    ) % (frames, atempo, lead_ms, lead_ms, TOTAL)

    cmd = [FF, "-y", "-loop", "1", "-framerate", "30", "-i", img,
           "-i", voice,
           "-stream_loop", "-1", "-i", bgm,
           "-filter_complex", fc,
           "-map", "[v]", "-map", "[a]",
           "-t", str(TOTAL),
           "-c:v", "libx264", "-preset", "medium", "-crf", "19",
           "-pix_fmt", "yuv420p", "-r", "30",
           "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
           "-movflags", "+faststart", out]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, (r.stderr or "")[-400:]


def cover_of(video, out, t=None):
    """封面取视频正中间那一帧"""
    t = TOTAL / 2 if t is None else t
    r = subprocess.run([FF, "-y", "-v", "error", "-ss", "%.2f" % t, "-i", video,
                        "-frames:v", "1", out], capture_output=True, text=True)
    return os.path.exists(out) and os.path.getsize(out) > 1000


def main():
    os.makedirs(AUDDIR, exist_ok=True)
    os.makedirs(COVDIR, exist_ok=True)
    recs = list(csv.DictReader(open(SCHED, encoding="utf-8-sig")))
    print("台账 %d 条，输出 %s" % (len(recs), OUTDIR))
    pool = bgm_pool()
    random.shuffle(pool)
    ok, fail = 0, []
    for i, rec in enumerate(recs):
        bgm = pool[i % len(pool)]
        img = os.path.join(IMGDIR, rec.get("成图") or "")
        if not (rec.get("成图") and os.path.exists(img)):
            fail.append((rec["日期"], "缺图", rec.get("成图")))
            print("  FAIL %s 缺成图 %s" % (rec["日期"], rec.get("成图")))
            continue

        base = "%s_%s" % (rec["日期"], rec["时点"].replace(":", ""))
        theme = (rec.get("短标题") or rec.get("标题") or "").replace(" ", "")
        out = os.path.join(OUTDIR, "%s_%s_9s.mp4" % (base, theme))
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

        code, err = build(img, vp, out, vd, bgm)
        if code != 0 or not os.path.exists(out):
            fail.append((rec["日期"], "ffmpeg", err))
            print("  FAIL %s ffmpeg rc=%d %s" % (rec["日期"], code, err[:160]))
            continue

        cover_of(out, cov)
        sz = os.path.getsize(out) / 1024
        print("  OK %s %s | 配音 %.2fs(%s) 文本%d字 | %.0fKB | BGM %s | 封面 %.1fs" % (
            rec["日期"], rec["时点"], vd, backend, len(txt), sz,
            os.path.basename(bgm), TOTAL / 2))
        ok += 1

    print("完成 %d/%d，失败 %d" % (ok, len(recs), len(fail)))
    for f in fail:
        print("  失败：", f)


if __name__ == "__main__":
    main()
