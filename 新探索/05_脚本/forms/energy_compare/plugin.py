# -*- coding: utf-8 -*-
"""能耗对比 形态插件（_kit 薄封装，绘制与自检全部复用基座）。"""
from forms._kit.plugin_base import KitPlugin


class Plugin(KitPlugin):
    form_id = "energy_compare"
    label = "能耗对比"
    default_spec = {"duration": 8.0, "fps": 30, "cover_at": 6.0, "rows": "2 车对拍"}
    # 排期元信息（自动发现与汇总表据此生成）
    topic_freq = "每周"
    topic_per_year = 40
