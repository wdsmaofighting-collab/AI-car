# -*- coding: utf-8 -*-
"""整周排期编排：一天三槽，三形态轮转，周内各 7 条（铁律 68）。

链路：allocate 分槽 → 各插件 pick_week 选题 → 编排层映射台账字段 →
各插件 compose_copy 回填文案；榜单 rows 落 json 快照，台账只存 rows_ref。

本层不写台账文件，落盘由排期入口负责；返回的是台账行 dict 列表。
"""
import datetime

from forms import ROTATION, get_form
from forms.rank import snapshot

SLOTS = ["07:00", "11:00", "19:00"]
WEEKDAY = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

# compare 台账行字段（选题期由老链路生成，编排层原样复用）；
# 成图/视频文件名按槽位日期时点重新生成，不沿用旧期次名。
COMPARE_FIELDS = [
    "对比方式", "车A", "车B", "车C", "品牌A", "品牌B", "品牌C", "级别", "价差",
    "标题", "短标题", "配音", "描述", "素材A", "素材B", "素材C", "高端", "BGM",
]


def week_dates(start):
    """周一 start 起 7 天 ISO 日期列表。"""
    d0 = datetime.date.fromisoformat(start)
    if d0.weekday() != 0:
        raise ValueError("--start 必须是周一：%s" % start)
    return [(d0 + datetime.timedelta(days=i)).isoformat() for i in range(7)]


def allocate(start, month="500"):
    """返回 21 个槽位的形态分配骨架列表（未填选题/文案）。"""
    dates = week_dates(start)
    plan = []
    for di, date in enumerate(dates):
        for si, tm in enumerate(SLOTS):
            s = di * 3 + si
            plan.append({
                "槽位": s, "日期": date, "星期": WEEKDAY[di],
                "时点": tm, "形态": ROTATION[s % len(ROTATION)],
            })
    return plan


def _month_label(month):
    if month in ("500", "1000"):
        return {"500": "近半年", "1000": "近一年"}[month]
    if len(month) == 6 and month.isdigit():
        return "%s年%s月" % (month[:4], int(month[4:6]))
    return month


def _base_row(slot, no):
    return {
        "槽位": slot["槽位"], "日期": slot["日期"], "星期": slot["星期"],
        "时点": slot["时点"], "形态": slot["形态"], "编号": str(no),
        "状态": "待生产", "高端": "否", "BGM": "",
    }


def _by_form(plan):
    groups = {}
    for slot in plan:
        groups.setdefault(slot["形态"], []).append(slot)
    return groups


def _fill_compare(rows, slots, compare_pool):
    """对比族：复用编排层传入的成熟台账行（老选题/文案链路产物）。"""
    pool = compare_pool or []
    for i, slot in enumerate(slots):
        rec = _base_row(slot, i + 1)
        if i < len(pool):
            src = pool[i]
            for k in COMPARE_FIELDS:
                rec[k] = src.get(k, "")
        rows.append(rec)


def _fill_single(rows, slots, used):
    """单车速览：selector 取近 60 天新车 → 映射台账字段 → 文案回填。"""
    form = get_form("single")
    ok, missing = form.pick_week({"today": None}, used)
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
                "素材A": m.get("file", ""),
            })
            rec.update(form.compose_copy(rec, i))
            rec["成图"] = "单车速览_%s.png" % rec["车A"]
            used.add(m.get("car"))
        rows.append(rec)
    return missing


def _fill_rank(rows, slots, month, week_idx):
    """销量榜：按价位段×能源规格取 Top5 → rows 落快照 → 文案回填。"""
    form = get_form("rank")
    used = set()
    for i, slot in enumerate(slots):
        rec = _base_row(slot, i + 1)
        label, rrows = form.pick_week(
            {"month": month, "sub_idx": i}, used=used)
        rec.update({
            "维度标签": label, "rows": rrows,
            "数据月份": _month_label(month), "数据来源": "懂车帝",
        })
        rec.update(form.compose_copy(rec, i))
        rec["rows_ref"] = snapshot.save(rrows, slot["日期"], slot["时点"], label)
        day = slot["日期"][5:].replace("-", "")
        rec["成图"] = "榜单_%s_%s_%s.png" % (label.replace("·", ""), day, slot["时点"].replace(":", ""))
        rows.append(rec)


def build_week(start, month="500", used=None, compare_pool=None, week_idx=0):
    """整周编排：分槽 → 选题 → 字段映射 → 文案回填。返回台账行列表（按槽位排序）。"""
    used = used or set()
    plan = allocate(start, month=month)
    groups = _by_form(plan)
    rows = []
    _fill_compare(rows, groups.get("compare", []), compare_pool)
    _fill_single(rows, groups.get("single", []), used)
    _fill_rank(rows, groups.get("rank", []), month, week_idx)
    rows.sort(key=lambda r: r["槽位"])
    return rows


def summarize(rows):
    """按形态统计条数，供 dry-run 核对。"""
    counts = {}
    for r in rows:
        counts[r["形态"]] = counts.get(r["形态"], 0) + 1
    return counts
