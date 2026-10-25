#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract_cover.py — 批量提取视频中间帧作为封面图（本地封面自动化第一步）。

用法:
  python3 extract_cover.py <视频目录> [--out <输出目录>] [--ratio 0.5]

行为:
  - 扫描 <视频目录> 下所有 *_9s配音.mov（可配置后缀）
  - ffprobe 读实际时长 → 取 --ratio 对应时间点帧
  - ffmpeg 提取为 JPG（1080x1440 竖版原比例）到 --out（默认 <视频目录>/../封面帧）

说明: 提取后如需应用为视频号封面，需在视频号后台发布页"封面"区
      (a) 上传该 JPG（若平台支持上传封面），或
      (b) 从视频中选帧拖到同一时间点（可再配 browser-use 自动化）。
"""
import argparse
import glob
import os
import subprocess
import sys

SUFFIXES = ("_9s配音.mov", ".mov", ".mp4")


def find_videos(src: str) -> list:
    if os.path.isfile(src):
        return [src]
    files = []
    for s in SUFFIXES:
        files += glob.glob(os.path.join(src, f"*{s}"))
    # 去重保序
    seen, out = set(), []
    for f in files:
        if f not in seen:
            seen.add(f)
            out.append(f)
    return out


def duration(f: str) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nk=1:nw=1", f],
        capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def extract_cover(f: str, out_dir: str, ratio: float) -> str:
    dur = duration(f)
    if dur <= 0:
        return ""
    mid = dur * ratio
    base = os.path.splitext(os.path.basename(f))[0]
    out = os.path.join(out_dir, f"{base}.jpg")
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{mid:.2f}",
         "-i", f, "-frames:v", "1", "-q:v", "2", out],
        check=True)
    return out


def main():
    ap = argparse.ArgumentParser(description="提取视频中间帧作封面")
    ap.add_argument("src", help="视频目录或单个视频文件")
    ap.add_argument("--out", default=None, help="输出目录（默认 <视频所在目录>/../封面帧）")
    ap.add_argument("--ratio", type=float, default=0.5, help="取帧位置占时长比例，默认 0.5=中间")
    args = ap.parse_args()

    videos = find_videos(args.src)
    if not videos:
        print("no videos found")
        sys.exit(1)
    out_dir = args.out
    if out_dir is None:
        parent = os.path.dirname(args.src) if os.path.isdir(args.src) else os.path.dirname(args.src)
        out_dir = os.path.join(os.path.dirname(parent) if os.path.basename(parent) else parent, "封面帧")
        if os.path.isdir(args.src):
            # 视频目录 → 上级/<封面帧>
            out_dir = os.path.join(os.path.dirname(args.src.rstrip("/\\")), "封面帧")
    os.makedirs(out_dir, exist_ok=True)

    ok = 0
    for v in videos:
        base = os.path.splitext(os.path.basename(v))[0]
        dur = duration(v)
        out = extract_cover(v, out_dir, args.ratio)
        if out:
            print(f"{base}  dur={dur:.2f}s  mid={dur*args.ratio:.2f}s -> {os.path.basename(out)}")
            ok += 1
        else:
            print(f"{base}  FAILED")
    print(f"done: {ok}/{len(videos)} covers -> {out_dir}")


if __name__ == "__main__":
    main()
