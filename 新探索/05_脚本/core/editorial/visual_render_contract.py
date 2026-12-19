# -*- coding: utf-8 -*-
"""只读视频输出契约预检；不创建媒体、不调用 FFmpeg。"""
from __future__ import annotations
from collections.abc import Mapping
from typing import Any, Dict

_ALLOWED_FPS = {(24, 1), (25, 1), (30, 1), (50, 1), (60, 1)}
_ALLOWED_CODECS = {"h264", "hevc"}
_ALLOWED_AUDIO_RATES = {44100, 48000}
_REQUIRED_PROFILE_KEYS = {
    "schema_version", "width", "height", "fps_num", "fps_den",
    "audio_sample_rate", "video_codec", "pixel_format",
    "max_duration_ms", "safe_area",
}


def validate_render_contract(review_report: Mapping[str, Any],
                             storyboard: Mapping[str, Any],
                             profile: Mapping[str, Any]) -> Dict[str, Any]:
    """校验审核结果、分镜时长和输出规格是否兼容；不授权渲染。"""
    issues = []
    if not isinstance(review_report, Mapping) or review_report.get("ready") is not True:
        issues.append("human_review_gate_not_ready")
    if isinstance(review_report, Mapping):
        if review_report.get("legal_authorization_verified") is not False:
            issues.append("legal_authorization_flag_must_remain_false")
        if review_report.get("rendered") is not False:
            issues.append("review_report_rendered_flag_invalid")
        if review_report.get("files_modified") is not False:
            issues.append("review_report_files_modified_flag_invalid")

    if not isinstance(storyboard, Mapping):
        issues.append("storyboard_invalid")
        duration_ms = None
    else:
        duration_ms = storyboard.get("duration_ms")
        if type(duration_ms) is not int or duration_ms <= 0:
            issues.append("storyboard_duration_invalid")
            duration_ms = None
        if not isinstance(storyboard.get("shots"), list) or not storyboard["shots"]:
            issues.append("storyboard_shots_invalid")

    if not isinstance(profile, Mapping):
        profile = {}
        issues.append("render_profile_invalid")
    if _REQUIRED_PROFILE_KEYS.difference(profile.keys()):
        issues.append("render_profile_fields_missing")

    width, height = profile.get("width"), profile.get("height")
    if type(width) is not int or type(height) is not int or min(width, height) <= 0:
        issues.append("render_dimensions_invalid")
        width = height = None
    elif width % 2 or height % 2:
        issues.append("render_dimensions_must_be_even")
    elif (width, height) not in {(1080, 1920), (1920, 1080), (720, 1280), (1280, 720)}:
        issues.append("render_dimensions_unsupported")

    fps = (profile.get("fps_num"), profile.get("fps_den"))
    if any(type(v) is not int or v <= 0 for v in fps) or fps not in _ALLOWED_FPS:
        issues.append("render_fps_unsupported")
    if type(profile.get("schema_version")) is not int or profile.get("schema_version") != 1:
        issues.append("render_profile_schema_unsupported")
    if profile.get("audio_sample_rate") not in _ALLOWED_AUDIO_RATES:
        issues.append("audio_sample_rate_unsupported")
    if profile.get("video_codec") not in _ALLOWED_CODECS:
        issues.append("video_codec_unsupported")
    if profile.get("pixel_format") != "yuv420p":
        issues.append("pixel_format_unsupported")

    max_duration = profile.get("max_duration_ms")
    if type(max_duration) is not int or not 1000 <= max_duration <= 600000:
        issues.append("max_duration_ms_invalid")
    elif duration_ms is not None and duration_ms > max_duration:
        issues.append("storyboard_exceeds_max_duration")

    safe = profile.get("safe_area")
    if not isinstance(safe, Mapping):
        issues.append("safe_area_invalid")
    else:
        values = [safe.get(k) for k in ("top", "bottom", "left", "right")]
        if any(type(v) is not int or not 0 <= v <= 40 for v in values):
            issues.append("safe_area_values_invalid")
        elif safe["top"] + safe["bottom"] >= 80 or safe["left"] + safe["right"] >= 80:
            issues.append("safe_area_usable_region_empty")

    issues = list(dict.fromkeys(issues))
    return {
        "schema_version": 1, "ready": not issues, "duration_ms": duration_ms,
        "width": width, "height": height, "fps_num": profile.get("fps_num"),
        "fps_den": profile.get("fps_den"), "video_codec": profile.get("video_codec"),
        "audio_sample_rate": profile.get("audio_sample_rate"),
        "safe_area": dict(safe) if isinstance(safe, Mapping) else None,
        "render_authorized": False, "legal_authorization_verified": False,
        "rendered": False, "files_modified": False, "issues": issues,
    }


__all__ = ["validate_render_contract"]
