# -*- coding: utf-8 -*-
"""单车速览选题：60 天新车筛选 + 新图校验 + 缺料清单（铁律 69）。

本期离线链路：先从总表筛「上市时间 ≤60 天 + 素材库已有车图」的候选；
联网新车参数/车图采集属第二步，未建采集前缺料车不凑数。
"""
import collections
import datetime
import re

from core.data import load_master_rows, find_material

FRESH_DAYS = 60

# 与对比/榜单同一口径的处罚车（归一化后匹配）
_BANNED = ["零跑D19", "比亚迪大唐EV", "深蓝S09", "大众ID.ERA5S", "马自达EZ-6",
           "岚图追光S", "广汽传祺向往S9", "比亚迪海狮08DM"]


def _norm(s):
    return re.sub(r"[\s.\-·()（）]", "", str(s or "")).lower()


_BANNED_NORM = [(_norm(b), _norm(b)[2:] if len(_norm(b)) > 2 else _norm(b)) for b in _BANNED]


def _is_banned(car):
    n = _norm(car)
    for full, short in _BANNED_NORM:
        if full and full in n:
            return True
        if short and short in n:
            return True
    return False


def _parse_date(s):
    try:
        return datetime.date.fromisoformat((s or "")[:10])
    except ValueError:
        return None


def fresh_cars(today=None):
    """近 60 天上市车系：车名 -> 首条总表行。"""
    today = today or datetime.date.today()
    cutoff = today - datetime.timedelta(days=FRESH_DAYS)
    fresh = {}
    for r in load_master_rows():
        d = _parse_date(r.get("上市时间"))
        if d and d >= cutoff:
            fresh.setdefault(r["car"], r)
    return fresh


def _root(s):
    """剥离能源/版本后缀，取车系主体，用于同车系跨版本避让。"""
    s = _norm(s)
    for suf in ("em-i", "emi", "dm-i", "dmi", "hi4-t", "phev", "reev",
                "ev", "dm", "pro", "plus", "max", "ultra", "增程", "插混", "纯电"):
        if s.endswith(suf):
            s = s[:-len(suf)]
            break
    return s


def candidates(used=None, today=None):
    """分两类返回：(可用候选 list[总表行], 缺料清单 list[dict])。

    缺料 = 有参数但素材库匹配不到车图；这类不进排期，转人工补料。
    避让按剥离后缀后的车系根名匹配：同车系不同能源版本（星舰7 EV / 星舰7 EM-i）也判重复。
    """
    used = used or set()
    used_roots = [_root(x) for x in used]
    fresh = fresh_cars(today)
    ok, missing = [], []
    for car, r in fresh.items():
        cr = _root(car)
        clash = any(cr == u or (len(u) >= 4 and (u in cr or cr in u)) for u in used_roots)
        if clash:
            continue
        if _is_banned(car):
            continue
        mat = find_material(r.get("file", ""))
        if mat is not None:
            ok.append(r)
        else:
            missing.append({"car": car, "上市时间": r.get("上市时间", ""), "reason": "无车图"})

    # 品牌打散：按厂商分组后轮换取，避免一周单车速览集中在同一品牌
    by_brand = collections.defaultdict(list)
    for r in ok:
        by_brand[r.get("厂商") or "?"].append(r)
    brands = list(by_brand.keys())
    shuffled, i = [], 0
    while any(by_brand[b] for b in brands):
        b = brands[i % len(brands)]
        if by_brand[b]:
            shuffled.append(by_brand[b].pop(0))
        i += 1
    return shuffled, missing
