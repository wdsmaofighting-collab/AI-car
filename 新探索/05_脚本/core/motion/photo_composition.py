# -*- coding: utf-8 -*-
"""将经审核的真实车型照片叠加到既有数据场景，形成照片优先镜头帧。"""
from __future__ import annotations

from typing import Tuple

from PIL import Image, ImageDraw

from core.editorial.visual_assets import VisualAssetError
from core.motion import theme as T
from core.editorial.visual_media import photo_motion_frame, paste_photo_panel


def compose_scene_with_photo(
    scene,
    photo: Image.Image,
    time_seconds: float,
    photo_box: Tuple[int, int, int, int],
    *,
    photo_progress: float = 0.5,
    motion: str = "push_in",
    radius: int = 28,
    border_color=(230, 238, 248),
    border_width: int = 4,
) -> Image.Image:
    """先渲染现有 Scene，再将真实照片作为主视觉面板合成其上。

    photo_box 必须由镜头模板显式给出，避免自动布局遮挡既有数据；
    返回新 RGB 帧，不修改 scene 或输入 photo。
    """
    frame_method = getattr(scene, "frame", None)
    if not callable(frame_method):
        raise VisualAssetError("scene 必须提供 frame(time_seconds)")
    if not isinstance(photo, Image.Image):
        raise VisualAssetError("photo 必须是已解码的 PIL Image")
    if (not isinstance(photo_box, tuple) or len(photo_box) != 4
            or any(type(v) is not int for v in photo_box)):
        raise VisualAssetError("photo_box 必须是整数坐标元组")
    if type(radius) is not int or radius < 0:
        raise VisualAssetError("radius 必须是非负整数")
    if type(border_width) is not int or border_width < 0:
        raise VisualAssetError("border_width 必须是非负整数")

    base = frame_method(time_seconds)
    if not isinstance(base, Image.Image):
        raise VisualAssetError("scene.frame 必须返回 PIL Image")
    if base.mode != "RGB":
        base = base.convert("RGB")
    left, top, right, bottom = photo_box
    if (left < 0 or top < 0 or right > base.width or bottom > base.height
            or right <= left or bottom <= top):
        raise VisualAssetError("photo_box 超出场景画布或尺寸无效")

    animated = photo_motion_frame(
        photo, (right - left, bottom - top), photo_progress, motion=motion)
    result = base.copy()
    paste_photo_panel(result, animated, photo_box, radius=radius)
    if border_width:
        draw = ImageDraw.Draw(result)
        inset = border_width // 2
        draw.rounded_rectangle(
            (left + inset, top + inset, right - 1 - inset, bottom - 1 - inset),
            radius=max(0, radius - inset), outline=border_color,
            width=border_width)
    return result


class PhotoCompositeScene:
    """render_video 可直接消费的 Scene 适配器。

    frame(progress) 的 progress 与既有 render_video 契约一致，范围 0~1；
    原始 Scene 仍负责数据动画，真实照片按相同进度执行 Ken Burns 运镜。
    """
    def __init__(self, scene, photo, photo_box, *, motion="push_in",
                 radius=28, border_color=(230, 238, 248), border_width=4):
        if not callable(getattr(scene, "frame", None)):
            raise VisualAssetError("scene 必须提供 frame(progress)")
        if not isinstance(photo, Image.Image):
            raise VisualAssetError("photo 必须是已解码的 PIL Image")
        self.scene = scene
        self.photo = photo.copy()
        self.photo_box = photo_box
        self.motion = motion
        self.radius = radius
        self.border_color = border_color
        self.border_width = border_width

    def frame(self, progress):
        if isinstance(progress, bool) or not isinstance(progress, (int, float)):
            raise VisualAssetError("progress 必须是 0~1 数值")
        if not 0.0 <= float(progress) <= 1.0:
            raise VisualAssetError("progress 必须在 0~1")
        return compose_scene_with_photo(
            self.scene, self.photo, progress, self.photo_box,
            photo_progress=float(progress), motion=self.motion,
            radius=self.radius, border_color=self.border_color,
            border_width=self.border_width)


__all__ = ["compose_scene_with_photo", "PhotoCompositeScene"]
