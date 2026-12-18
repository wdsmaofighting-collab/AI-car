# -*- coding: utf-8 -*-
"""两类选题的扫描规则。

规则一 · 同价纯电（same_price_ev）
    同车系 + 同年款 + 纯电 + 指导价完全相同 + CLTC 续航相差 ≥ 50 km。
    —— 用户真实场景：同样的钱，是多买配置还是多买续航。

规则二 · 油混差价回本（payback_hev）
    同车系 + 同年款 + 一台汽油、一台非插电油混 + 同燃油标号
    + 混动正差价 ≤ 2 万元 + 每百公里油费更低（存在正向交点）。

油费交点公式（单位全部写死，避免量纲错）：
    每百公里节省(元) = (汽油 L/100km − 混动 L/100km) × 油价(元/L)
    回本里程(km)     = 指导价差(元) ÷ 每百公里节省(元) × 100
默认油价 7.50 元/L（假设值，需在图上注明，不当作事实）。
"""
import hashlib
from decimal import Decimal
from typing import Any, Dict, List, Optional

from core.editorial.loader import energy_class, fuel_grade_ok
from core.editorial.models import ConfigRow, ScanResult, TopicCandidate
from core.editorial.prices import price_yuan

OIL_PRICE_DEFAULT = Decimal("7.50")  # 元/L，假设值
MIN_EV_GAP_KM = Decimal("50")
MAX_HEV_DIFF_YUAN = Decimal("20000")
ENERGY_COST_NOTE = "只比较油费，未计保养、保险、购置税与残值差异"


def _tid(prefix: str, *parts: str) -> str:
    key = "|".join(str(p) for p in parts)
    return "%s-%s" % (prefix, hashlib.sha1(key.encode("utf-8")).hexdigest()[:10])


def payback_km(diff_yuan, gas_l, hev_l, oil_price=OIL_PRICE_DEFAULT):
    """回本里程(km)。无正向交点（混动不比汽油省油）返回 None。"""
    if diff_yuan is None or gas_l is None or hev_l is None:
        return None
    saving_per_100 = (Decimal(gas_l) - Decimal(hev_l)) * Decimal(oil_price)
    if saving_per_100 <= 0:
        return None
    return (Decimal(diff_yuan) / saving_per_100 * Decimal(100)).quantize(Decimal("1"))


def scan_same_price_ev(rows: List[ConfigRow], min_gap_km=MIN_EV_GAP_KM) -> List[TopicCandidate]:
    """规则一：同价不同续航的纯电档位对。"""
    groups: Dict[tuple, List[ConfigRow]] = {}
    for r in rows:
        if energy_class(r.energy) != "bev":
            continue
        if r.price_wan is None or r.cltc_ev_km is None:
            continue
        groups.setdefault((r.car, r.year), []).append(r)

    out: List[TopicCandidate] = []
    seen = set()
    for (car, year), items in sorted(groups.items()):
        items = sorted(items, key=lambda x: (x.cltc_ev_km, x.trim))
        for i, a in enumerate(items):
            for b in items[i + 1:]:
                # 同价按「元」整数比较：万元 Decimal 相等才算同价，0.01 万=100 元误差即不同价
                if price_yuan(a.price_wan) != price_yuan(b.price_wan):
                    continue
                gap = abs(b.cltc_ev_km - a.cltc_ev_km)
                if gap < Decimal(min_gap_km):
                    continue
                sig = (car, year, a.trim, b.trim)
                if sig in seen:
                    continue
                seen.add(sig)
                # a = 续航短的那台，b = 续航长的
                short, long_ = (a, b) if a.cltc_ev_km <= b.cltc_ev_km else (b, a)
                out.append(TopicCandidate(
                    topic_id=_tid("EV", car, year, short.trim, long_.trim),
                    kind="same_price_ev",
                    title="%s 同样%s，%s还是%s" % (
                        car, "%s万" % _wan(short.price_wan),
                        "%d公里续航" % int(short.cltc_ev_km),
                        "%d公里续航" % int(long_.cltc_ev_km)),
                    car=car, year=year, a=short, b=long_,
                    metrics={
                        "price_wan": str(short.price_wan),
                        "cltc_km_a": str(short.cltc_ev_km),
                        "cltc_km_b": str(long_.cltc_ev_km),
                        "cltc_gap_km": str(gap),
                        "image_a": _image_of(short),
                        "image_b": _image_of(long_),
                    },
                    formula="同指导价；|CLTC_a − CLTC_b| ≥ %s km" % min_gap_km,
                    assumptions={"price_unit": "万元", "range_unit": "km（CLTC 标称）"},
                    notes=["续航为 CLTC 标称值，非实测", "影像配置取自总表『驾驶辅助影像』列"],
                ))
    return out


def _image_of(r: ConfigRow) -> str:
    return r.driver_image or r.trim


def _wan(v: Decimal) -> str:
    d = Decimal(v).quantize(Decimal("0.01"))
    return format(d.normalize(), "f") if d != d.to_integral_value() else "%d" % int(d)


def scan_payback_hev(rows: List[ConfigRow], oil_price=OIL_PRICE_DEFAULT,
                     max_diff_yuan=MAX_HEV_DIFF_YUAN) -> List[TopicCandidate]:
    """规则二：油混贵一点，但每百公里更省，多久回本。"""
    groups: Dict[tuple, List[ConfigRow]] = {}
    for r in rows:
        cls = energy_class(r.energy)
        if cls not in ("gas", "hev"):
            continue
        if r.price_wan is None or r.wltc_l_per_100km is None:
            continue
        groups.setdefault((r.car, r.year), []).append(r)

    out: List[TopicCandidate] = []
    seen = set()
    for (car, year), items in sorted(groups.items()):
        gas = [r for r in items if energy_class(r.energy) == "gas"]
        hev = [r for r in items if energy_class(r.energy) == "hev"]
        for g in sorted(gas, key=lambda x: x.trim):
            for h in sorted(hev, key=lambda x: x.trim):
                # 油号必须真实可用：`-` / `待定` / 空 不能算「同油号」
                if not (fuel_grade_ok(g.fuel_grade) and fuel_grade_ok(h.fuel_grade)):
                    continue
                if g.fuel_grade != h.fuel_grade:
                    continue
                diff_wan = h.price_wan - g.price_wan
                diff_yuan = diff_wan * Decimal("10000")
                if diff_yuan <= 0 or diff_yuan > max_diff_yuan:
                    continue
                km = payback_km(diff_yuan, g.wltc_l_per_100km, h.wltc_l_per_100km, oil_price)
                if km is None:
                    continue
                sig = (car, year, g.trim, h.trim)
                if sig in seen:
                    continue
                seen.add(sig)
                saving = (g.wltc_l_per_100km - h.wltc_l_per_100km) * Decimal(oil_price)
                out.append(TopicCandidate(
                    topic_id=_tid("HEV", car, year, g.trim, h.trim),
                    kind="payback_hev",
                    title="%s 混动贵%s，%s公里回本" % (
                        car, "%s元" % int(diff_yuan), "{:,}".format(int(km))),
                    car=car, year=year, a=g, b=h,
                    metrics={
                        "price_gas_wan": str(g.price_wan),
                        "price_hev_wan": str(h.price_wan),
                        "diff_yuan": str(diff_yuan),
                        "wltc_gas": str(g.wltc_l_per_100km),
                        "wltc_hev": str(h.wltc_l_per_100km),
                        "oil_price_yuan_per_l": str(oil_price),
                        "saving_yuan_per_100km": str(saving.quantize(Decimal("0.01"))),
                        "payback_km": str(km),
                        "fuel_grade": g.fuel_grade,
                    },
                    formula=("回本里程 = 指导价差(元) ÷ [(汽油L/100km − 混动L/100km) × 油价] × 100；"
                             "油价取 %s 元/L" % oil_price),
                    assumptions={"oil_price_yuan_per_l": str(oil_price),
                                 "max_diff_yuan": str(max_diff_yuan),
                                 "note": ENERGY_COST_NOTE},
                    notes=["油耗为 WLTC 综合工况标称值", "只算油费，不含保养/保险/残值"],
                ))
    return out


def scan(rows: List[ConfigRow], oil_price=OIL_PRICE_DEFAULT,
         min_gap_km=MIN_EV_GAP_KM, max_diff_yuan=MAX_HEV_DIFF_YUAN,
         stats: Optional[Dict[str, Any]] = None) -> ScanResult:
    """跑两类规则并汇总。"""
    ev = scan_same_price_ev(rows, min_gap_km=min_gap_km)
    hev = scan_payback_hev(rows, oil_price=oil_price, max_diff_yuan=max_diff_yuan)
    merged = ev + hev
    st = dict(stats or {})
    st.setdefault("assumptions", {
        "oil_price_yuan_per_l": str(oil_price),
        "min_ev_gap_km": str(min_gap_km),
        "max_hev_diff_yuan": str(max_diff_yuan),
    })
    st.setdefault("filter", {
        "banned_models": "项目禁用 8 款",
        "lease": "租电/电池租用/订阅",
        "base_trim": "基本型",
        "max_hev_diff_yuan": str(max_diff_yuan),
    })
    return ScanResult(
        candidates=merged,
        stats=st,
        ev_count=len(ev),
        hev_count=len(hev),
        ev_series=len({c.car for c in ev}),
        hev_series=len({c.car for c in hev}),
    )
