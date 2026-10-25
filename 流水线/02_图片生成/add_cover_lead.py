#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""add_cover_lead.py — 封面定格前置拼接（铁律 8 落地：中间视频帧作为封面）。

用法:
  python3 add_cover_lead.py <成片视频> <封面JPG> --out <输出.mp4> [--lead 0.5] [--total 9.0]

行为:
  把 <封面JPG>（= 成片中间帧，extract_cover.py 产出）静止 <--lead> 秒拼到
  <成片视频> 最前面，音频前补同长静音；成片总时长 = <--total>。
  默认: 0.5s 定格 + 8.5s 动画 = 9.0s（用户拍板：9s 成片 = 0.5s 中间帧定格封面 + 8.5s 动画）。

原理:
  - 封面帧=动画 50% 时长帧（中间视频帧作为封面）
  - 定格在片头后，视频首帧=中间帧完整榜单，任何"取首帧作封面"的入口
    （视频号上传默认封面/微信发送卡片/Finder 缩略图）都会直接显示中间帧画面
  - "先看结果再看过程"：先看到完整榜单定格 0.5s，再进入动画（用户已确认可接受）
"""
import argparse
import os
import subprocess
import sys


def add_cover_lead(video: str, cover: str, out: str, lead: float = 0.5, total: float = 9.0) -> bool:
    anim_dur = total - lead
    cmd = ["ffmpeg", "-y", "-v", "error",
           "-loop", "1", "-framerate", "30", "-t", f"{lead:.3f}", "-i", cover,
           "-i", video,
           "-f", "lavfi", "-t", f"{lead:.3f}", "-i", "anullsrc=r=48000:cl=stereo",
           "-filter_complex",
           f"[0:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,"
           f"setsar=1,fps=30,format=yuv420p[leadv];"
           f"[1:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,"
           f"setsar=1,fps=30,format=yuv420p[origv];"
           f"[leadv][origv]concat=n=2:v=1:a=0[outv];"
           f"[2:a][1:a]concat=n=2:v=0:a=1[outa]",
           "-map", "[outv]", "-map", "[outa]",
           "-c:v", "libx264", "-preset", "medium", "-crf", "18",
           "-c:a", "aac", "-b:a", "128k",
           "-t", f"{total:.3f}", "-movflags", "+faststart", out]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print("  [add_cover_lead FAIL]", r.stderr[-500:] if r.stderr else "no stderr")
        return False
    return True


def main():
    ap = argparse.ArgumentParser(description="封面定格前置拼接（9s = 0.5s 中间帧定格 + 8.5s 动画）")
    ap.add_argument("video", help="成片视频（8.5s 动画+配音）")
    ap.add_argument("cover", help="封面 JPG（成片中间帧，extract_cover.py 产出）")
    ap.add_argument("--out", default=None, help="输出文件（默认 <视频名>_9s封面.mp4）")
    ap.add_argument("--lead", type=float, default=0.5, help="封面定格秒数，默认 0.5")
    ap.add_argument("--total", type=float, default=9.0, help="成片总时长秒数，默认 9.0")
    args = ap.parse_args()

    if not os.path.exists(args.video) or not os.path.exists(args.cover):
        print(f"input missing: video={os.path.exists(args.video)} cover={os.path.exists(args.cover)}")
        sys.exit(1)
    out = args.out
    if out is None:
        base = os.path.splitext(os.path.basename(args.video))[0]
        out = os.path.join(os.path.dirname(args.video), base + "_9s封面.mp4")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    if add_cover_lead(args.video, args.cover, out, args.lead, args.total):
        print(f"OK → {out}（{args.lead}s 定格 + {args.total - args.lead}s 动画 = {args.total}s）")
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()
