# -*- coding: utf-8 -*-
"""选题结果落盘：JSON（给程序）+ CSV（给人看）+ Markdown 摘要。

三条硬规则：
1. 写出口可以是仓库外任意目录，但**不允许**写进生产排期目录或成片目录；
2. 所有候选 status 必须是 provisional，导出前再断言一次；
3. 元数据必须带源文件绝对路径、SHA256、扫描时间、假设与过滤口径，缺一不可。
"""
import csv
import json
import os
from datetime import datetime
from typing import Any, Dict, List

from core.editorial.models import STATUS_PROVISIONAL, ScanResult

CSV_HEADER = [
    "topic_id", "kind", "status", "car", "year", "title",
    "a_trim", "a_price_wan", "a_wltc", "a_cltc", "a_image",
    "b_trim", "b_price_wan", "b_wltc", "b_cltc", "b_image",
    "key_metric", "formula",
]


def _guard(status: str) -> None:
    if status != STATUS_PROVISIONAL:
        raise ValueError("选题只能以 provisional 导出，收到 %r" % (status,))


def _row(c) -> List[str]:
    m = c.metrics
    key = (m.get("cltc_gap_km") if c.kind == "same_price_ev" else m.get("payback_km")) or ""
    return [
        c.topic_id, c.kind, c.status, c.car, c.year, c.title,
        c.a.trim, str(c.a.price_wan), str(c.a.wltc_l_per_100km or ""),
        str(c.a.cltc_ev_km or ""), c.a.driver_image,
        c.b.trim, str(c.b.price_wan), str(c.b.wltc_l_per_100km or ""),
        str(c.b.cltc_ev_km or ""), c.b.driver_image,
        str(key), c.formula,
    ]


def export_json(result: ScanResult, path: str) -> str:
    for c in result.candidates:
        _guard(c.status)
    payload = result.to_dict()
    payload["generated_at"] = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    payload["notice"] = "全部候选为 provisional，未人工审核，禁止直接进入发布链路"
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return path


def export_csv(result: ScanResult, path: str) -> str:
    for c in result.candidates:
        _guard(c.status)
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(CSV_HEADER)
        for c in sorted(result.candidates, key=lambda x: (x.kind, x.car, x.year, x.a.trim)):
            w.writerow(_row(c))
    return path


def summary_markdown(result: ScanResult) -> str:
    counts = result.to_dict()["counts"]
    lines = [
        "# 选题扫描摘要",
        "",
        "- 源文件：`%s`" % result.stats.get("source", ""),
        "- SHA256：`%s`" % result.stats.get("source_sha256", ""),
        "- 候选总数：%d（同价纯电 %d / 油混回本 %d）" % (
            counts["candidates"], counts["same_price_ev"], counts["payback_hev"]),
        "- 覆盖车系：%d（纯电 %d / 油混 %d）" % (
            counts["series"], counts["ev_series"], counts["hev_series"]),
        "",
        "> 全部候选状态为 provisional，需人工审核后才能进入排期。",
    ]
    return "\n".join(lines) + "\n"
