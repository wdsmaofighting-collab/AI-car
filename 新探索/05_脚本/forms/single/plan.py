# -*- coding: utf-8 -*-
"""单车速览排期编排：60 天新车候选 → 台账行 → 文案回填。"""
from forms import get_form
from forms.single import selector


def _base_row(slot, no):
    return {
        "槽位": slot["槽位"], "日期": slot["日期"], "星期": slot["星期"],
        "时点": slot["时点"], "编号": str(no), "状态": "待生产", "高端": "否", "BGM": "",
        "形态": slot["形态"],
    }


def fill_rows(rows, slots, ctx, used):
    form = get_form("single")
    ok, missing = selector.candidates(used=used, today=ctx.get("today"))
    for i, slot in enumerate(slots):
        rec = _base_row(slot, i + 1)
        if i < len(ok):
            m = ok[i]
            rec.update({
                "车A": m.get("car", ""),
                "级别": m.get("级别", ""),
                "能源类型": m.get("能源类型", ""),
                "price": m.get("price", ""),
                "file": m.get("file", ""),
                "上市时间": m.get("上市时间", ""),
                # 年款+档位必须落到台账：渲染按这两个字段回查同一行，
                # 否则会退回车系首条（逸动曾图上写 8.99 万混动、口播说 9.7299 万）
                "year": (m.get("year") or "").strip(),
                "trim": (m.get("trim") or "").strip(),
                "素材A": m.get("file", ""),
            })
            rec.update(form.compose_copy(rec, i))
            rec["成图"] = "单车速览_%s.png" % rec["车A"]
            used.add(m.get("car"))
        rows.append(rec)
    return missing
