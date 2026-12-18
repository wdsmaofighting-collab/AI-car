# -*- coding: utf-8 -*-
"""把素材规划、照片解码和分镜时间线串成单一渲染前工作流。"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping, Sequence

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


__all__ = ["build_visual_package", "render_photo_shot_frame"]
