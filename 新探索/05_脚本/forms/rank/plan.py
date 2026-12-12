# -*- coding: utf-8 -*-
"""销量榜排期编排：价位×能源榜 / 国产品牌榜 → 台账行 → 快照 → 文案回填。"""
from forms import get_form
from forms.rank import snapshot


def _base_row(slot, no):
    return {
        "槽位": slot["槽位"], "日期": slot["日期"], "星期": slot["星期"],
        "时点": slot["时点"], "编号": str(no), "状态": "待生产", "高端": "否", "BGM": "",
        "形态": "rank",
    }


def _month_label(month):
    if month in ("500", "1000"):
        return {"500": "近半年", "1000": "近一年"}[month]
    if len(month) == 6 and month.isdigit():
        return "%s年%s月" % (month[:4], int(month[4:6]))
    return month


def fill_rows(rows, slots, ctx, used):
    form = get_form("rank")
    month = ctx["month"]
    mode = ctx.get("mode")
    for i, slot in enumerate(slots):
        rec = _base_row(slot, i + 1)
        # ctx 指定 sub_idx 时以它为准（允许 MPV/轿车/SUV 按台账落位，不再由出现顺序决定）
        si = ctx.get("sub_idx", i)
        label, rrows = form.pick_week(
            {"month": month, "sub_idx": si, "mode": mode}, used=used)
        rec.update({
            "维度标签": label, "rows": rrows,
            "数据月份": _month_label(month), "数据来源": "懂车帝",
        })
        rec.update(form.compose_copy(rec, i))
        rec["rows_ref"] = snapshot.save(rrows, slot["日期"], slot["时点"], label)
        day = slot["日期"][5:].replace("-", "")
        rec["成图"] = "榜单_%s_%s_%s.png" % (
            label.replace("·", ""), day, slot["时点"].replace(":", ""))
        rows.append(rec)
