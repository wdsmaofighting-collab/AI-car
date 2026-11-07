# -*- coding: utf-8 -*-
"""W46 成片：8.5s 动画 + SAMI 配音 + BGM 三路混音 + 0.5s 中间帧定格 = 9s

用法：
  python make_9s_w46.py --only 1     # 先做第 1 条
  python make_9s_w46.py              # 全部 14 条

链路：
  anim_demo/<file>_8.5s.mp4（已渲染，无音轨）
    → universal_tts(SAMI, zh_male_huoli) 生成配音 wav
    → ffmpeg 三路混音：配音 adelay 0.3s / volume 1.3，BGM atrim 8.5s / volume 0.22
    → 抽 4.25s 帧（动画中点=完整榜单）作封面
    → add_cover_lead.py：0.5s 定格 + 8.5s 动画 = 9s
"""
import argparse, asyncio, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEMO = os.path.join(HERE, "anim_demo")
TTS_DIR = os.path.join(DEMO, "tts")
OUT_DIR = os.path.join(DEMO, "成片9s")
PLAN = os.path.join(HERE, "weeks", "2026-W46", "plan.json")
BGM = r"C:\Users\peace\AppData\Local\Doubao\User Data\Default\.doubao\agent_mode\workspace\.user_skills\jianying-editor\assets\audio.mp3"
SKILL_SCRIPTS = r"C:\Users\peace\AppData\Local\Doubao\User Data\Default\.doubao\agent_mode\workspace\.user_skills\jianying-editor\scripts"
FFMPEG = r"C:\ffmpeg\bin\ffmpeg.exe"

sys.path.insert(0, SKILL_SCRIPTS)
sys.path.insert(0, HERE)
from universal_tts import generate_voice  # noqa: E402
from add_cover_lead import add_cover_lead  # noqa: E402


def cn(n):
    if n >= 10000:
        w, k = n // 10000, (n % 10000) // 1000
        return "%d万%d千" % (w, k) if k else "%d万" % w
    return str(n)


def head_text(kind):
    """标题转口播：带价位的主题把价位提前，避免念成「2026年纯电SUV括号15-20万」"""
    if "(" in kind:
        pre, rest = kind.split("(")
        band, suf = rest.split(")")
        return band.replace("-", "到") + pre.replace("2026 ", "").replace(" ", "") + suf
    return kind.replace("2026 ", "2026年").replace(" ", "")


def voice_text(slot, rows):
    """口播只点冠军+亚军：画面已有完整 top10，口播念到第 3 名会超过 8.5s 被截断"""
    head = head_text(slot["kind"])
    a, b = rows[0]["series_name"], rows[1]["series_name"]
    return "%s榜，%s卖了%s台第一，%s第二。" % (head, a, cn(rows[0]["count"]), b)


def dur(path):
    """本机没装 ffprobe，用 ffmpeg -i 的 stderr 里 Duration 行取时长"""
    r = subprocess.run([FFMPEG, "-i", path], capture_output=True, text=True, encoding="utf-8", errors="replace")
    for line in (r.stderr or "").splitlines():
        if "Duration:" in line:
            t = line.split("Duration:")[1].split(",")[0].strip()
            try:
                h, m, s = t.split(":")
                return int(h) * 3600 + int(m) * 60 + float(s)
            except Exception:
                return 0.0
    return 0.0


def mix(video, wav, out):
    cmd = [FFMPEG, "-y", "-v", "error",
           "-i", video, "-i", wav, "-i", BGM,
           "-filter_complex",
           "[1:a]adelay=300|300,volume=1.3[vo];[2:a]atrim=0:8.5,volume=0.22[bg];"
           "[vo][bg]amix=inputs=2:duration=first:dropout_transition=0[a]",
           "-map", "0:v", "-map", "[a]",
           "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", "8.5", out]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print("  [混音 FAIL]", (r.stderr or "")[-400:])
        return False
    return True


def cover(video, out_png):
    """封面取动画末段（8.3s）：10 行已全部弹完，是完整榜单
    注：原链路取 4.25s 中点帧，此时只弹到第 8 行、底部大片空白，观感像缺了两行"""
    r = subprocess.run([FFMPEG, "-y", "-ss", "8.3", "-i", video, "-frames:v", "1", "-update", "1", out_png],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0 or not os.path.exists(out_png):
        print("  [封面 FAIL]", (r.stderr or "")[-300:])
        return False
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    os.makedirs(TTS_DIR, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)

    slots = json.load(open(PLAN, encoding="utf-8"))["slots"]
    only = [int(x) for x in a.only.split(",")] if a.only else list(range(1, len(slots) + 1))

    for idx, slot in enumerate(slots, 1):
        if idx not in only:
            continue
        name = slot["file"]
        anim = os.path.join(DEMO, "%s_8.5s.mp4" % name)
        final = os.path.join(OUT_DIR, "%s_9s.mp4" % name)
        if not os.path.exists(anim):
            print("[%02d] %s 缺动画文件，跳过" % (idx, name))
            continue
        print("\n[%02d] %s" % (idx, name))

        jp = os.path.join(os.path.dirname(HERE), "01_数据拉取", "data", "%s.json" % name)
        rows = json.load(open(jp, encoding="utf-8"))
        text = voice_text(slot, rows)
        wav = os.path.join(TTS_DIR, "%s.wav" % name)
        if not os.path.exists(wav):
            path = asyncio.run(generate_voice(text, wav, "zh_male_huoli", backend="sami", allow_fallback=True))
            if not path or not os.path.exists(path):
                print("  [配音 FAIL]")
                continue
        d = dur(wav)
        print("  配音 %.2fs / 文案 %s" % (d, text))
        if d > 8.4:
            print("  ⚠️ 配音超过 8.4s，混音时会截断，建议缩短文案")

        vo8 = os.path.join(DEMO, "%s_配音8.5s.mp4" % name)
        if not mix(anim, wav, vo8):
            continue
        cv = os.path.join(DEMO, "covers", "%s_cover.png" % name)
        os.makedirs(os.path.dirname(cv), exist_ok=True)
        if not cover(vo8, cv):
            continue
        if add_cover_lead(vo8, cv, final, 0.5, 9.0):
            print("  ✓ 9s 成片 %.2fs → %s" % (dur(final), final))
        else:
            print("  [封面定格 FAIL]")


if __name__ == "__main__":
    main()
