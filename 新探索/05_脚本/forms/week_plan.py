# -*- coding: utf-8 -*-
"""整周排期编排：一天三槽，双榜单 + 对比/单车隔天轮换（铁律 68）。

每日骨架：
  07:00 价位段×能源销量榜（rank_band）
  11:00 热门国产车企品牌榜（rank_brand，该品牌旗下 Top5）；周三换测评榜（review_rank）
  19:00 对比 / 单车速览隔天轮换（4 对比 + 3 单车）

链路：allocate 分槽 → 各插件 `fill_rows` 选题/映射/文案回填 → 编排层统一排序。
本层不写台账文件，落盘由排期入口负责；返回的是台账行 dict 列表。

新增形态：在 `forms/<form_id>/` 实现插件并注册表登记即可，本编排层不写形态分支。
"""
import datetime

from forms import get_form

SLOTS = ["07:00", "11:00", "19:00"]
WEEKDAY = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
# 测评榜（review_rank）每周固定 1 条，放在周三 11:00 顶替品牌榜；存量扩充后可调
REVIEW_DAY = 2
# 集团品牌榜（corp_rank）每周固定 1 条，放在周二 11:00；切面按周轮换
CORP_DAY = 1


def week_dates(start):
    """周一 start 起 7 天 ISO 日期列表。"""
    d0 = datetime.date.fromisoformat(start)
    if d0.weekday() != 0:
        raise ValueError("--start 必须是周一：%s" % start)
    return [(d0 + datetime.timedelta(days=i)).isoformat() for i in range(7)]


def allocate(start, month="500"):
    """返回 21 个槽位的形态分配骨架列表（未填选题/文案）。

    07:00 价位能源榜 / 11:00 品牌榜 / 19:00 对比·单车隔天。
    内部键 rank_band、rank_brand 落台账时统一归为形态 rank。
    """
    dates = week_dates(start)
    plan = []
    for di, date in enumerate(dates):
        compare = di % 2 == 0  # 偶数天对比：周一/三/五/日 共 4 条；其余 3 条单车
        if di == REVIEW_DAY:
            noon_form = "review_rank"
        elif di == CORP_DAY:
            noon_form = "corp_rank"
        else:
            noon_form = "rank_brand"
        plan.append({
            "槽位": di * 3, "日期": date, "星期": WEEKDAY[di],
            "时点": "07:00", "形态": "rank_band",
        })
        plan.append({
            "槽位": di * 3 + 1, "日期": date, "星期": WEEKDAY[di],
            "时点": "11:00", "形态": noon_form,
        })
        plan.append({
            "槽位": di * 3 + 2, "日期": date, "星期": WEEKDAY[di],
            "时点": "19:00", "形态": "compare" if compare else "single",
        })
    return plan


def _by_form(plan):
    groups = {}
    for slot in plan:
        groups.setdefault(slot["形态"], []).append(slot)
    return groups


def build_week(start, month="500", used=None, compare_pool=None, week_idx=0):
    """整周编排：分槽 → 各插件 fill_rows 选题/映射/文案 → 统一排序。返回台账行列表。"""
    used = used or set()
    plan = allocate(start, month=month)
    groups = _by_form(plan)
    rows = []
    for slot_form, slots in groups.items():
        # rank_band / rank_brand 归 rank 插件；其余形态按自身 form_id
        target = "rank" if slot_form in ("rank_band", "rank_brand") else slot_form
        mode = ("band" if slot_form == "rank_band"
                else "brand" if slot_form == "rank_brand" else None)
        plugin = get_form(target)
        plugin.fill_rows(rows, slots, {
            "month": month, "compare_pool": compare_pool,
            "week_idx": week_idx, "mode": mode,
        }, used)

    # 本周对比已用车系纳入避让，单车速览不再跨形态撞同车系
    for r in rows:
        for k in ("车A", "车B", "车C"):
            v = (r.get(k) or "").strip()
            if v:
                used.add(v)
    rows.sort(key=lambda r: r["槽位"])
    return rows


def summarize(rows):
    """按形态统计条数，供 dry-run 核对。"""
    counts = {}
    for r in rows:
        counts[r["形态"]] = counts.get(r["形态"], 0) + 1
    return counts
