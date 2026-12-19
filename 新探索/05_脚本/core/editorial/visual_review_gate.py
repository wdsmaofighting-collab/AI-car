# -*- coding: utf-8 -*-
"""人工素材身份/权利复核收据的只读验证门。"""
from __future__ import annotations
import hashlib
import json
from datetime import datetime
from typing import Any, Dict, Mapping
from core.editorial.visual_assets import VisualAssetError, load_manifest
from core.editorial.visual_intake import audit_visual_manifest
from core.editorial.visual_plan import build_visual_plan
from core.editorial.visual_storyboard import build_visual_storyboard

REVIEW_SCHEMA_VERSION = 1
REQUIRED_USE = "pre_render_validation"

def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("JSON 对象包含重复键")
        result[key] = value
    return result

def _read_json(path: str) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8-sig") as stream:
        value = json.load(stream, object_pairs_hook=_unique_object)
    if not isinstance(value, dict):
        raise ValueError("根对象必须是 JSON object")
    return value

def _sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def _valid_uses(value) -> bool:
    # Least privilege: this task accepts exactly one scope, not a superset.
    return value == [REQUIRED_USE]

def _reviewed_timestamp(value) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return parsed.tzinfo is not None and parsed.utcoffset() is not None

def validate_visual_review(manifest_path: str, review_path: str, subjects, shots) -> Dict[str, Any]:
    """验证人工复核收据与当前素材/分镜绑定；只读且不渲染。

    收据是人工声明，不是数字签名，也不证明声明真实或许可有效。
    """
    issues = []
    request_sha = None
    try:
        subject_rows = list(subjects)
        shot_rows = list(shots)
        request_bytes = json.dumps(
            {"subjects": subject_rows, "shots": shot_rows},
            ensure_ascii=False, sort_keys=True, separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
        request_sha = hashlib.sha256(request_bytes).hexdigest()
        with open(manifest_path, "rb") as stream:
            manifest_sha = hashlib.sha256(stream.read()).hexdigest()
        technical = audit_visual_manifest(manifest_path)
        if technical.get("technical_ready") is not True:
            issues.append("manifest_technical_preflight_failed")
        _, assets = load_manifest(manifest_path)
        if any(not asset.sha256 for asset in assets):
            issues.append("manifest_asset_sha256_required")
        plan = build_visual_plan(manifest_path, subject_rows)
        if plan.get("ready") is not True:
            issues.append("visual_plan_not_ready")
        storyboard = build_visual_storyboard(plan, shot_rows) if plan.get("ready") else None
        if storyboard is None:
            issues.append("storyboard_not_ready")
    except (VisualAssetError, OSError, ValueError, TypeError):
        technical = None
        manifest_sha = None
        assets = []
        plan = None
        storyboard = None
        issues.append("manifest_or_storyboard_invalid")

    try:
        review = _read_json(review_path)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError):
        review = None
        issues.append("review_receipt_unreadable")

    if review is not None:
        if type(review.get("schema_version")) is not int or review.get("schema_version") != REVIEW_SCHEMA_VERSION:
            issues.append("review_schema_unsupported")
        if review.get("review_status") != "approved":
            issues.append("review_not_approved")
        if not isinstance(review.get("reviewer"), str) or not review.get("reviewer", "").strip():
            issues.append("reviewer_missing")
        if not _reviewed_timestamp(review.get("reviewed_at")):
            issues.append("reviewed_at_timezone_required")
        if not _valid_uses(review.get("permitted_uses")):
            issues.append("pre_render_validation_scope_missing")
        if manifest_sha is not None and review.get("manifest_sha256") != manifest_sha:
            issues.append("manifest_fingerprint_mismatch")
        if request_sha is not None and review.get("request_sha256") != request_sha:
            issues.append("storyboard_request_fingerprint_mismatch")

        rows = review.get("assets")
        if not isinstance(rows, list):
            issues.append("review_assets_invalid")
            rows = []
        by_id = {}
        for row in rows:
            if not isinstance(row, Mapping):
                issues.append("review_asset_entry_invalid")
                continue
            asset_id = row.get("asset_id")
            if not isinstance(asset_id, str) or not asset_id.strip():
                issues.append("review_asset_id_missing")
                continue
            if asset_id in by_id:
                issues.append("review_asset_id_duplicate")
                continue
            by_id[asset_id] = row

        expected = {asset.asset_id: asset for asset in assets}
        if set(by_id) != set(expected):
            issues.append("review_asset_set_mismatch")
        for asset_id, asset in expected.items():
            row = by_id.get(asset_id)
            if row is None:
                continue
            if row.get("sha256") != asset.sha256:
                issues.append("review_asset_sha256_mismatch")
            identity = (row.get("car"), row.get("year"), row.get("trim"), row.get("role"))
            expected_identity = (asset.car, asset.year, asset.trim, asset.role)
            if identity != expected_identity:
                issues.append("review_asset_identity_mismatch")
            if row.get("identity_confirmed") is not True:
                issues.append("vehicle_identity_not_confirmed")
            if row.get("rights_confirmed") is not True:
                issues.append("rights_not_confirmed")
            if not _valid_uses(row.get("permitted_uses")):
                issues.append("asset_pre_render_validation_scope_missing")

    # Recheck inputs at the end to detect concurrent edits during validation.
    if manifest_sha is not None:
        try:
            with open(manifest_path, "rb") as stream:
                final_manifest_sha = hashlib.sha256(stream.read()).hexdigest()
            if final_manifest_sha != manifest_sha:
                issues.append("manifest_changed_during_review")
        except OSError:
            issues.append("manifest_unreadable_after_review")
    for asset in assets:
        if asset.sha256:
            try:
                if _sha256_file(asset.path) != asset.sha256:
                    issues.append("asset_changed_during_review")
            except OSError:
                issues.append("asset_unreadable_after_review")

    issues = list(dict.fromkeys(issues))
    return {
        "schema_version": REVIEW_SCHEMA_VERSION,
        "ready": not issues,
        "requested_use": REQUIRED_USE,
        "manifest_sha256": manifest_sha,
        "request_sha256": request_sha,
        "asset_count": len(assets),
        "subject_count": plan.get("subject_count", 0) if plan else 0,
        "shot_count": storyboard.get("shot_count", 0) if storyboard else 0,
        "human_attestation_required": True,
        "legal_authorization_verified": False,
        "rendered": False,
        "files_modified": False,
        "issues": issues,
        "assets": [{"asset_id": asset.asset_id, "sha256_present": bool(asset.sha256)} for asset in assets],
    }

__all__ = ["validate_visual_review", "REQUIRED_USE", "REVIEW_SCHEMA_VERSION"]
