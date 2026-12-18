# -*- coding: utf-8 -*-
"""台账核算：份额分母、召回加总、生产区间重叠。

这些函数只做算术与口径判断，不碰任何生产台账文件；
调用方自己把 CSV 读进来（tests 里用真实台账只读校验）。
"""
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, Iterable, List, Sequence, Tuple


def share_pct(qty, denominator, digits="0.1") -> Decimal:
    """份额百分比，四舍五入到 0.1。分母为 0 返回 0。"""
    d = Decimal(str(denominator))
    if d == 0:
        return Decimal("0.0")
    v = Decimal(str(qty)) / d * Decimal(100)
    return v.quantize(Decimal(digits), rounding=ROUND_HALF_UP)


def share_table(rows: Sequence[Tuple[str, int]], denominators: Dict[str, int]):
    """多口径份额表：{口径名: 分母} → {企业: {口径名: 百分比}}。"""
    out = {}
    for name, qty in rows:
        out[name] = {k: share_pct(qty, v) for k, v in denominators.items()}
    return out


def sum_shares(shares: Iterable) -> Decimal:
    total = Decimal("0")
    for s in shares:
        total += Decimal(str(s))
    return total


def implied_denominator(qty, pct) -> Decimal:
    """由「数量 + 给出的份额」反推隐含分母，用来定位错用分母的格子。"""
    p = Decimal(str(pct))
    if p == 0:
        return Decimal("0")
    return (Decimal(str(qty)) * Decimal(100) / p).quantize(Decimal("1"))


def recall_total(quantities: Iterable) -> int:
    return sum(int(q) for q in quantities)


def ranges_overlap(a: Tuple[str, str], b: Tuple[str, str]) -> bool:
    """两个闭区间 [start, end] 是否有交集（ISO 日期字符串可直接比大小）。"""
    a0, a1 = a
    b0, b1 = b
    return not (a1 < b0 or b1 < a0)


def find_overlaps(items: List[Tuple[str, Tuple[str, str]]]) -> List[Tuple[str, str]]:
    """返回互相重叠的 (名称A, 名称B) 列表（不看名称，纯区间判断）。"""
    hits = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            if ranges_overlap(items[i][1], items[j][1]):
                hits.append((items[i][0], items[j][0]))
    return hits


def duplicate_scopes(items: List[Tuple[str, Tuple[str, str]]]) -> List[Tuple[str, str]]:
    """召回重复计数判定：只有**同一车型**两条记录的生产区间重叠才算重复。

    不同车型的区间天然会重叠（都在 2023~2025 之间生产），那不是重复。
    """
    groups: Dict[str, List[Tuple[str, str]]] = {}
    for name, rng in items:
        groups.setdefault(name, []).append(rng)
    hits = []
    for name, rngs in groups.items():
        for i in range(len(rngs)):
            for j in range(i + 1, len(rngs)):
                if ranges_overlap(rngs[i], rngs[j]):
                    hits.append((name, name))
    return hits
