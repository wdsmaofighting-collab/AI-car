# -*- coding: utf-8 -*-
"""将编辑镜头声明编译为可审计、连续的照片优先时间线。"""
from __future__ import annotations

from typing import Any, Dict, Mapping, Sequence

from core.editorial.visual_assets import VisualAssetError


def build_visual_storyboard(
    visual_plan: Mapping[str, Any],
    shots: Sequence[Mapping[str, Any]],
) -> Dict[str, Any]:
    """校验镜头顺序与照片绑定；输出不含本机路径的确定性时间线。

    shot:
      {"shot_id": "...", "start_ms": 0, "duration_ms": 2500,
       "visual_mode": "photo"|"graphic", "subject_id": "...",
       "role": "exterior_front", "title": "...", "caption": "..."}
    graphic 镜头不绑定实车素材；photo 镜头必须绑定 plan 中已就绪主体的精确角色。
    时间线从 0 开始且连续，不接受重叠、空档或重复 shot_id。
    """
    if not isinstance(visual_plan, Mapping):
        raise VisualAssetError("visual_plan 必须是对象")
    if visual_plan.get("ready") is not True:
        raise VisualAssetError("visual_plan 未就绪")
    subjects = visual_plan.get("subjects")
    if not isinstance(subjects, list) or not subjects:
        raise VisualAssetError("visual_plan subjects 必须是非空数组")

    subject_map = {}
    for index, subject in enumerate(subjects):
        if not isinstance(subject, Mapping):
            raise VisualAssetError("visual_plan subjects[%d] 必须是对象" % index)
        subject_id = subject.get("subject_id")
        if not isinstance(subject_id, str) or not subject_id.strip():
            raise VisualAssetError("visual_plan 主体缺少 subject_id")
        if subject_id in subject_map:
            raise VisualAssetError("visual_plan 主体 ID 重复：%s" % subject_id)
        if subject.get("ready") is not True:
            raise VisualAssetError("主体素材未就绪：%s" % subject_id)
        subject_map[subject_id] = subject

    if isinstance(shots, (str, bytes)) or not isinstance(shots, (list, tuple)):
        raise VisualAssetError("shots 必须是镜头对象数组")
    if not shots:
        raise VisualAssetError("shots 不能为空")

    cursor = 0
    seen = set()
    timeline = []
    for index, shot in enumerate(shots):
        where = "shots[%d]" % index
        if not isinstance(shot, Mapping):
            raise VisualAssetError("%s 必须是对象" % where)
        shot_id = shot.get("shot_id")
        if not isinstance(shot_id, str) or not shot_id.strip():
            raise VisualAssetError("%s 缺少 shot_id" % where)
        if shot_id in seen:
            raise VisualAssetError("镜头 ID 重复：%s" % shot_id)
        seen.add(shot_id)

        start = shot.get("start_ms")
        duration = shot.get("duration_ms")
        if type(start) is not int or start < 0:
            raise VisualAssetError("%s start_ms 必须是非负整数" % where)
        if type(duration) is not int or duration <= 0:
            raise VisualAssetError("%s duration_ms 必须是正整数" % where)
        if start != cursor:
            raise VisualAssetError("%s 时间线存在空档或重叠，期望 start_ms=%d" % (where, cursor))

        mode = shot.get("visual_mode")
        if mode not in ("photo", "graphic"):
            raise VisualAssetError("%s visual_mode 只允许 photo 或 graphic" % where)

        item: Dict[str, Any] = {
            "shot_id": shot_id,
            "start_ms": start,
            "duration_ms": duration,
            "end_ms": start + duration,
            "visual_mode": mode,
            "title": _optional_text(shot.get("title"), where + " title"),
            "caption": _optional_text(shot.get("caption"), where + " caption"),
            "voiceover": _optional_text(shot.get("voiceover"), where + " voiceover"),
            "evidence_ids": _string_list(shot.get("evidence_ids", []), where + " evidence_ids"),
            "overlay": _optional_text(shot.get("overlay"), where + " overlay"),
        }
        if mode == "photo":
            subject_id = shot.get("subject_id")
            role = shot.get("role")
            if not isinstance(subject_id, str) or subject_id not in subject_map:
                raise VisualAssetError("%s 引用了未知 subject_id" % where)
            if not isinstance(role, str) or not role.strip():
                raise VisualAssetError("%s photo 镜头必须指定 role" % where)
            subject = subject_map[subject_id]
            assets = subject.get("assets")
            if not isinstance(assets, Mapping) or role not in assets:
                raise VisualAssetError("%s 主体缺少所需照片角色：%s" % (where, role))
            asset = assets[role]
            if not isinstance(asset, Mapping) or asset.get("media_type") != "image":
                raise VisualAssetError("%s 绑定的素材不是 image" % where)
            asset_id = asset.get("asset_id")
            if not isinstance(asset_id, str) or not asset_id:
                raise VisualAssetError("%s 照片素材缺少 asset_id" % where)
            motion = shot.get("motion", "push_in")
            if motion not in ("static", "push_in", "pull_out", "pan_left", "pan_right", "drift_up"):
                raise VisualAssetError("%s photo motion 不支持：%s" % (where, motion))
            item.update({"subject_id": subject_id, "role": role, "asset_id": asset_id,
                         "motion": motion})
        else:
            if shot.get("subject_id") is not None or shot.get("role") is not None:
                raise VisualAssetError("%s graphic 镜头不得伪装绑定实车照片" % where)
        timeline.append(item)
        cursor = start + duration

    return {
        "schema_version": 1,
        "timeline_start_ms": 0,
        "duration_ms": cursor,
        "shot_count": len(timeline),
        "photo_shot_count": sum(1 for item in timeline if item["visual_mode"] == "photo"),
        "graphic_shot_count": sum(1 for item in timeline if item["visual_mode"] == "graphic"),
        "shots": timeline,
    }


def _optional_text(value: Any, field: str):
    if value is None:
        return ""
    if not isinstance(value, str):
        raise VisualAssetError("%s 必须是字符串" % field)
    return value.strip()


def _string_list(value: Any, field: str):
    if not isinstance(value, (list, tuple)) or isinstance(value, (str, bytes)):
        raise VisualAssetError("%s 必须是字符串数组" % field)
    result = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise VisualAssetError("%s 含空或非字符串元素" % field)
        normalized = item.strip()
        if normalized in result:
            raise VisualAssetError("%s 含重复元素：%s" % (field, normalized))
        result.append(normalized)
    return result


__all__ = ["build_visual_storyboard"]
