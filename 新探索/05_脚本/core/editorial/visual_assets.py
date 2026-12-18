# -*- coding: utf-8 -*-
"""车型视觉素材清单与严格匹配。

素材文件保存在本机素材库，不进入 Git。仓库只保存清单格式、校验规则和解析器。
任何素材只有在车型/年款/配置/用途精确匹配且权利状态可证明时才可进入正式成片。
"""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Tuple


SCHEMA_VERSION = 1
APPROVED_RIGHTS = frozenset({
    "user_owned", "licensed", "public_domain", "editorial_permission",
})
IMAGE_EXTS = frozenset({".jpg", ".jpeg", ".png", ".webp"})
VIDEO_EXTS = frozenset({".mp4", ".mov", ".m4v", ".webm"})
ROLES = frozenset({
    "exterior_front", "exterior_side", "exterior_rear", "exterior_detail",
    "interior", "feature_demo", "driving", "parking_scene", "brand_context",
})


class VisualAssetError(ValueError):
    """素材清单、路径、授权或匹配存在问题。"""


@dataclass(frozen=True)
class VisualAsset:
    asset_id: str
    car: str
    year: str
    trim: str
    role: str
    media_type: str
    path: str
    source: str
    rights: str
    rights_evidence: str
    sha256: Optional[str] = None


def _required_text(item: Dict[str, Any], key: str, where: str) -> str:
    value = item.get(key)
    if not isinstance(value, str) or not value.strip():
        raise VisualAssetError("%s 缺少必填字段 %s" % (where, key))
    return value.strip()


def _inside(root: str, candidate: str) -> bool:
    root = os.path.realpath(os.path.abspath(root))
    candidate = os.path.realpath(os.path.abspath(candidate))
    try:
        return os.path.commonpath([root, candidate]) == root
    except ValueError:
        return False


def load_manifest(manifest_path: str) -> Tuple[str, List[VisualAsset]]:
    """加载本机 JSON 清单；返回 (素材根目录, 通过结构校验的素材列表)。"""
    manifest_path = os.path.realpath(os.path.abspath(manifest_path))
    if not os.path.isfile(manifest_path):
        raise VisualAssetError("素材清单不存在：%s" % manifest_path)
    try:
        with open(manifest_path, "r", encoding="utf-8-sig") as stream:
            raw = json.load(stream)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise VisualAssetError("无法读取素材清单：%s" % exc) from exc

    if (not isinstance(raw, dict)
            or type(raw.get("schema_version")) is not int
            or raw.get("schema_version") != SCHEMA_VERSION):
        raise VisualAssetError("素材清单 schema_version 必须为 %d" % SCHEMA_VERSION)
    root_value = _required_text(raw, "asset_root", "manifest")
    root = root_value if os.path.isabs(root_value) else os.path.join(
        os.path.dirname(manifest_path), root_value)
    root = os.path.realpath(os.path.abspath(root))
    entries = raw.get("assets")
    if not isinstance(entries, list):
        raise VisualAssetError("manifest.assets 必须是数组")

    assets: List[VisualAsset] = []
    seen = set()
    for index, item in enumerate(entries):
        where = "assets[%d]" % index
        if not isinstance(item, dict):
            raise VisualAssetError("%s 必须是对象" % where)
        fields = {key: _required_text(item, key, where) for key in (
            "asset_id", "car", "year", "trim", "role", "media_type",
            "path", "source", "rights",
        )}
        evidence = item.get("rights_evidence", "")
        if not isinstance(evidence, str):
            raise VisualAssetError("%s rights_evidence 必须是字符串" % where)
        fields["rights_evidence"] = evidence.strip()
        if fields["asset_id"] in seen:
            raise VisualAssetError("素材 ID 重复：%s" % fields["asset_id"])
        seen.add(fields["asset_id"])
        if fields["role"] not in ROLES:
            raise VisualAssetError("%s role 不支持：%s" % (where, fields["role"]))
        if fields["media_type"] not in ("image", "video"):
            raise VisualAssetError("%s media_type 只能是 image/video" % where)
        ext = os.path.splitext(fields["path"])[1].lower()
        allowed = IMAGE_EXTS if fields["media_type"] == "image" else VIDEO_EXTS
        if ext not in allowed:
            raise VisualAssetError("%s 文件扩展名与 media_type 不匹配" % where)
        if fields["rights"] not in APPROVED_RIGHTS:
            raise VisualAssetError(
                "%s 权利状态未获批准：%s；不得进入正式成片" %
                (where, fields["rights"]))
        if fields["rights"] != "public_domain" and not fields["rights_evidence"]:
            raise VisualAssetError("%s 缺少授权/权属证明" % where)
        rel = fields["path"]
        if os.path.isabs(rel):
            raise VisualAssetError("%s path 必须是素材根目录下的相对路径" % where)
        full = os.path.realpath(os.path.abspath(os.path.join(root, rel)))
        if not _inside(root, full):
            raise VisualAssetError("%s path 越出素材根目录" % where)
        if not os.path.isfile(full):
            raise VisualAssetError("%s 素材文件不存在：%s" % (where, rel))
        digest = item.get("sha256")
        if digest is not None:
            if not isinstance(digest, str) or len(digest) != 64:
                raise VisualAssetError("%s sha256 格式错误" % where)
            h = hashlib.sha256()
            with open(full, "rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    h.update(chunk)
            if h.hexdigest().lower() != digest.lower():
                raise VisualAssetError("%s SHA256 不匹配：%s" % (where, rel))
        assets.append(VisualAsset(
            asset_id=fields["asset_id"], car=fields["car"], year=fields["year"],
            trim=fields["trim"], role=fields["role"], media_type=fields["media_type"],
            path=full, source=fields["source"], rights=fields["rights"],
            rights_evidence=fields["rights_evidence"], sha256=digest,
        ))
    return root, assets


def resolve_assets(
    assets: Iterable[VisualAsset], *, car: str, year: str, trim: str,
    roles: Iterable[str], media_types: Optional[Iterable[str]] = None,
) -> Dict[str, VisualAsset]:
    """按车型+年款+配置全等匹配，每个角色最多返回一条，不做跨年款/跨配置兜底。"""
    identity = (car.strip(), year.strip(), trim.strip())
    if not all(identity):
        raise VisualAssetError("车型、年款、配置必须全部明确")
    if isinstance(roles, str):
        raise VisualAssetError("roles 必须是角色列表，不能是单个字符串")
    try:
        wanted_roles = tuple(dict.fromkeys(roles))
    except TypeError as exc:
        raise VisualAssetError("roles 必须是可迭代的角色列表") from exc
    if media_types is None:
        allowed_types = {"image", "video"}
    else:
        if isinstance(media_types, str):
            raise VisualAssetError("media_types 必须是列表，不能是单个字符串")
        try:
            allowed_types = set(media_types)
        except TypeError as exc:
            raise VisualAssetError("media_types 必须是可迭代的媒体类型列表") from exc
        if not allowed_types or not allowed_types.issubset({"image", "video"}):
            raise VisualAssetError("media_types 只能包含 image/video，且不能为空")
    result: Dict[str, VisualAsset] = {}
    for role in wanted_roles:
        if role not in ROLES:
            raise VisualAssetError("请求了不支持的素材角色：%s" % role)
        hits = [
            asset for asset in assets
            if (asset.car, asset.year, asset.trim) == identity
            and asset.role == role and asset.media_type in allowed_types
        ]
        if len(hits) > 1:
            raise VisualAssetError(
                "%s %s %s 的 %s 素材有 %d 条，必须人工指定唯一素材" %
                (*identity, role, len(hits)))
        if hits:
            result[role] = hits[0]
    return result


def resolve_from_manifest(manifest_path: str, *, car: str, year: str, trim: str,
                          roles: Iterable[str]) -> Dict[str, VisualAsset]:
    """便捷入口：读取并校验清单，再执行严格匹配。"""
    _, assets = load_manifest(manifest_path)
    return resolve_assets(assets, car=car, year=year, trim=trim, roles=roles)
