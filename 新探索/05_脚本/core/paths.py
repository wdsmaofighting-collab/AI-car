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
import errno
import hashlib
import os
import uuid

import week_config as C


class ImageTargetExists(FileExistsError):
    """目标文件已存在。调用方必须转人工或换唯一路径，不得覆盖。"""

    def __init__(self, path):
        FileExistsError.__init__(self, "目标文件已存在，拒绝覆盖：%s" % path)
        self.path = path


class AtomicPublishUnsupported(RuntimeError):
    """目标文件系统无法提供 no-replace 原子定名：拒绝落定，不伪称原子。"""

    def __init__(self, path, detail=""):
        RuntimeError.__init__(
            self, "目标文件系统不支持无覆盖原子定名，拒绝落定：%s %s" % (path, detail))
        self.path = path


PART_SUFFIX = ".part"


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


def _sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def part_path(dst):
    """目标同目录下的唯一临时名（`.<name>.<uuid>.part`），跨卷落定专用。"""
    folder = os.path.dirname(dst) or "."
    return os.path.join(
        folder, ".%s.%s%s" % (os.path.basename(dst), uuid.uuid4().hex, PART_SUFFIX))


def is_transient_target(path):
    """是否为落定过程中的临时文件：区分"未完成产物"与"正式成品"。"""
    return os.path.basename(path).endswith(PART_SUFFIX) and \
        os.path.basename(path).startswith(".")


def list_transient_files(directory):
    """列出目录内残留的临时文件（只报告，不自动删除）。"""
    if not os.path.isdir(directory):
        return []
    return [os.path.join(directory, name) for name in sorted(os.listdir(directory))
            if is_transient_target(name)]


def _link_no_overwrite(src, dst):
    """同文件系统内的原子 no-replace 定名：目标存在即 ImageTargetExists。"""
    try:
        os.link(src, dst)
    except FileExistsError:
        raise ImageTargetExists(dst)
    return dst


def _copy_to(path, src):
    """把 src 完整复制到 path（独占创建），flush + fsync 后返回字节数。"""
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0)
    fd = os.open(path, flags, 0o666)
    total = 0
    with os.fdopen(fd, "wb") as out, open(src, "rb") as inp:
        for chunk in iter(lambda: inp.read(1024 * 1024), b""):
            out.write(chunk)
            total += len(chunk)
        out.flush()
        os.fsync(out.fileno())
    return total


def atomic_move_no_overwrite(src, dst):
    """把 src 移到 dst，且 dst 必须原本不存在。

    - 同文件系统：`os.link`（原子、目标存在即 FileExistsError），成功删 src；
    - 跨卷/不支持硬链接：先在 **dst 同目录** 建 `.<name>.<uuid>.part`，
      完整复制 + fsync + 校验大小与 SHA256，再用 `os.link` 把临时文件
      原子无覆盖地定名成 dst，最后删临时文件与 src。复制期间最终目标不可见。
    - 目标文件系统连硬链接都不支持 → `AtomicPublishUnsupported`，明确拒绝。
    任何失败都不留半截 dst，也不丢 src。
    """
    if os.path.abspath(src) == os.path.abspath(dst):
        return dst
    if not os.path.isfile(src):
        raise FileNotFoundError("源文件不存在：%s" % src)
    os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)

    try:
        _link_no_overwrite(src, dst)
    except ImageTargetExists:
        raise
    except OSError as exc:
        if exc.errno == errno.EEXIST:
            raise ImageTargetExists(dst)
        # EXDEV / 不支持硬链接：走目标端临时文件 + 校验 + 原子定名
        _settle_via_part(src, dst, exc)
    else:
        os.unlink(src)
    return dst


def _settle_via_part(src, dst, cause):
    tmp = part_path(dst)
    try:
        expected_size = os.path.getsize(src)
        expected_sha = _sha256_file(src)
        written = _copy_to(tmp, src)
        if written != expected_size or _sha256_file(tmp) != expected_sha:
            raise RuntimeError("跨卷复制校验失败（大小或摘要不一致）：%s" % tmp)
        try:
            _link_no_overwrite(tmp, dst)
        except ImageTargetExists:
            raise
        except OSError as exc:
            if exc.errno == errno.EEXIST:
                raise ImageTargetExists(dst)
            raise AtomicPublishUnsupported(
                dst, "（初试 %s；临时文件定名 %s）" % (cause, exc))
    except BaseException:
        with contextlib.suppress(OSError):
            if os.path.exists(tmp):
                os.unlink(tmp)
        raise
    with contextlib.suppress(OSError):
        os.unlink(tmp)
    os.unlink(src)
    return dst


def settle_target(src, dst):
    """settle 语义：src 已在正确位置就直接返回，否则原子搬到 dst。"""
    if os.path.abspath(src) == os.path.abspath(dst):
        return dst
    return atomic_move_no_overwrite(src, dst)
