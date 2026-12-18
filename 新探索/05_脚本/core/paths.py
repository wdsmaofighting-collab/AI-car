# -*- coding: utf-8 -*-
"""产物落盘路径契约：显式、任务隔离、原子防覆盖。

为什么需要这一层：
- 各形态渲染器历史上都写死 `C.IMGDIR` / `C.OUTDIR`，而这两个常量来自
  `CAR_PERIOD`/`CAR_WEEK` 环境变量。任务创建后环境变量漂移，就会把图写到
  别的期次目录，并在同名时直接覆盖别人的成图。
- 只做 `exists()` 再写仍然有 TOCTOU 窗口：两个任务同时判断"不存在"，
  后写的那个就覆盖了先写的。

本模块提供三件事：
1. `image_dir_scope()` / `video_dir_scope()`：在调用栈内声明本次产物的目标目录
   （contextvars，多线程/多任务互不串扰，不改全局配置）。
2. `open_image_target()` / `reserve_video_target()`：**独占创建**目标文件
   （`O_CREAT|O_EXCL`），拿到句柄/路径才允许写入。目标已存在即
   `ImageTargetExists`，不做覆盖、不做删除。
3. `atomic_move_no_overwrite()`：settle/改名也只走"不存在才落地"的路径
   （硬链接或独占复制），绝不使用可覆盖既有文件的 `os.replace`。

Windows 说明：`os.link` 在 NTFS 上可用且目标存在时抛 `FileExistsError`；
若文件系统不支持硬链接（FAT/exFAT、跨卷），自动退化为独占创建 + 流复制，
两条路径都是"目标存在就失败"。
"""
import contextlib
import contextvars
import os

import week_config as C


class ImageTargetExists(FileExistsError):
    """目标文件已存在。调用方必须转人工或换唯一路径，不得覆盖。"""

    def __init__(self, path):
        FileExistsError.__init__(self, "目标文件已存在，拒绝覆盖：%s" % path)
        self.path = path


_IMAGE_DIR = contextvars.ContextVar("ai_car_image_dir", default=None)
_VIDEO_DIR = contextvars.ContextVar("ai_car_video_dir", default=None)


def _default_video_dir():
    return os.path.join(C.OUTDIR, "新形态")


def image_dir():
    """当前出图目录：作用域内优先，否则历史默认 C.IMGDIR。"""
    return _IMAGE_DIR.get() or C.IMGDIR


def video_dir():
    """当前成片目录：作用域内优先，否则历史默认 `<OUTDIR>/新形态`。"""
    return _VIDEO_DIR.get() or _default_video_dir()


@contextlib.contextmanager
def image_dir_scope(path):
    """在 with 块内把出图目录固定为 path（必须绝对路径）。"""
    if path is not None and not os.path.isabs(path):
        raise ValueError("出图目录必须是绝对路径：%r" % (path,))
    token = _IMAGE_DIR.set(path)
    try:
        yield path
    finally:
        _IMAGE_DIR.reset(token)


@contextlib.contextmanager
def video_dir_scope(path):
    """在 with 块内把成片目录固定为 path（必须绝对路径）。"""
    if path is not None and not os.path.isabs(path):
        raise ValueError("成片目录必须是绝对路径：%r" % (path,))
    token = _VIDEO_DIR.set(path)
    try:
        yield path
    finally:
        _VIDEO_DIR.reset(token)


def _check_name(name):
    if not name:
        raise ValueError("产物文件名不能为空")
    if os.path.basename(name) != name or "/" in name or "\\" in name:
        raise ValueError("产物文件名不合法：%r" % (name,))
    if name in (".", ".."):
        raise ValueError("产物文件名不合法：%r" % (name,))
    return name


def safe_image_target(directory, name):
    """返回目录下的目标文件路径；已存在则抛 ImageTargetExists。

    仅用于"只做检查、稍后由别的进程写入"的场景（例如校验台账命名）。
    真正写盘请用 `open_image_target()`，它把检查与创建合并成一次原子操作。
    """
    _check_name(name)
    path = os.path.join(directory, name)
    if os.path.exists(path):
        raise ImageTargetExists(path)
    return path


def prepare_image_target(directory, name):
    """建目录后分配目标路径，语义同 safe_image_target（保留旧接口）。"""
    os.makedirs(directory, exist_ok=True)
    return safe_image_target(directory, name)


@contextlib.contextmanager
def open_image_target(directory, name):
    """独占创建目标图片文件并交出可写句柄，yield (path, fileobj)。

    - 目标已存在 → 立即 `ImageTargetExists`，原文件一个字节都不动；
    - 两个进程/线程同时抢同名 → 只有一个能拿到 `O_EXCL` 句柄；
    - 写入过程中抛异常 → 关闭并删除**本次刚创建的**占位文件（不碰既有文件）。
    """
    _check_name(name)
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, name)
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0)
    try:
        fd = os.open(path, flags, 0o666)
    except FileExistsError:
        raise ImageTargetExists(path)
    handle = os.fdopen(fd, "wb")
    try:
        yield path, handle
        handle.flush()
        os.fsync(handle.fileno())
    except BaseException:
        handle.close()
        with contextlib.suppress(OSError):
            os.unlink(path)
        raise
    else:
        handle.close()


def reserve_video_target(directory, name):
    """独占创建成片目标文件，返回路径（占位 0 字节）。

    ffmpeg 等外部编码器需要"路径"而不是句柄，所以先原子占位：
    目标已存在即 `ImageTargetExists`；失败时调用方负责 `discard_target(path)`。
    """
    _check_name(name)
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, name)
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0)
    try:
        os.close(os.open(path, flags, 0o666))
    except FileExistsError:
        raise ImageTargetExists(path)
    return path


def discard_target(path):
    """删除本进程刚占位的空文件；只删 0 字节文件，避免误伤真实产物。"""
    with contextlib.suppress(OSError):
        if os.path.exists(path) and os.path.getsize(path) == 0:
            os.unlink(path)


def atomic_move_no_overwrite(src, dst):
    """把 src 移到 dst，且 dst 必须原本不存在。

    优先 `os.link`（NTFS/EXT4 上原子、目标存在即 FileExistsError），
    成功后删 src；不支持硬链接时退化为独占创建 + 流复制。
    任何失败都不留下半截 dst。
    """
    if os.path.abspath(src) == os.path.abspath(dst):
        return dst
    os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
    try:
        os.link(src, dst)
    except FileExistsError:
        raise ImageTargetExists(dst)
    except OSError:
        # 跨卷或不支持硬链接：独占创建目标，再流复制
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0)
        try:
            fd = os.open(dst, flags, 0o666)
        except FileExistsError:
            raise ImageTargetExists(dst)
        try:
            with os.fdopen(fd, "wb") as out, open(src, "rb") as inp:
                for chunk in iter(lambda: inp.read(1024 * 1024), b""):
                    out.write(chunk)
                out.flush()
                os.fsync(out.fileno())
        except BaseException:
            with contextlib.suppress(OSError):
                os.unlink(dst)
            raise
    else:
        # 硬链接成功：删除源文件名（inode 仍被 dst 引用）
        os.unlink(src)
    return dst


def settle_target(src, dst):
    """settle 语义：src 已在正确位置就直接返回，否则原子搬到 dst。"""
    if os.path.abspath(src) == os.path.abspath(dst):
        return dst
    return atomic_move_no_overwrite(src, dst)
