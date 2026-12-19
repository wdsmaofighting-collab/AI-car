# -*- coding: utf-8 -*-
"""把素材规划、照片解码和分镜时间线串成单一渲染前工作流。"""
from __future__ import annotations

import math
from typing import Any, Callable, Dict, Iterable, Mapping, Sequence

from PIL import Image

from core.editorial.visual_assets import VisualAssetError
from core.editorial.visual_plan import build_visual_plan
from core.editorial.visual_media import (
    open_image_asset,
    photo_motion_frame,
    resolve_plan_assets,
)
from core.editorial.visual_storyboard import build_visual_storyboard


def build_visual_package(
    manifest_path: str,
    subjects: Iterable[Mapping[str, Any]],
    shots: Sequence[Mapping[str, Any]],
) -> Dict[str, Any]:
    """构建渲染前 package；任何素材/分镜/图片错误均 fail closed。

    返回 plan、storyboard、以及按 asset_id 索引的已解码 RGB 图片。
    不写文件、不启动渲染、不下载素材，也不返回本机绝对路径。
    """
    plan = build_visual_plan(manifest_path, subjects)
    if plan.get("ready") is not True:
        missing = [
            "%s:%s" % (subject.get("subject_id", "?"), ",".join(subject.get("missing_roles", [])))
            for subject in plan.get("subjects", [])
            if subject.get("ready") is not True
        ]
        raise VisualAssetError("素材计划未就绪：" + "; ".join(missing))

    storyboard = build_visual_storyboard(plan, shots)
    resolved = resolve_plan_assets(manifest_path, plan)
    image_ids = []
    for shot in storyboard["shots"]:
        if shot["visual_mode"] == "photo" and shot["asset_id"] not in image_ids:
            image_ids.append(shot["asset_id"])

    images = {}
    for asset_id in image_ids:
        asset = resolved.get(asset_id)
        if asset is None:
            raise VisualAssetError("分镜引用了未解析的素材 ID：%s" % asset_id)
        images[asset_id] = open_image_asset(asset)

    return {
        "schema_version": 1,
        "ready": True,
        "plan": plan,
        "storyboard": storyboard,
        "images": images,
    }


def render_storyboard_frame(
    package: Mapping[str, Any],
    time_ms: int,
    size: tuple,
    *,
    graphic_renderer: Callable[[Mapping[str, Any], float, tuple], Image.Image] = None,
):
    """按时间线定位当前镜头并渲染；图形镜头交由现有场景渲染器回调。

    time_ms 使用从 0 开始的整数毫秒；镜头区间为 [start_ms, end_ms)。
    不静默跳过缺失的图形渲染器，也不允许回调返回错误尺寸/类型。
    """
    if not isinstance(package, Mapping) or package.get("ready") is not True:
        raise VisualAssetError("visual package 未就绪")
    if type(time_ms) is not int or time_ms < 0:
        raise VisualAssetError("time_ms 必须是非负整数")
    storyboard = package.get("storyboard")
    shots = storyboard.get("shots") if isinstance(storyboard, Mapping) else None
    if not isinstance(shots, list):
        raise VisualAssetError("visual package shots 无效")
    duration = storyboard.get("duration_ms")
    if type(duration) is not int or time_ms >= duration:
        raise VisualAssetError("time_ms 超出分镜时间线范围")
    matches = [shot for shot in shots if isinstance(shot, Mapping)
               and shot.get("start_ms", -1) <= time_ms < shot.get("end_ms", -1)]
    if len(matches) != 1:
        raise VisualAssetError("时间线未能唯一定位当前镜头")
    shot = matches[0]
    progress = (time_ms - shot["start_ms"]) / float(shot["duration_ms"])
    if shot.get("visual_mode") == "photo":
        return render_photo_shot_frame(package, shot["shot_id"], progress, size)
    if shot.get("visual_mode") != "graphic":
        raise VisualAssetError("当前镜头 visual_mode 无效")
    if not callable(graphic_renderer):
        raise VisualAssetError("graphic 镜头必须提供 graphic_renderer")
    frame = graphic_renderer(shot, progress, size)
    if not isinstance(frame, Image.Image) or frame.size != size:
        raise VisualAssetError("graphic_renderer 必须返回指定尺寸的 PIL Image")
    return frame.convert("RGB")


def render_photo_shot_frame(
    package: Mapping[str, Any],
    shot_id: str,
    progress: float,
    size: tuple,
):
    """按分镜 motion preset 生成照片镜头指定进度的 RGB 帧。"""
    if not isinstance(package, Mapping) or package.get("ready") is not True:
        raise VisualAssetError("visual package 未就绪")
    storyboard = package.get("storyboard")
    images = package.get("images")
    if not isinstance(storyboard, Mapping) or not isinstance(images, Mapping):
        raise VisualAssetError("visual package 缺少 storyboard/images")
    shots = storyboard.get("shots")
    if not isinstance(shots, list):
        raise VisualAssetError("visual package shots 无效")
    matches = [shot for shot in shots if isinstance(shot, Mapping)
               and shot.get("shot_id") == shot_id]
    if len(matches) != 1:
        raise VisualAssetError("找不到唯一镜头：%s" % shot_id)
    shot = matches[0]
    if shot.get("visual_mode") != "photo":
        raise VisualAssetError("指定镜头不是 photo 镜头：%s" % shot_id)
    asset_id = shot.get("asset_id")
    image = images.get(asset_id)
    if not isinstance(image, Image.Image):
        raise VisualAssetError("镜头照片未在 package 中解码：%s" % shot_id)
    return photo_motion_frame(
        image, size, progress, motion=shot.get("motion", "push_in"))


class EditorialStoryboardScene:
    """适配既有 render_video(scene, ...) 的整条分镜 Scene。

    render_video 将 0~1 归一化进度传给 frame(progress)。本适配器按 storyboard
    总时长映射到唯一镜头，不改变 FFmpeg 管线、输出路径或原子防覆盖逻辑。
    graphic 镜头的绘制仍必须由调用方提供 graphic_renderer。
    """
    def __init__(self, package, size, *, graphic_renderer=None):
        if not isinstance(package, Mapping) or package.get("ready") is not True:
            raise VisualAssetError("visual package 未就绪")
        if (not isinstance(size, tuple) or len(size) != 2
                or any(type(v) is not int or v <= 0 for v in size)):
            raise VisualAssetError("size 必须是正整数宽高元组")
        storyboard = package.get("storyboard")
        images = package.get("images")
        if not isinstance(storyboard, Mapping) or not isinstance(images, Mapping):
            raise VisualAssetError("visual package 缺少 storyboard/images")
        duration = storyboard.get("duration_ms")
        shots = storyboard.get("shots")
        if type(duration) is not int or duration <= 0 or not isinstance(shots, list) or not shots:
            raise VisualAssetError("storyboard 时间线无效")
        cursor = 0
        seen_ids = set()
        has_graphics = False
        for index, shot in enumerate(shots):
            where = "storyboard.shots[%d]" % index
            if not isinstance(shot, Mapping):
                raise VisualAssetError("%s 必须是对象" % where)
            shot_id = shot.get("shot_id")
            if not isinstance(shot_id, str) or not shot_id.strip() or shot_id in seen_ids:
                raise VisualAssetError("%s shot_id 缺失或重复" % where)
            seen_ids.add(shot_id)
            start = shot.get("start_ms")
            shot_duration = shot.get("duration_ms")
            end = shot.get("end_ms")
            if (type(start) is not int or type(shot_duration) is not int
                    or type(end) is not int or shot_duration <= 0
                    or start != cursor or end != start + shot_duration):
                raise VisualAssetError("%s 时间线不连续或边界无效" % where)
            mode = shot.get("visual_mode")
            if mode == "photo":
                asset_id = shot.get("asset_id")
                image = images.get(asset_id) if isinstance(asset_id, str) else None
                if not isinstance(image, Image.Image):
                    raise VisualAssetError("%s 照片素材未解码" % where)
            elif mode == "graphic":
                has_graphics = True
            else:
                raise VisualAssetError("%s visual_mode 无效" % where)
            cursor = end
        if cursor != duration:
            raise VisualAssetError("storyboard duration_ms 与镜头总时长不一致")
        if has_graphics and not callable(graphic_renderer):
            raise VisualAssetError("存在 graphic 镜头，必须提供 graphic_renderer")
        self.package = package
        self.size = size
        self.duration_ms = duration
        self.graphic_renderer = graphic_renderer

    def frame(self, progress):
        if isinstance(progress, bool) or not isinstance(progress, (int, float)):
            raise VisualAssetError("progress 必须是 0~1 数值")
        try:
            progress = float(progress)
        except (OverflowError, ValueError) as exc:
            raise VisualAssetError("progress 必须是有限的 0~1 数值") from exc
        if not math.isfinite(progress) or progress < 0.0 or progress > 1.0:
            raise VisualAssetError("progress 必须是有限的 0~1 数值")
        time_ms = min(self.duration_ms - 1, int(progress * self.duration_ms))
        return render_storyboard_frame(
            self.package, time_ms, self.size,
            graphic_renderer=self.graphic_renderer)



__all__ = ["build_visual_package", "render_photo_shot_frame", "render_storyboard_frame", "EditorialStoryboardScene"]
