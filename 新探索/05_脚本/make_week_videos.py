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
import json
import random
import itertools
import subprocess
import asyncio

from PIL import Image, ImageDraw

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import week_config as C  # noqa: E402  统一配置：路径、时长、种子、音色都从这里来

BASE = C.BASE
SCHED = C.SCHED
IMGDIR = C.IMGDIR
OUTDIR = C.OUTDIR
AUDDIR = C.AUDDIR
COVDIR = C.COVDIR

FF = C.FF
FP = C.FP

SKILL = C.JIANYING_SKILL
sys.path.insert(0, os.path.join(SKILL, "scripts"))
from universal_tts import generate_voice  # noqa: E402

BGM_DIR = C.BGM_DIR
TOTAL = C.TOTAL      # 成片总长 8 秒
FPS = C.FPS
NFRAME = C.NFRAME
LEAD = C.LEAD        # 人声延后，先让封面图独立出现
MAXVO = C.MAXVO      # 人声上限，超出则加速
SPEAKER = C.SPEAKER_FALLBACK
SEED = C.SEED

# 三车版面的固定坐标（draw_E 模板）
E_XS = [350, 588, 836]
E_COLW = 238
E_TOP, E_BOT = 344, 660
E_BAND = (24, 318, 1056, 660)

TAILS = [
    "评论区说说你选哪台。",
    "你选哪个，评论区见。",
    "换成你，你买哪台？",
    "看重哪项配置，留言聊聊。",
    "这个价位你更站谁？",
    "家用通勤，你会挑哪台？",
    "有不同看法，评论区补充。",
    "预算卡在这，你怎么取舍？",
    "看完参数，心里有答案了吗？",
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


def tts(text, out, speaker=None):
    sp = speaker or SPEAKER
    p = asyncio.run(generate_voice(text, out, speaker=sp, backend="sami"))
    if p and os.path.exists(p) and os.path.getsize(p) > 1000:
        return p, "sami"
    p = asyncio.run(generate_voice(text, out, speaker=sp, backend=None))
    if p and os.path.exists(p) and os.path.getsize(p) > 1000:
        return p, "edge"
    return None, None


def _rows_meta(path):
    """读渲染期落盘的参数行带坐标 sidecar（<成图>.rows.json），读不到返回空。"""
    j = os.path.splitext(path)[0] + ".rows.json"
    if os.path.exists(j):
        try:
            with open(j, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def gen_frames(path, mode, is_e):
    """逐帧生成画面。mode: wipe 逐行揭幕 / drop 依次弹入 / rows 参数行逐条弹出"""
    img = Image.open(path).convert("RGB")
    W, H = img.size
    bg = img.getpixel((6, 6))          # 每张图自己的底色

    # 前 CARD_LEAD 秒整图静置：视频号列表缩略图取首帧，必须是完整对比卡而不是空白底色
    # 动画时间轴不变，多出来的这几帧由 ffmpeg -t 8.0 在尾部截掉（尾部本就是静止画面）
    for _ in range(int(C.CARD_LEAD * FPS)):
        yield img.copy()

    if mode == "wipe":
        sec = 3.5
        for n in range(NFRAME):
            im = img.copy()
            y = int(H * min(1.0, (n / FPS) / sec))
            if y < H:
                ImageDraw.Draw(im).rectangle((0, y, W, H), fill=bg)
            yield im
        return

    if mode == "rows":
        meta = _rows_meta(path)
        rows = meta.get("rows") or []
        if not rows:
            # 回退：面板区 700~1490 等分 8 行
            rows = [[700 + i * (790 // 8), 700 + (i + 1) * (790 // 8)] for i in range(8)]
        top0, bot1 = rows[0][0], rows[-1][1]
        delay, slide = int(0.16 * FPS), int(0.35 * FPS)
        for n in range(NFRAME):
            im = Image.new("RGB", (W, H), bg)
            if top0 > 0:
                im.paste(img.crop((0, 0, W, top0)), (0, 0))
            if bot1 < H:
                im.paste(img.crop((0, bot1, W, H)), (0, bot1))
            for i, (y0, y1) in enumerate(rows):
                t = n - i * delay
                if t < 0:
                    continue
                ease = 1 - (1 - min(1.0, t / slide)) ** 3
                off = int(40 * (1 - ease))
                sp = img.crop((0, y0, W, y1))
                im.paste(sp, (0, y0 + off))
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
        "[1:a]%sadelay=%d|%d,asetpts=N/SR/TB[a1];"
        "[2:a]volume=0.13,atrim=0:%s,asetpts=N/SR/TB[a2];"
        "[a1][a2]amix=inputs=2:duration=longest:dropout_transition=0,asetpts=N/SR/TB[a]"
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
            for f in itertools.islice(gen_frames(img, mode, is_e), NFRAME):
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


COVER_AT = 6.0   # 铁律 28：封面统一取第 6.0 秒帧（此时动效已完成、画面信息最完整）


def cover_of(video, out, t=None):
    """封面取第 6.0 秒那一帧"""
    t = COVER_AT if t is None else t
    subprocess.run([FF, "-y", "-v", "error", "-ss", "%.2f" % t, "-i", video,
                    "-frames:v", "1", out], capture_output=True, text=True)
    return os.path.exists(out) and os.path.getsize(out) > 1000


def compose_one(rec, index, bgm, *, force=False, mode=None):
    """把一条台账记录做成 8 秒成片。

    这是「生成一条成片」的能力本体，脚本和 api 层都调它，逻辑只有一份。
    rec    : 台账行 dict（需含 日期/时点/对比方式/成图/短标题/配音）
    index  : 该条在整周里的序号，决定配音音色与尾句
    bgm    : BGM 文件路径
    force  : True 时即使同名成片已存在也重建
    mode   : "wipe" 逐行揭幕 / "drop" 依次弹入；None 时按序号交替（E 也参与轮换）

    返回 dict：{ok, out, cover, mode, voice_dur, backend, chars, size, bgm, skipped, reason}
    失败不抛异常，由调用方决定是跳过还是中断。
    """
    img = os.path.join(IMGDIR, rec.get("成图") or "")
    if not (rec.get("成图") and os.path.exists(img)):
        return {"ok": False, "reason": "缺成图", "rec": rec}

    is_e = (rec.get("对比方式") or "").strip().upper() == "E"
    if mode is None:
        # 有渲染期落盘的参数行 sidecar → 走 rows 逐行弹出；否则按序号交替 wipe/drop
        mode = "rows" if _rows_meta(img).get("rows") else ("drop", "wipe")[index % 2]

    base = "%s_%s" % (rec["日期"], rec["时点"].replace(":", ""))
    theme = (rec.get("短标题") or rec.get("标题") or "").replace(" ", "")
    tag = (rec.get("对比方式") or "").strip().upper()   # A/C/D/E/G，与台账「视频文件名」列保持一致
    out = os.path.join(OUTDIR, "%s_%s_%s_8s.mp4" % (base, tag, theme))
    cov = os.path.join(COVDIR, "%s_%s_%s_封面.png" % (base, tag, theme))

    if os.path.exists(out) and os.path.getsize(out) > 1_000_000 and not force:
        cover_of(out, cov)
        return {"ok": True, "skipped": True, "out": out, "cover": cov, "mode": mode}

    tail = TAILS[index % len(TAILS)]
    txt = (rec.get("配音") or "").strip().rstrip("。") + "。" + tail
    os.makedirs(AUDDIR, exist_ok=True)
    os.makedirs(OUTDIR, exist_ok=True)
    os.makedirs(COVDIR, exist_ok=True)
    voice = os.path.join(AUDDIR, base + ".mp3")
    if os.path.exists(voice) and os.path.getsize(voice) > 1000:
        # 文案未变：复用已有配音，重建视频不重复消耗 TTS 额度
        vp, backend = voice, "cached"
    else:
        vp, backend = tts(txt, voice, C.speaker_for(index))
    if not vp:
        return {"ok": False, "reason": "TTS失败", "text": txt, "rec": rec}

    vd = fp_dur(vp)
    code, err = build(img, vp, out, vd, bgm, mode, is_e)
    if code != 0 or not os.path.exists(out):
        return {"ok": False, "reason": "ffmpeg", "code": code, "err": err, "rec": rec}

    cover_of(out, cov)
    return {"ok": True, "out": out, "cover": cov, "mode": mode, "voice_dur": vd,
            "backend": backend, "chars": len(txt), "size": os.path.getsize(out), "bgm": bgm}


def main():
    sys.stdout.reconfigure(line_buffering=True)
    start, limit, force = 0, 0, False
    for a in sys.argv[1:]:
        if a.startswith("--start="):
            start = int(a.split("=", 1)[1])
        elif a.startswith("--limit="):
            limit = int(a.split("=", 1)[1])
        elif a == "--force":
            force = True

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
    random.seed(SEED)
    random.shuffle(pool)
    ok, fail = 0, []
    for i, rec in enumerate(recs):
        bgm = pool[(start + i) % len(pool)]
        fixed = (rec.get("BGM") or "").strip()
        if fixed:
            name = fixed if fixed.lower().endswith(".mp3") else fixed + ".mp3"
            cand = os.path.join(BGM_DIR, name)
            if os.path.exists(cand):
                bgm = cand
            else:
                print("  WARN 指定 BGM 不存在 %s，回退随机" % fixed)
        r = compose_one(rec, start + i, bgm, force=force)
        if not r["ok"]:
            fail.append((rec["日期"], r.get("reason"),
                         r.get("err") or r.get("text") or rec.get("成图")))
            print("  FAIL %s %s" % (rec["日期"], r.get("reason")))
            continue
        if r.get("skipped"):
            print("  SKIP %s %s（已存在）" % (rec["日期"], rec["时点"]))
            ok += 1
            continue
        is_e = (rec.get("对比方式") or "").strip().upper() == "E"
        tag = {"wipe": "逐行揭幕", "drop": ("三车弹入" if is_e else "横带落位"),
               "rows": "逐行弹出"}[r["mode"]]
        print("  OK %s %s | %s | 配音 %.2fs(%s) %d字 | %.0fKB | BGM %s" % (
            rec["日期"], rec["时点"], tag, r["voice_dur"], r["backend"], r["chars"],
            r["size"] / 1024, os.path.basename(r["bgm"])))
        ok += 1

    print("完成 %d/%d，失败 %d" % (ok, len(recs), len(fail)))
    for f in fail:
        print("  失败：", f)


if __name__ == "__main__":
    main()
