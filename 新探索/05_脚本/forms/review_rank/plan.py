# -*- coding: utf-8 -*-
"""review_rank 排期编排：清单选片 → 台账行 → 快照锁数 → 文案回填 → 成图命名。"""
from forms.review_rank import selector, copy, snapshot


def _base_row(slot, no):
    return {
        "槽位": slot["槽位"], "日期": slot["日期"], "星期": slot["星期"],
        "时点": slot["时点"], "编号": str(no), "状态": "待生产", "高端": "否", "BGM": "",
        "形态": "review_rank",
    }


def _safe(name):
    return "".join(ch for ch in name if ch.isalnum() or ch in "-_")


def fill_rows(rows, slots, ctx, used):
    """把本形态槽位填成台账行并追加进 `rows`。"""
    ctx = ctx or {}
    for i, slot in enumerate(slots):
        rec = _base_row(slot, i + 1)
        sctx = {"mode": ctx.get("mode"), "sub_idx": i, "batch": ctx.get("batch"),
                "count": ctx.get("count")}
        mode = selector.resolve_mode(sctx)
        label, rrows = selector.pick_week(sctx, used=used)
        batch = ctx.get("batch") or "2025–2026"
        rec.update({
            "维度标签": label, "切面": mode, "rows": rrows,
            "数据批次": batch, "数据来源": "中汽碰撞测评官网",
        })
        rec.update(copy.compose_copy(rec, i))
        short = rec["短标题"]
        rec["rows_ref"] = snapshot.save(rrows, slot["日期"], slot["时点"], short)
        day = slot["日期"][5:].replace("-", "")
        rec["成图"] = "测评榜_%s_%s_%s.png" % (
            _safe(short), day, slot["时点"].replace(":", ""))
        rows.append(rec)
