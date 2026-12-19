# -*- coding: utf-8 -*-
"""选题引擎（EDITORIAL-009）：从车型配置总表里找「值得讨论的购车问题」。

与既有 17 形态完全解耦：
- 不读排期台账，不写生产目录，不产出发布回执；
- 所有候选状态固定为 provisional，未人工审核前不允许进入发布链路；
- 读取总表时用标准库 csv + Decimal，记录文件 SHA256 与逐条原始档位，保证可复算。

    from core.editorial import load_configs, scan
    rows, stats = load_configs(path)
    result = scan(rows)
"""
from core.editorial.loader import load_configs, LoadStats
from core.editorial.models import ConfigRow, ScanResult, TopicCandidate
from core.editorial.visual_plan import build_visual_plan
from core.editorial.visual_media import (
    resolve_plan_assets, open_image_asset, cover_crop, paste_photo_panel, photo_motion_frame,
)
from core.editorial.visual_storyboard import build_visual_storyboard
from core.editorial.visual_workflow import (build_visual_package, render_photo_shot_frame,
                                             render_storyboard_frame, EditorialStoryboardScene)
from core.editorial.prices import parse_price_wan, price_yuan, wan_text
from core.editorial.topics import (
    MIN_EV_GAP_KM,
    MAX_HEV_DIFF_YUAN,
    OIL_PRICE_DEFAULT,
    payback_km,
    scan,
    scan_payback_hev,
    scan_same_price_ev,
)

__all__ = [
    "load_configs", "LoadStats", "ConfigRow", "ScanResult", "TopicCandidate",
    "parse_price_wan", "price_yuan", "wan_text",
    "scan", "scan_same_price_ev", "scan_payback_hev", "payback_km",
    "OIL_PRICE_DEFAULT", "MIN_EV_GAP_KM", "MAX_HEV_DIFF_YUAN", "build_visual_plan", "resolve_plan_assets", "open_image_asset",
    "cover_crop", "paste_photo_panel", "photo_motion_frame", "build_visual_storyboard", "build_visual_package", "render_photo_shot_frame", "render_storyboard_frame",
    "build_topic_shots", "EditorialStoryboardScene"]

from core.editorial.shot_templates import build_topic_shots
