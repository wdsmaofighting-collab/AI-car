# -*- coding: utf-8 -*-
"""corp_rank 排期编排：把本形态槽位填成台账行 → 快照 → 文案回填。

合入主干前不登记 ROTATION；本模块先提供可 dry-run 的编排结构，
跨形态避让车系/品牌写回 `used`（与 compare/single/rank 同口径）。
"""
from forms import get_form
from forms.corp_rank import selector, snapshot

DATA_SOURCE = "本地车型配置总表聚合"
DIM_LABEL = {"overview": "集团车系广度榜", "branches": "品牌布局", "detail": "车型全览"}
# 无显式切面时按周轮换：总览榜 → 集团分层 → 车型全览
CUT_ROTATION = ["overview", "branches", "detail"]


def _base_row(slot, no):
    return {
        "槽位": slot["槽位"], "日期": slot["日期"], "星期": slot["星期"],
        "时点": slot["时点"], "编号": str(no), "状态": "待生产", "高端": "否",
        "BGM": "", "形态": "corp_rank",
    }


def _cut(ctx):
    """解析编排切面：overview / branches:<集团> / detail:<主体>。"""
    cut = ctx.get("cut") or "overview"
    if ":" in cut:
        kind, arg = cut.split(":", 1)
        return kind, arg
    return cut, ""


def fill_rows(rows, slots, ctx, used):
    form = get_form("corp_rank")
    mp = selector.load_map()
    grp, brand = selector.aggregate(mp)
    used_norm = {selector._norm(x) for x in (used or set())}

    week_idx = int(ctx.get("week_idx", 0) or 0)
    for i, slot in enumerate(slots):
        rec = _base_row(slot, i + 1)
        kind, arg = _cut(ctx)
        if not kind:
            kind = CUT_ROTATION[(week_idx + i) % len(CUT_ROTATION)]

        if kind == "branches":
            if not arg:
                arg = sorted(grp.items(), key=lambda kv: -len(kv[1]["series"]))[0][0]
            rows_b = selector.pick_branches(brand, grp, arg)
            items = []
            rec.update({"卡型": "branches", "主体名": arg, "rows": rows_b, "items": items})
        elif kind == "detail":
            if not arg:
                arg = sorted(brand.items(), key=lambda kv: -len(kv[1]["series"]))[0][0]
            items = selector.pick_detail(brand, arg, exclude=used_norm)
            rows_b = []
            rec.update({"卡型": "detail", "主体名": arg, "rows": rows_b, "items": items})
        else:
            rows_b = selector.pick_overview(grp, count=10, brand=brand)
            items = []
            rec.update({"卡型": "overview", "主体名": "", "rows": rows_b, "items": items})

        rec.update({"切面": kind, "维度标签": DIM_LABEL[kind], "数据来源": DATA_SOURCE})
        rec.update(form.compose_copy(rec, i))
        rec["rows_ref"] = snapshot.save(rows_b, items, slot["日期"], slot["时点"],
                                        rec.get("标题", "corp_rank"))
        day = slot["日期"][5:].replace("-", "")
        rec["成图"] = "集团榜_%s_%s.png" % (rec.get("短标题", arg or "overview"), day)
        # 周内避让：上榜主体车系写回 used，避免同周重复撞车系
        for it in items:
            used.add(it["name"])
            used_norm.add(selector._norm(it["name"]))
        rows.append(rec)
