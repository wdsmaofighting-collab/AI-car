# -*- coding: utf-8 -*-
r"""把 6.0s 封面卡做成视频的片头首帧

为什么这样做：
  微信视频号上传后会从「视频片头画面」自动截取 3:4 封面卡片，不读 mp4 内嵌的 cover art。
  本片的 8 秒动画从空白起笔，片头是空的，所以平台截出来的封面是空白/残缺的。
  解法：把已生成的 `_封面3x4.png`（1080×1440，整图完整）上下补象牙底撑成 1080×1920，
  作为片头静止卡替换掉原本空白的前 N 秒（动画在这个区间本就没有信息，替换不损内容）。
  平台按中央裁 3:4 时，裁出来的正好就是这张完整封面。

输出：`<成片目录>\_发布版\<原文件名>`，时长仍为 8.00s，音频原样 copy。

用法：
  python make_video_cover.py --only 2026-11-15_1900
  python make_video_cover.py --dir "04_成片\本周_2026-11-13至11-15" --dry
"""
import argparse
import glob
import os
import subprocess
import sys

from PIL import Image

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import week_config as C  # noqa: E402  统一配置：周目录、ffmpeg、封面帧时间

BASE = C.BASE
FFMPEG = C.FF
FFPROBE = C.FP
BG = (244, 242, 237)
W, H = 1080, 1920
CARD_H = 1440


def make_card(cover3x4, out_card):
    im = Image.open(cover3x4).convert("RGB")
    if im.size != (W, CARD_H):
        im = im.resize((W, CARD_H), Image.LANCZOS)
    canvas = Image.new("RGB", (W, H), BG)
    canvas.paste(im, (0, (H - CARD_H) // 2))
    canvas.save(out_card, quality=95)
    return out_card


def build(video, card, out_path, lead):
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    # 音频同样要裁掉被封面卡替换掉的那 lead 秒，否则音画错位 lead 秒；
    # 且必须重编码而不是 copy：配音较长时音频流会顶到 8.0s 边界，copy 会被整条丢弃（出过哑片）
    fc = (
        "[0:v]fps=30,scale=%d:%d,format=yuv420p[c];"
        "[1:v]trim=start=%.3f,setpts=PTS-STARTPTS,format=yuv420p[t];"
        "[c][t]concat=n=2:v=1:a=0[v];"
        "[1:a]atrim=start=%.3f,asetpts=PTS-STARTPTS[a]" % (W, H, lead, lead)
    )
    cmd = [
        FFMPEG, "-y", "-v", "error",
        "-loop", "1", "-framerate", "30", "-t", "%.3f" % lead, "-i", card,
        "-i", video,
        "-filter_complex", fc,
        "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-crf", "19", "-preset", "medium", "-pix_fmt", "yuv420p",
        "-r", "30", "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-movflags", "+faststart",
        "-t", "8.0", out_path,
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if r.returncode != 0:
        return None, (r.stderr or "")[-400:]
    return out_path, None


def probe(path):
    cmd = [FFPROBE, "-v", "error", "-show_entries",
           "stream=codec_type,width,height,nb_frames:format=duration",
           "-of", "default=nw=1", path]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    return r.stdout.strip().replace("\n", " | ")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=C.OUTDIR)
    ap.add_argument("--only", default="")
    ap.add_argument("--skip-dates", default="2026-11-13",
                    help="逗号分隔，跳过的日期前缀（默认已发布的 2026-11-13）")
    ap.add_argument("--lead", type=float, default=C.CARD_LEAD,
                    help="片头封面卡时长（秒），须小于 LEAD 0.25+冗余")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()

    cdir = os.path.join(a.dir, "_封面")
    outdir = os.path.join(a.dir, "_发布版")
    vids = sorted(glob.glob(os.path.join(a.dir, "*_8s.mp4")))
    skips = [s.strip() for s in a.skip_dates.split(",") if s.strip()]
    vids = [v for v in vids if not any(os.path.basename(v).startswith(s) for s in skips)]
    if a.only:
        vids = [v for v in vids if a.only in os.path.basename(v)]
    if not vids:
        print("没有匹配的成片")
        return 1

    ok = 0
    for v in vids:
        stem = os.path.basename(v)[:-4]
        key = stem[:-3] if stem.endswith("_8s") else stem
        c34 = os.path.join(cdir, key + "_封面3x4.png")
        if not os.path.exists(c34):
            print("[skip] 缺 3:4 封面：%s" % key)
            continue
        card = os.path.join(cdir, key + "_卡片.png")
        make_card(c34, card)
        out = os.path.join(outdir, os.path.basename(v))
        if a.dry:
            print("[dry] %s -> %s" % (stem, out))
            ok += 1
            continue
        p, err = build(v, card, out, a.lead)
        if not p:
            print("[fail] %s : %s" % (stem, err))
            continue
        print("[ok] %s" % os.path.basename(out))
        print("     %s" % probe(out))
        ok += 1

    print("完成 %d / %d" % (ok, len(vids)))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
