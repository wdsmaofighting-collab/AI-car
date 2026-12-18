# -*- coding: utf-8 -*-
"""把已审核的本机视觉素材计划安全解析为可供渲染器使用的媒体。

只接受 build_visual_plan 产生的契约；不信任计划中携带的 path，
而是按 asset_id 重新读取当前 manifest，并复核车型/年款/配置/角色。
"""
from __future__ import annotations

import os
from typing import Any, Dict, Mapping, Tuple

from PIL import Image, ImageOps, UnidentifiedImageError

from core.editorial.visual_assets import (
    VisualAsset,
    VisualAssetError,
    load_manifest,
)


PLAN_SCHEMA_VERSION = 1
DEFAULT_MAX_IMAGE_PIXELS = 40_000_000


def resolve_plan_assets(
    manifest_path: str,
    plan: Mapping[str, Any],
) -> Dict[str, VisualAsset]:
    """用当前 manifest 重新解析 plan 中的素材 ID，拒绝过期或被篡改的计划。"""
    if not isinstance(plan, Mapping):
        raise VisualAssetError("visual plan 必须是对象")
    if type(plan.get("schema_version")) is not int or plan.get(
            "schema_version") != PLAN_SCHEMA_VERSION:
        raise VisualAssetError("visual plan schema_version 不支持")
    if plan.get("asset_root_ref") != "manifest.asset_root":
        raise VisualAssetError("visual plan 缺少合法 asset_root_ref")
    if plan.get("asset_path_base") != "manifest_asset_root":
        raise VisualAssetError("visual plan 缺少合法 asset_path_base")
    if plan.get("ready") is not True:
        raise VisualAssetError("visual plan 未就绪，禁止解析渲染素材")
    subjects = plan.get("subjects")
    if (not isinstance(subjects, list) or not subjects
            or plan.get("subject_count") != len(subjects)):
        raise VisualAssetError("visual plan subjects 必须是非空数组且数量一致")

    asset_root, current_assets = load_manifest(manifest_path)
    by_id = {asset.asset_id: asset for asset in current_assets}
    resolved: Dict[str, VisualAsset] = {}
    seen_subjects = set()
    for index, subject in enumerate(subjects):
        where = "visual plan subjects[%d]" % index
        if not isinstance(subject, Mapping):
            raise VisualAssetError("%s 必须是对象" % where)
        subject_id = subject.get("subject_id")
        if not isinstance(subject_id, str) or not subject_id.strip():
            raise VisualAssetError("%s 缺少 subject_id" % where)
        if subject_id in seen_subjects:
            raise VisualAssetError("visual plan 主体 ID 重复：%s" % subject_id)
        seen_subjects.add(subject_id)
        identity = tuple(subject.get(key) for key in ("car", "year", "trim"))
        if not all(isinstance(value, str) and value.strip() for value in identity):
            raise VisualAssetError("%s 缺少车型/年款/配置身份" % where)
        roles = subject.get("required_roles")
        assets = subject.get("assets")
        missing = subject.get("missing_roles")
        if (not isinstance(roles, list) or not roles
                or not isinstance(assets, Mapping)
                or not isinstance(missing, list) or missing
                or subject.get("ready") is not True):
            raise VisualAssetError("%s 素材不完整或未就绪" % where)
        if set(assets) != set(roles):
            raise VisualAssetError("%s 素材角色与需求不一致" % where)
        for role in roles:
            entry = assets.get(role)
            if not isinstance(entry, Mapping):
                raise VisualAssetError("%s 的 %s 素材描述无效" % (where, role))
            asset_id = entry.get("asset_id")
            asset = by_id.get(asset_id) if isinstance(asset_id, str) else None
            if asset is None:
                raise VisualAssetError("%s 引用了不存在的素材 ID" % where)
            if (asset.car, asset.year, asset.trim, asset.role) != (
                    identity[0], identity[1], identity[2], role):
                raise VisualAssetError(
                    "%s 素材身份与当前 manifest 不一致：%s" % (where, asset_id))
            if entry.get("media_type") != asset.media_type:
                raise VisualAssetError("%s 素材媒体类型已变化：%s" % (where, asset_id))
            if (entry.get("sha256") != asset.sha256
                    or entry.get("source") != asset.source
                    or entry.get("rights") != asset.rights):
                raise VisualAssetError("%s 素材证据元数据已变化：%s" % (where, asset_id))
            if entry.get("path") != os.path.relpath(
                    asset.path, asset_root).replace(os.sep, "/"):
                raise VisualAssetError("%s 素材相对路径已变化：%s" % (where, asset_id))
            if asset_id in resolved:
                raise VisualAssetError("同一素材 ID 被重复绑定：%s" % asset_id)
            resolved[asset_id] = asset
    return resolved


def open_image_asset(
    asset: VisualAsset,
    *,
    max_pixels: int = DEFAULT_MAX_IMAGE_PIXELS,
) -> Image.Image:
    """解码并规范化一张图片；不接受视频、损坏图片或超大图像。"""
    if not isinstance(asset, VisualAsset):
        raise VisualAssetError("asset 必须是已解析的 VisualAsset")
    if asset.media_type != "image":
        raise VisualAssetError("当前渲染入口只支持 image 素材：%s" % asset.asset_id)
    if type(max_pixels) is not int or max_pixels <= 0:
        raise VisualAssetError("max_pixels 必须是正整数")
    try:
        with Image.open(asset.path) as source:
            if source.width <= 0 or source.height <= 0:
                raise VisualAssetError("图片尺寸无效：%s" % asset.asset_id)
            if source.width * source.height > max_pixels:
                raise VisualAssetError("图片像素超过安全上限：%s" % asset.asset_id)
            source.load()
            normalized = ImageOps.exif_transpose(source).convert("RGB")
            return normalized.copy()
    except VisualAssetError:
        raise
    except (OSError, ValueError, UnidentifiedImageError) as exc:
        raise VisualAssetError(
            "图片无法解码：%s（%s）" % (asset.asset_id, type(exc).__name__)) from exc


def paste_photo_panel(
    canvas: Image.Image,
    photo: Image.Image,
    box: Tuple[int, int, int, int],
    *,
    radius: int = 28,
) -> Image.Image:
    """将实车照片 cover 裁切后以圆角蒙版合成到画布；原画布原位更新。"""
    if not isinstance(canvas, Image.Image) or not isinstance(photo, Image.Image):
        raise VisualAssetError("canvas 和 photo 必须是 PIL Image")
    if (not isinstance(box, tuple) or len(box) != 4
            or any(type(value) is not int for value in box)):
        raise VisualAssetError("box 必须是整数 (left, top, right, bottom)")
    left, top, right, bottom = box
    width, height = right - left, bottom - top
    if left < 0 or top < 0 or width <= 0 or height <= 0:
        raise VisualAssetError("photo panel 区域无效")
    if right > canvas.width or bottom > canvas.height:
        raise VisualAssetError("photo panel 超出画布边界")
    if type(radius) is not int or radius < 0:
        raise VisualAssetError("radius 必须是非负整数")
    fitted = cover_crop(photo, (width, height))
    mask = Image.new("L", (width, height), 0)
    from PIL import ImageDraw
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, width - 1, height - 1),
        radius=min(radius, width // 2, height // 2), fill=255)
    base = canvas.convert("RGBA")
    base.paste(fitted.convert("RGBA"), (left, top), mask)
    canvas.paste(base.convert(canvas.mode), (0, 0))
    return canvas


def cover_crop(image: Image.Image, size: Tuple[int, int]) -> Image.Image:
    """按 cover 规则缩放并居中裁切，返回指定尺寸的 RGB 图像。"""
    if not isinstance(image, Image.Image):
        raise VisualAssetError("image 必须是 PIL Image")
    if (not isinstance(size, tuple) or len(size) != 2
            or any(type(value) is not int or value <= 0 for value in size)):
        raise VisualAssetError("size 必须是正整数宽高元组")
    source = image.convert("RGB")
    target_w, target_h = size
    scale = max(target_w / float(source.width), target_h / float(source.height))
    resized = source.resize((
        max(target_w, int(round(source.width * scale))),
        max(target_h, int(round(source.height * scale))),
    ), getattr(Image, "Resampling", Image).LANCZOS)
    left = (resized.width - target_w) // 2
    top = (resized.height - target_h) // 2
    return resized.crop((left, top, left + target_w, top + target_h))


__all__ = ["resolve_plan_assets", "open_image_asset", "cover_crop",
           "paste_photo_panel", "DEFAULT_MAX_IMAGE_PIXELS"]
