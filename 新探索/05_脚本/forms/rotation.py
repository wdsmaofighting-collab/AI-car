# -*- coding: utf-8 -*-
"""排期配置：日更轮转 + 专题排期。

改这里就能调整排期，不需要动 core、不需要动任何插件代码。
"""
import os

# ---- 日更三槽的现有轮转（保持原样，专题默认不插队）----
ROTATION = ["compare", "single", "rank", "review_rank", "corp_rank"]

# ---- 专题形态顺序（按可做频次从密到疏）----
TOPIC_ORDER = [
    "industry_brief",   # 每周 52
    "energy_compare",   # 每周 40
    "recall_rank",      # 事件驱动 24
    "segment_rank",     # 每月 12
    "group_compare",    # 每月 12
    "brand_sales",      # 每月 12
    "export_brand",     # 每月 12
    "group_series",     # 每月 12
    "region_export",    # 每月 12
    "credit_compare",   # 季度/年度 4
    "used_value",       # 每季 4
    "corp_revenue",     # 财报季 4
]

# 追题是否插进日更轮转：默认关闭；设 AI_CAR_TOPIC_IN_ROTATION=1 打开
TOPIC_IN_ROTATION = os.environ.get("AI_CAR_TOPIC_IN_ROTATION", "") == "1"

# 每日槽位数（三槽），供排期脚本读取
SLOTS_PER_DAY = 3