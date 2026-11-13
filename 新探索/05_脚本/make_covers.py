# -*- coding: utf-8 -*-
r"""统一抽视频帧生成封面（铁律：固定取第 6.0 秒）

用法：
  python make_covers.py                       # 处理成片目录下全部 _8s.mp4，取 6.0s
  python make_covers.py --time 6.0 --skip-dates 2026-11-13
  python make_covers.py --also-3x4            # 顺带生成 1080x1440 的 3:4 版
  python make_covers.py --dry

输出：
  04_成片\<周目录>\_封面\<同名>_封面.png     1080x1920
  （--also-3x4 时）<同名>_封面3x4.png        1080x1440
"""
import argparse
import glob
import os
import subprocess
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import week_config as C  # noqa: E402  统一配置：周目录、ffmpeg、封面帧时间

BASE = C.BASE
FFMPEG = C.FF
DEFAULT_DIR = C.OUTDIR
DEFAULT_TIME = C.COVER_AT
BG = (244, 242, 237)  # 与图内底色 #F4F2ED 一致


def extract_frame(video, out, t):
    cmd = [FFMPEG, "-y", "-ss", "%.3f" % t, "-i", video,
           "-frames:v", "1", "-q:v", "1", out]
    p = subprocess.run(cmd, capture_output=True)
    if p.returncode != 0:
        return False, (p.stderr or b"").decode("utf-8", "ignore")[-120:]
    return True, ""


def make_3x4(src, dst, w=1080, h=1440):
    from PIL import Image
    im = Image.open(src).convert("RGB")
    scale = h / im.height
    nw = int(round(im.width * scale))
    im2 = im.resize((nw, h), Image.LANCZOS)
    canvas = Image.new("RGB", (w, h), BG)
    canvas.paste(im2, ((w - nw) // 2, 0))
    canvas.save(dst, "PNG", optimize=True)
    return os.path.getsize(dst)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=DEFAULT_DIR)
    ap.add_argument("--time", type=float, default=DEFAULT_TIME, help="取第几秒的帧，默认 6.0（铁律）")
    ap.add_argument("--skip-dates", default="", help="逗号分隔的日期前缀，跳过（如已发布）")
    ap.add_argument("--only", default="", help="逗号分隔的文件名前缀，只处理这些")
    ap.add_argument("--also-3x4", action="store_true")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()

    cov = os.path.join(a.dir, "_封面")
    os.makedirs(cov, exist_ok=True)
    skips = [s.strip() for s in a.skip_dates.split(",") if s.strip()]
    only = [s.strip() for s in a.only.split(",") if s.strip()]

    videos = sorted(glob.glob(os.path.join(a.dir, "*_8s.mp4")))
    if skips:
        videos = [v for v in videos if not any(os.path.basename(v).startswith(s) for s in skips)]
    if only:
        videos = [v for v in videos if any(os.path.basename(v).startswith(s) for s in only)]

    print("待处理 %d 条，取帧时间 %.2fs" % (len(videos), a.time))
    ok = fail = 0
    for v in videos:
        stem = os.path.basename(v)[:-len("_8s.mp4")]
        dst = os.path.join(cov, stem + "_封面.png")
        if a.dry:
            print("  [dry] %s -> %s" % (os.path.basename(v), os.path.basename(dst)))
            continue
        good, err = extract_frame(v, dst, a.time)
        if not good:
            print("  [FAIL] %s  %s" % (os.path.basename(v), err))
            fail += 1
            continue
        try:
            from PIL import Image
            w, h = Image.open(dst).size
        except Exception as e:
            print("  [FAIL] 读图失败 %s" % e)
            fail += 1
            continue
        size_kb = os.path.getsize(dst) / 1024
        extra = ""
        if a.also_3x4:
            d2 = os.path.join(cov, stem + "_封面3x4.png")
            s2 = make_3x4(dst, d2)
            extra = " | 3x4 %.0f KB" % (s2 / 1024)
        print("  OK %s  %dx%d  %.0f KB%s" % (os.path.basename(dst), w, h, size_kb, extra))
        if (w, h) != (1080, 1920):
            print("     ! 尺寸非 1080x1920，请检查源成片")
        ok += 1

    print("完成：成功 %d，失败 %d" % (ok, fail))
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
