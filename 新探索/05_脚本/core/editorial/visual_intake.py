# -*- coding: utf-8 -*-
"""只读审计本机车型视觉素材清单；不复制素材、不生成预览、不渲染视频。"""
from __future__ import annotations

import hashlib
from typing import Any, Dict

from core.editorial.visual_assets import VisualAssetError, load_manifest
from core.editorial.visual_media import (
    DEFAULT_MAX_IMAGE_PIXELS,
    open_image_asset,
)


def _sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def audit_visual_manifest(
    manifest_path: str,
    *,
    max_image_pixels: int = DEFAULT_MAX_IMAGE_PIXELS,
) -> Dict[str, Any]:
    """返回不含本机绝对路径和授权正文的技术预检报告。

    technical_ready 只表示当前静态图片管线的文件/清单检查通过；
    human_rights_review_required 始终为 True，必须由人审核来源与许可。
    """
    if type(max_image_pixels) is not int or max_image_pixels <= 0:
        raise VisualAssetError("max_image_pixels 必须是正整数")

    asset_root, assets = load_manifest(manifest_path)
    records = []
    all_ready = bool(assets)

    for asset in assets:
        relative_path = __import__("os").path.relpath(
            asset.path, asset_root).replace(__import__("os").sep, "/")
        actual_sha = _sha256_file(asset.path)
        issues = []
        dimensions = None

        if asset.sha256 is None:
            issues.append("sha256_missing")
        elif actual_sha.lower() != asset.sha256.lower():
            # load_manifest normally catches this; keep the audit boundary explicit.
            issues.append("sha256_mismatch")

        if asset.media_type != "image":
            issues.append("unsupported_media_type")
        else:
            try:
                image = open_image_asset(asset, max_pixels=max_image_pixels)
                dimensions = {"width": image.width, "height": image.height}
            except VisualAssetError:
                issues.append("image_decode_failed")

        if asset.rights != "public_domain" and not asset.rights_evidence:
            issues.append("rights_evidence_missing")

        ready = not issues
        all_ready = all_ready and ready
        records.append({
            "asset_id": asset.asset_id,
            "car": asset.car,
            "year": asset.year,
            "trim": asset.trim,
            "role": asset.role,
            "media_type": asset.media_type,
            "path": relative_path,
            "manifest_sha256_present": asset.sha256 is not None,
            "computed_sha256": actual_sha,
            "dimensions": dimensions,
            "rights_status": asset.rights,
            "rights_evidence_present": bool(asset.rights_evidence),
            "technical_ready": ready,
            "issues": issues,
        })

    return {
        "schema_version": 1,
        "asset_count": len(records),
        "technical_ready": all_ready,
        "human_rights_review_required": True,
        "rendered": False,
        "files_modified": False,
        "assets": records,
    }


__all__ = ["audit_visual_manifest"]
