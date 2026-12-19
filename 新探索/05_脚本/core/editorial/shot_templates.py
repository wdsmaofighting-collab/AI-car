# -*- coding: utf-8 -*-
"""三类评车选题的照片优先镜头模板；不内置未经核验的车型参数。"""
from __future__ import annotations

from typing import Any, Dict, Mapping

from core.editorial.visual_assets import VisualAssetError


_TEMPLATE = {
    "same_price_ev": [
        ("hook", 1800, "photo", "hero", "先看实车，两款车的取舍到底在哪？", "实车外观", "hero"),
        ("price", 1600, "graphic", None, "先把价格条件放在同一条线上。", "同价比较", "price"),
        ("range", 2200, "graphic", None, "再看标称续航，注意这里使用的是 CLTC 口径。", "CLTC 标称续航", "range"),
        ("feature", 2000, "photo", "detail", "配置差异要回到对应年款和具体配置核对。", "配置实拍", "feature"),
        ("choice", 2200, "photo", "hero", "如果你更看重这项配置，选择逻辑就很清楚。", "按需求选择", "choice"),
        ("caveat", 1400, "graphic", None, "最终以对应车型官方配置表和实际车辆为准。", "配置以官方资料为准", "caveat"),
    ],
    "payback_hev": [
        ("hook", 1800, "photo", "hero", "先看两款车，再讨论混动多花的钱值不值。", "车型实拍", "hero"),
        ("price_gap", 1600, "graphic", None, "第一步，明确两车指导价差。", "指导价差", "price_gap"),
        ("fuel_assumption", 2000, "graphic", None, "第二步，统一油价和两车油耗口径。", "油价与油耗假设", "fuel_assumption"),
        ("cost_curve", 2400, "graphic", None, "把车价差和累计油费放到同一张图里。", "累计成本变化", "cost_curve"),
        ("detail", 1800, "photo", "detail", "真实用车还要结合自己的路况和驾驶习惯。", "车辆细节", "detail"),
        ("caveat", 1400, "graphic", None, "这里仅比较指导价差与燃油费用，不含保养、保险和残值。", "仅比较车价差与油费", "caveat"),
    ],
    "parking_fit": [
        ("hook", 1800, "photo", "hero", "这台车放进常见车位，左右还剩多少？", "车辆实拍", "hero"),
        ("dimension", 2000, "photo", "dimension", "先确认车身宽度和长度，尺寸口径要准确。", "车身尺寸", "dimension"),
        ("slot_narrow", 1800, "graphic", None, "看较窄车位下的理论横向余量。", "车位宽度与每侧余量", "slot_narrow"),
        ("slot_wide", 1800, "graphic", None, "车位变宽后，余量随之变化。", "不同车位宽度对比", "slot_wide"),
        ("detail", 1800, "photo", "detail", "实车细节帮助理解车身比例，但不能替代现场测量。", "车辆局部", "detail"),
        ("caveat", 1400, "graphic", None, "这里不包含后视镜和开门空间，实际停车还要现场确认。", "不含后视镜与开门空间", "caveat"),
    ],
}


def build_topic_shots(
    kind: str,
    subject_id: str,
    role_bindings: Mapping[str, str],
    script: Mapping[str, Mapping[str, Any]],
) -> Dict[str, Any]:
    """按模板生成 shots；script 每镜可覆盖 voiceover/overlay/evidence_ids。

    role_bindings 把模板语义角色映射到 manifest 中真实存在的角色名。
    script 每镜必须提供非空 evidence_ids，确保参数型画面可追溯到证据记录。
    不接受未提供的素材角色映射，也不注入任何车型参数数值。
    """
    if kind not in _TEMPLATE:
        raise VisualAssetError("未知选题模板：%s" % kind)
    if not isinstance(subject_id, str) or not subject_id.strip():
        raise VisualAssetError("subject_id 必须是非空字符串")
    subject_id = subject_id.strip()
    if not isinstance(role_bindings, Mapping):
        raise VisualAssetError("role_bindings 必须是对象")
    if not isinstance(script, Mapping):
        raise VisualAssetError("script 必须是对象")

    shots = []
    cursor = 0
    for shot_id, duration, mode, role_key, default_voice, default_overlay, script_key in _TEMPLATE[kind]:
        entry = script.get(script_key)
        if not isinstance(entry, Mapping):
            raise VisualAssetError("script 缺少镜头内容：%s" % script_key)
        voiceover = entry.get("voiceover", default_voice)
        overlay = entry.get("overlay", default_overlay)
        evidence_ids = entry.get("evidence_ids")
        if not isinstance(voiceover, str) or not voiceover.strip():
            raise VisualAssetError("%s voiceover 不能为空" % script_key)
        if not isinstance(overlay, str) or not overlay.strip():
            raise VisualAssetError("%s overlay 不能为空" % script_key)
        if not isinstance(evidence_ids, (list, tuple)) or isinstance(evidence_ids, (str, bytes)) or not evidence_ids:
            raise VisualAssetError("%s 必须提供 evidence_ids" % script_key)
        if any(not isinstance(x, str) or not x.strip() for x in evidence_ids):
            raise VisualAssetError("%s evidence_ids 含非法值" % script_key)
        normalized_evidence = [value.strip() for value in evidence_ids]
        if len(set(normalized_evidence)) != len(normalized_evidence):
            raise VisualAssetError("%s evidence_ids 不允许重复" % script_key)

        shot = {
            "shot_id": shot_id,
            "start_ms": cursor,
            "duration_ms": duration,
            "visual_mode": mode,
            "title": overlay.strip(),
            "caption": overlay.strip(),
            "voiceover": voiceover.strip(),
            "overlay": overlay.strip(),
            "evidence_ids": normalized_evidence,
        }
        if mode == "photo":
            role = role_bindings.get(role_key)
            if not isinstance(role, str) or not role.strip():
                raise VisualAssetError("role_bindings 缺少 %s 的真实素材角色映射" % role_key)
            shot.update({"subject_id": subject_id, "role": role.strip(),
                         "motion": "push_in" if shot_id in ("hook", "choice") else "static"})
        shots.append(shot)
        cursor += duration

    return {
        "template_kind": kind,
        "subject_id": subject_id,
        "duration_ms": cursor,
        "shots": shots,
    }


__all__ = ["build_topic_shots"]
