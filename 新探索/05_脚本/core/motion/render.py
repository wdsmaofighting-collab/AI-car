# -*- coding: utf-8 -*-
"""逐帧渲染 + 管道推给 ffmpeg（009-R1 加固版）。

为什么用管道而不是先存 288 张 png：本机 4 核 8G，288 张 1080×1920 PNG 约 1.2GB，
既慢又占盘。这里是「画一帧 → 塞进 stdin → 丢」的流式写法，内存里只有一帧。

安全约定（009-R1 新增）：
- 不使用 `ffmpeg -y`，也不直接写目标路径：先写同目录唯一 `.part` 文件，
  再走 `core.paths.atomic_move_no_overwrite` 定名。目标已存在即失败，绝不覆盖。
- 渲染过程用 psutil 定期采样本进程与 ffmpeg 子进程，记录峰值；
  结束时 RSS 与采样峰值分开记，不拿「结束时的值」冒充峰值。
"""
import json
import os
import shutil
import subprocess
import threading
import time
import uuid

from PIL import Image

from core import paths as P
from core.motion import theme as T

FFMPEG = os.environ.get("AI_CAR_FFMPEG") or shutil.which("ffmpeg") or r"C:\ffmpeg\bin\ffmpeg.exe"
FFPROBE = os.environ.get("AI_CAR_FFPROBE") or shutil.which("ffprobe") or r"C:\ffmpeg\bin\ffprobe.exe"


class _Sampler(threading.Thread):
    """每 interval 秒采一次：本进程 RSS、ffmpeg 子进程 RSS/CPU。

    009-R2：事件名必须是 `_stop_event`。Python 3.10~3.12 的 `threading.Thread`
    内部自带 `_stop()` 方法，同名属性会把它覆盖掉，`join()` 时会炸。
    """

    def __init__(self, pid, interval=0.5):
        threading.Thread.__init__(self, daemon=True)
        self.pid = pid
        self.interval = interval
        self.samples = []
        self._stop_event = threading.Event()

    def run(self):
        try:
            import psutil
        except Exception:  # noqa: BLE001
            return
        me = psutil.Process()
        child = None
        try:
            child = psutil.Process(self.pid)
        except Exception:  # noqa: BLE001
            pass
        while not self._stop_event.is_set():
            rec = {"t": round(time.time(), 3)}
            try:
                rec["py_rss_mb"] = round(me.memory_info().rss / 1048576.0, 1)
                rec["py_cpu"] = round(me.cpu_percent(interval=None), 1)
            except Exception:  # noqa: BLE001
                pass
            if child is not None:
                try:
                    if child.is_running():
                        rec["ff_rss_mb"] = round(
                            child.memory_info().rss / 1048576.0, 1)
                        rec["ff_cpu"] = round(child.cpu_percent(interval=None), 1)
                except Exception:  # noqa: BLE001
                    pass
            self.samples.append(rec)
            self._stop_event.wait(self.interval)

    def stop(self):
        self._stop_event.set()
        self.join(timeout=3)

    def summary(self):
        def peak(key):
            vals = [s[key] for s in self.samples if key in s]
            return max(vals) if vals else None
        return {
            "samples": len(self.samples),
            "py_rss_peak_mb": peak("py_rss_mb"),
            "ff_rss_peak_mb": peak("ff_rss_mb"),
            "ff_cpu_peak": peak("ff_cpu"),
        }


def _atomic_png(img, out_png):
    """PNG 防覆盖落盘：目标存在就抛 ImageTargetExists，否则临时文件 + 原子定名。"""
    out_png = os.path.abspath(out_png)
    os.makedirs(os.path.dirname(out_png) or ".", exist_ok=True)
    if os.path.exists(out_png):
        raise P.ImageTargetExists(out_png)
    tmp = os.path.join(os.path.dirname(out_png), ".%s.%s.tmp.png" % (
        os.path.splitext(os.path.basename(out_png))[0], uuid.uuid4().hex))
    if os.path.exists(tmp):
        raise P.ImageTargetExists(tmp)
    try:
        img.save(tmp, format="PNG")
        P.atomic_move_no_overwrite(tmp, out_png)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return out_png


def render_video(scene, out_mp4, audio=None, seconds=T.SECONDS, fps=T.FPS,
                 cover_png=None, cover_time=6.0, crf=18, preset="medium",
                 sample=True):
    """渲染一支竖屏样片，返回统计信息 dict。

    目标路径必须是「本次运行目录里还不存在」的文件；编码先写 .part，
    成功后才无覆盖地定名，任何一步失败都不会留下半截成片，也不会覆盖旧文件。
    """
    frames = int(round(seconds * fps))
    out_mp4 = os.path.abspath(out_mp4)
    out_dir = os.path.dirname(out_mp4)
    os.makedirs(out_dir, exist_ok=True)
    if os.path.exists(out_mp4):
        raise P.ImageTargetExists(out_mp4)
    if cover_png and os.path.exists(os.path.abspath(cover_png)):
        raise P.ImageTargetExists(os.path.abspath(cover_png))

    tmp_mp4 = os.path.join(out_dir, ".%s.%s.tmp.mp4"
                           % (os.path.splitext(os.path.basename(out_mp4))[0],
                              uuid.uuid4().hex))
    if os.path.exists(tmp_mp4):
        raise P.ImageTargetExists(tmp_mp4)

    cmd = [FFMPEG, "-hide_banner", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", "%dx%d" % (T.W, T.H), "-r", str(fps), "-i", "-"]
    if audio:
        cmd += ["-i", audio]
    cmd += ["-map", "0:v"]
    if audio:
        cmd += ["-map", "1:a", "-af", "apad", "-c:a", "aac", "-b:a", "128k", "-ar", "44100"]
    cmd += ["-c:v", "libx264", "-preset", preset, "-crf", str(crf),
            "-pix_fmt", "yuv420p", "-r", str(fps), "-t", "%.3f" % seconds,
            "-movflags", "+faststart", "-f", "mp4", tmp_mp4]

    t0 = time.time()
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                            stderr=subprocess.PIPE)
    sampler = _Sampler(proc.pid) if sample else None
    metrics = {}
    if sampler:
        sampler.start()
    cover_frame = int(round(cover_time * fps))
    try:
        try:
            for i in range(frames):
                # scene.frame 接收 0~1 归一化进度，避免 288 帧里出现 0.9999 的浮点抖动
                img = scene.frame(i / float(frames))
                if cover_png and i == cover_frame:
                    # 封面同样不许覆盖：先写临时 PNG，再原子定名
                    _atomic_png(img, cover_png)
                proc.stdin.write(img.tobytes())
            proc.stdin.close()
        except BaseException as exc:  # noqa: BLE001
            try:
                proc.stdin.close()
            except Exception:  # noqa: BLE001
                pass
            proc.kill()
            detail = b""
            try:
                detail = proc.stderr.read()
            except Exception:  # noqa: BLE001
                pass
            proc.wait()
            if os.path.exists(tmp_mp4):
                os.unlink(tmp_mp4)
            raise RuntimeError("写帧失败（%s: %s）；ffmpeg: %s"
                               % (type(exc).__name__, exc,
                                  detail.decode("utf-8", "ignore")[-800:]))
        err = proc.stderr.read().decode("utf-8", "ignore")
        code = proc.wait()
    finally:
        # 成功、失败、异常都必须把采样线程收掉，否则 3.10~3.12 会因 join 报错
        if sampler:
            metrics = sampler.summary()
            sampler.stop()

    if code != 0:
        if os.path.exists(tmp_mp4):
            os.unlink(tmp_mp4)
        raise RuntimeError("ffmpeg 合成失败(%s)：%s" % (code, err[-1200:]))

    try:
        P.atomic_move_no_overwrite(tmp_mp4, out_mp4)
    except BaseException:
        # 定名失败也要清掉本轮临时文件，不留半截产物
        if os.path.exists(tmp_mp4):
            os.unlink(tmp_mp4)
        raise

    info = probe(out_mp4)
    info["render_seconds"] = round(time.time() - t0, 1)
    info["frames_expected"] = frames
    info["preset"] = preset
    info["crf"] = crf
    info["sampling"] = metrics
    return info


def render_cover(scene, cover_png, at=6.0):
    """单独补一张封面（时间单位：秒）。不覆盖已有文件。"""
    img = scene.frame(min(1.0, max(0.0, at / float(T.SECONDS))))
    return _atomic_png(img, cover_png)


def probe(path):
    cmd = [FFPROBE, "-v", "error", "-show_entries",
           "format=duration,size,bit_rate:stream=codec_type,codec_name,width,height,"
           "r_frame_rate,nb_frames",
           "-of", "json", path]
    try:
        out = subprocess.run(cmd, capture_output=True, timeout=60).stdout.decode(
            "utf-8", "ignore")
        data = json.loads(out or "{}")
    except Exception:  # noqa: BLE001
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


def _extract_png(mp4, out_png, pre_args=(), post_args=()):
    """抽帧落 PNG：目标已存在直接拒绝，先写 .tmp.png 再原子定名。"""
    out_png = os.path.abspath(out_png)
    os.makedirs(os.path.dirname(out_png) or ".", exist_ok=True)
    if os.path.exists(out_png):
        raise P.ImageTargetExists(out_png)
    tmp = os.path.join(os.path.dirname(out_png), ".%s.%s.tmp.png" % (
        os.path.splitext(os.path.basename(out_png))[0], uuid.uuid4().hex))
    cmd = ([FFMPEG, "-v", "error"] + list(pre_args) +
           ["-i", mp4] + list(post_args) + ["-frames:v", "1", "-n", tmp])
    try:
        subprocess.run(cmd, check=True, timeout=90)
        if not os.path.exists(tmp):
            raise RuntimeError("ffmpeg 未产出帧：%s" % out_png)
        P.atomic_move_no_overwrite(tmp, out_png)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return out_png


def first_frame_png(mp4, out_png):
    return _extract_png(mp4, out_png, post_args=["-vf", "select=eq(n\\,0)"])


def frame_at_index_png(mp4, out_png, index):
    """按帧号精确抽帧（`-ss` 按时间会被近似到邻近帧，末帧必须用帧号）。"""
    return _extract_png(mp4, out_png, post_args=["-vf", "select=eq(n\\,%d)" % int(index)])


def frame_png(mp4, out_png, at_seconds):
    """按时间点抽一帧（给九宫格评审图用）。"""
    return _extract_png(mp4, out_png, pre_args=["-ss", "%.3f" % at_seconds])


def cover_diff(first_png, cover_png, size=32):
    """与 preflight 同口径：32×32 灰度平均绝对差。"""
    a = Image.open(first_png).convert("L").resize((size, size)).tobytes()
    b = Image.open(cover_png).convert("L").resize((size, size)).tobytes()
    return sum(abs(x - y) for x, y in zip(a, b)) / float(len(a))
