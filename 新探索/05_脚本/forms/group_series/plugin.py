# -*- coding: utf-8 -*-
"""月度序列 形态插件（_kit 薄封装，绘制与自检全部复用基座）。"""
from forms._kit.plugin_base import KitPlugin


class Plugin(KitPlugin):
    form_id = "group_series"
    label = "月度序列"
    default_spec = {"duration": 8.0, "fps": 30, "cover_at": 6.0, "rows": "10~12 点"}
    # 排期元信息（自动发现与汇总表据此生成）
    topic_freq = "每月"
    topic_per_year = 12
