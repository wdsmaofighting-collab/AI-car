# -*- coding: utf-8 -*-
"""整周排期编排：一天三槽，三形态轮转，周内各 7 条（铁律 68）。

槽位分配：21 条按序号 s，形态 = ROTATION[s % 3]；
编排层只做形态分配与台账骨架，真实选题由各形态 selector 填充。
"""
import datetime

from forms import ROTATION, get_form

SLOTS = ["07:00", "11:00", "19:00"]
WEEKDAY = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]


def week_dates(start):
    """周一 start 起 7 天 ISO 日期列表。"""
    d0 = datetime.date.fromisoformat(start)
    if d0.weekday() != 0:
        raise ValueError("--start 必须是周一：%s" % start)
    return [(d0 + datetime.timedelta(days=i)).isoformat() for i in range(7)]


def allocate(start, month="202609"):
    """返回 21 个槽位的形态分配骨架列表（未填选题/文案）。"""
    dates = week_dates(start)
    plan = []
    for di, date in enumerate(dates):
        for si, tm in enumerate(SLOTS):
            s = di * 3 + si
            form_id = ROTATION[s % 3]
            plan.append({
                "槽位": s,
                "日期": date,
                "星期": WEEKDAY[di],
                "时点": tm,
                "形态": form_id,
            })
    return plan


def build_week(start, month="202609", used=None):
    """整周编排骨架：分配形态 → 各插件取候选 → 生成文案。

    返回台账行列表；选题不撞由各 selector 的 used 集合保证。
    本函数不写台账文件，落盘由排期入口负责。
    """
    used = used or set()
    plan = allocate(start, month=month)
    rows = []
    for slot in plan:
        form = get_form(slot["形态"])
        ctx = {"week_idx": slot["槽位"], "month": month}
        # 各插件 selector 取本周候选（返回结构由插件自定）
        slot["_ctx"] = ctx
        rows.append(slot)
    return rows


def summarize(rows):
    """按形态统计条数，供 dry-run 核对。"""
    counts = {}
    for r in rows:
        counts[r["形态"]] = counts.get(r["形态"], 0) + 1
    return counts
