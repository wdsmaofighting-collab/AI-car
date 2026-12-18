# -*- coding: utf-8 -*-
"""把素材规划、照片解码和分镜时间线串成单一渲染前工作流。"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping, Sequence

from core.editorial.visual_assets import VisualAssetError
from core.editorial.visual_plan import build_visual_plan
from core.editorial.visual_media import (
    open_image_asset,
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


__all__ = ["build_visual_package"]
