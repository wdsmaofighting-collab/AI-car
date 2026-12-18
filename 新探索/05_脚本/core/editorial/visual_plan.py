# -*- coding: utf-8 -*-
"""编辑分镜与本机实车素材清单之间的安全适配层。

本模块只做渲染前素材规划，不启动渲染、不复制素材、不下载网络文件。
每个镜头主体必须显式给出车型/年款/配置；匹配失败时保留缺口，不跨配置兜底。
"""
from __future__ import annotations

import os
from typing import Any, Dict, Iterable, List

from core.editorial.visual_assets import (
    VisualAssetError,
    load_manifest,
    resolve_assets,
)


def build_visual_plan(
    manifest_path: str,
    subjects: Iterable[Dict[str, Any]],
) -> Dict[str, Any]:
    """为分镜主体解析实车素材，返回可审计的素材计划。

    subjects 每项格式：
      {"subject_id": "car-a", "car": "...", "year": "...", "trim": "...",
       "required_roles": ["exterior_front", "interior"]}

    任何一个 required_role 缺素材，计划整体 ready=False；不会静默使用其他车型图片。
    """
    if isinstance(subjects, (str, bytes)):
        raise VisualAssetError("subjects 必须是主体对象列表")
    try:
        subject_rows = list(subjects)
    except TypeError as exc:
        raise VisualAssetError("subjects 必须是可迭代的主体对象列表") from exc
    if not subject_rows:
        raise VisualAssetError("subjects 不能为空")

    asset_root, assets = load_manifest(manifest_path)
    seen_ids = set()
    planned: List[Dict[str, Any]] = []
    for index, subject in enumerate(subject_rows):
        where = "subjects[%d]" % index
        if not isinstance(subject, dict):
            raise VisualAssetError("%s 必须是对象" % where)
        subject_id = subject.get("subject_id")
        if not isinstance(subject_id, str) or not subject_id.strip():
            raise VisualAssetError("%s 缺少 subject_id" % where)
        subject_id = subject_id.strip()
        if subject_id in seen_ids:
            raise VisualAssetError("分镜主体 ID 重复：%s" % subject_id)
        seen_ids.add(subject_id)

        identity = {}
        for key in ("car", "year", "trim"):
            value = subject.get(key)
            if not isinstance(value, str) or not value.strip():
                raise VisualAssetError("%s 缺少明确的 %s" % (where, key))
            identity[key] = value.strip()

        roles = subject.get("required_roles")
        if isinstance(roles, (str, bytes)) or not isinstance(roles, (list, tuple)):
            raise VisualAssetError("%s required_roles 必须是数组" % where)
        if not roles:
            raise VisualAssetError("%s required_roles 不能为空" % where)
        if any(not isinstance(role, str) or not role.strip() for role in roles):
            raise VisualAssetError("%s required_roles 必须全部为非空字符串" % where)
        if len(set(roles)) != len(roles):
            raise VisualAssetError("%s required_roles 不允许重复" % where)
        roles = [role.strip() for role in roles]

        matches = resolve_assets(
            assets,
            car=identity["car"],
            year=identity["year"],
            trim=identity["trim"],
            roles=roles,
            media_types=("image", "video"),
        )
        missing = [role for role in roles if role not in matches]
        planned.append({
            "subject_id": subject_id,
            **identity,
            "required_roles": list(roles),
            "assets": {
                role: {
                    "asset_id": asset.asset_id,
                    "media_type": asset.media_type,
                    "path": os.path.relpath(asset.path, asset_root).replace(os.sep, "/"),
                    "sha256": asset.sha256,
                    "source": asset.source,
                    "rights": asset.rights,
                }
                for role, asset in matches.items()
            },
            "missing_roles": missing,
            "ready": not missing,
        })

    return {
        "schema_version": 1,
        "asset_root_ref": "manifest.asset_root",
        "asset_path_base": "manifest_asset_root",
        "ready": all(item["ready"] for item in planned),
        "subject_count": len(planned),
        "subjects": planned,
    }
