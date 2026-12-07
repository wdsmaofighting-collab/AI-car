# -*- coding: utf-8 -*-
"""对比族排期编排：复用编排层传入的成熟台账行池（老选题/文案链路产物）。"""

# 对比行从池行原样复用的字段；成图/成片文件名由排期入口按槽位重算
COMPARE_FIELDS = [
    "对比方式", "车A", "车B", "车C", "品牌A", "品牌B", "品牌C", "级别", "价差",
    "标题", "短标题", "配音", "描述", "素材A", "素材B", "素材C", "高端", "BGM",
]


def _base_row(slot, no):
    return {
        "槽位": slot["槽位"], "日期": slot["日期"], "星期": slot["星期"],
        "时点": slot["时点"], "编号": str(no), "状态": "待生产", "高端": "否", "BGM": "",
        "形态": slot["形态"],
    }


def fill_rows(rows, slots, ctx, used):
    """对比行：池行字段原样回填，不重算选题与文案。"""
    pool = ctx.get("compare_pool") or []
    for i, slot in enumerate(slots):
        rec = _base_row(slot, i + 1)
        if i < len(pool):
            src = pool[i]
            for k in COMPARE_FIELDS:
                rec[k] = src.get(k, "")
        rows.append(rec)
