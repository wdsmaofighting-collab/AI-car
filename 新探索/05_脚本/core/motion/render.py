# -*- coding: utf-8 -*-
"""逐帧渲染 + 管道推给 ffmpeg。

为什么用管道而不是先存 288 张 png：本机 4 核 8G，288 张 1080×1920 PNG 约 1.2GB，
既慢又占盘。这里是「画一帧 → 塞进 stdin → 丢」的流式写法，内存里只有一帧。
"""
import json
import os
import subprocess
import time

from PIL import Image

from core.motion import theme as T

FFMPEG = os.environ.get("AI_CAR_FFMPEG") or r"C:\ffmpeg\bin\ffmpeg.exe"
FFPROBE = os.environ.get("AI_CAR_FFPROBE") or r"C:\ffmpeg\bin\ffprobe.exe"


def render_video(scene, out_mp4, audio=None, seconds=T.SECONDS, fps=T.FPS,
                 cover_png=None, cover_time=6.0, crf=18):
    """渲染一支竖屏样片，返回统计信息 dict。"""
    frames = int(round(seconds * fps))
    os.makedirs(os.path.dirname(os.path.abspath(out_mp4)) or ".", exist_ok=True)

    cmd = [FFMPEG, "-y", "-v", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", "%dx%d" % (T.W, T.H), "-r", str(fps), "-i", "-"]
    if audio:
        cmd += ["-i", audio]
    cmd += ["-map", "0:v"]
    if audio:
        cmd += ["-map", "1:a", "-af", "apad", "-c:a", "aac", "-b:a", "128k", "-ar", "44100"]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", str(crf),
            "-pix_fmt", "yuv420p", "-r", str(fps), "-t", "%.3f" % seconds,
            "-movflags", "+faststart", out_mp4]

    t0 = time.time()
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                            stderr=subprocess.PIPE)
    cover_frame = int(round(cover_time * fps))
    try:
        for i in range(frames):
            # scene.frame 接收 0~1 归一化进度，避免 288 帧里出现 0.9999 的浮点抖动
            img = scene.frame(i / float(frames))
            if cover_png and i == cover_frame:
                os.makedirs(os.path.dirname(os.path.abspath(cover_png)) or ".", exist_ok=True)
                img.save(cover_png, format="PNG")
            proc.stdin.write(img.tobytes())
    finally:
        try:
            proc.stdin.close()
        except Exception:
            pass
    err = proc.stderr.read().decode("utf-8", "ignore")
    code = proc.wait()
    if code != 0:
        raise RuntimeError("ffmpeg 合成失败(%s)：%s" % (code, err[-1200:]))

    info = probe(out_mp4)
    info["render_seconds"] = round(time.time() - t0, 1)
    info["frames_expected"] = frames
    return info


def render_cover(scene, cover_png, at=6.0):
    """单独补一张封面（时间单位：秒）。"""
    img = scene.frame(min(1.0, max(0.0, at / float(T.SECONDS))))
    os.makedirs(os.path.dirname(os.path.abspath(cover_png)) or ".", exist_ok=True)
    img.save(cover_png, format="PNG")
    return cover_png


def probe(path):
    cmd = [FFPROBE, "-v", "error", "-show_entries",
           "format=duration,size,bit_rate:stream=codec_type,codec_name,width,height,"
           "r_frame_rate,nb_frames",
           "-of", "json", path]
    try:
        out = subprocess.run(cmd, capture_output=True, timeout=60).stdout.decode("utf-8", "ignore")
        data = json.loads(out or "{}")
    except Exception:
        return {"duration": -1, "bytes": -1}
    fmt = data.get("format") or {}
    streams = data.get("streams") or []
    v = next((s for s in streams if s.get("codec_type") == "video"), {})
    a = next((s for s in streams if s.get("codec_type") == "audio"), {})
    return {
        "duration": round(float(fmt.get("duration") or -1), 3),
        "bytes": int(fmt.get("size") or -1),
        "vcodec": v.get("codec_name"),
        "acodec": a.get("codec_name"),
        "width": v.get("width"),
        "height": v.get("height"),
        "fps": v.get("r_frame_rate"),
        "frames": int(v.get("nb_frames") or -1),
        "has_audio": bool(a),
    }


def first_frame_png(mp4, out_png):
    os.makedirs(os.path.dirname(os.path.abspath(out_png)) or ".", exist_ok=True)
    cmd = [FFMPEG, "-v", "error", "-y", "-i", mp4, "-vf", "select=eq(n\\,0)",
           "-frames:v", "1", out_png]
    subprocess.run(cmd, check=True, timeout=90)
    return out_png


def cover_diff(first_png, cover_png, size=32):
    """与 preflight 同口径：32×32 灰度平均绝对差。"""
    a = Image.open(first_png).convert("L").resize((size, size)).tobytes()
    b = Image.open(cover_png).convert("L").resize((size, size)).tobytes()
    return sum(abs(x - y) for x, y in zip(a, b)) / float(len(a))
