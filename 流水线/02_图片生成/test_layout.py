# -*- coding: utf-8 -*-
"""用本地 JSON 数据渲染新版布局，跳过车型图下载，快速验证版式。"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import generate
generate.download_img = lambda key, url: ""   # 跳过网络下载，布局验证用

from generate import render_bars, screenshot

DATA = os.path.join(HERE, "..", "01_数据拉取", "data", "202609_fuel_suv_top15.json")
with open(DATA, encoding="utf-8") as f:
    rows = json.load(f)

# 验证三种规模：TOP12（标准版）、TOP5（卡片式）、TOP2（大卡片）
for n, tag in [(12, "top12"), (5, "top5"), (2, "top2")]:
    sub = "2026年9月 · 全国零售量"
    html = render_bars(rows[:n], f"燃油SUV销量排行榜", sub, "辆")
    out = os.path.join(HERE, "output", f"新版布局_{tag}.png")
    html_tmp = out + ".html"
    open(html_tmp, "w", encoding="utf-8").write(html)
    screenshot(html_tmp, out, 1920)
    print(f"done: {out}")
