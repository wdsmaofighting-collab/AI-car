# -*- coding: utf-8 -*-
"""产物落盘路径契约：显式、任务隔离、绝不覆盖既有文件。

为什么需要这一层：
- 各形态渲染器历史上都写死 `C.IMGDIR` / `C.OUTDIR`，而这两个常量来自
  `CAR_PERIOD`/`CAR_WEEK` 环境变量。任务创建后环境变量漂移，就会把图写到
  别的期次目录，并在同名时直接覆盖别人的成图。
- 这里提供两件事：
  1. `image_dir_scope(path)`：在调用栈内声明“本次出图的目标目录”。
     用 contextvars 而不是改全局配置，多线程/多任务互不串扰。
  2. `prepare_image_target(dir, name)`：分配唯一目标路径，**目标已存在就报错**，
     不做覆盖、不做删除。

约定：显式传参优先（`api.image.render(..., imgdir=...)`），深层渲染器通过
`image_dir()` 读取当前作用域；没有作用域时回落到历史默认 `C.IMGDIR`，
但覆盖保护依然生效。
"""
import contextlib
import contextvars
import os

import week_config as C


class ImageTargetExists(FileExistsError):
    """目标图片已存在。调用方必须转人工或换唯一路径，不得覆盖。"""

    def __init__(self, path):
        FileExistsError.__init__(self, "目标成图已存在，拒绝覆盖：%s" % path)
        self.path = path


_IMAGE_DIR = contextvars.ContextVar("ai_car_image_dir", default=None)


def image_dir():
    """当前出图目录：作用域内优先，否则历史默认 C.IMGDIR。"""
    return _IMAGE_DIR.get() or C.IMGDIR


@contextlib.contextmanager
def image_dir_scope(path):
    """在 with 块内把出图目录固定为 path（绝对路径优先校验）。"""
    if path is not None and not os.path.isabs(path):
        raise ValueError("出图目录必须是绝对路径：%r" % (path,))
    token = _IMAGE_DIR.set(path)
    try:
        yield path
    finally:
        _IMAGE_DIR.reset(token)


def safe_image_target(directory, name):
    """返回目录下的目标文件路径；已存在则抛 ImageTargetExists（fail closed）。"""
    if not name:
        raise ValueError("成图文件名不能为空")
    if os.path.basename(name) != name or "/" in name or "\\" in name:
        raise ValueError("成图文件名不合法：%r" % (name,))
    path = os.path.join(directory, name)
    if os.path.exists(path):
        raise ImageTargetExists(path)
    return path


def prepare_image_target(directory, name):
    """建目录后分配目标路径，语义同 safe_image_target。"""
    os.makedirs(directory, exist_ok=True)
    return safe_image_target(directory, name)
