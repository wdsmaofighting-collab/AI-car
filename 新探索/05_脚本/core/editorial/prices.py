# -*- coding: utf-8 -*-
"""选题引擎的价格单位解析。

总表里的指导价有两种写法（2026-12-18 实测 3212 行）：
- `7.18万`      —— 3130 行，正常
- `预售 -`      —— 68 行，未上市无价格，必须当缺失剔除
- `预售 30.98万` —— 12 行，仍未上市，同样剔除
- `-`           —— 1 行

价格一律以「万元」为内部单位，用 Decimal 存，禁止 float：
0.01 万的误差在「同价」判定里会把两台车错配成一对。
"""
import re
from decimal import Decimal

_WAN_RE = re.compile(r"^(?P<num>\d+(?:\.\d+)?)\s*(?P<unit>万元|万|元)?$")
_PRESALE_HINT = ("预售", "未上市", "待上市")


def price_unit_state(text):
    """价格单位状态：`wan` / `yuan` / `ambiguous` / `missing`。

    009-R1 新增：`71800`、`7.18` 这种没有单位的写法一律算 ambiguous。
    「7.18 是万还是元」在总表里无法自证，选题引擎不允许猜。
    """
    if text is None:
        return "missing"
    s = str(text).strip().replace(" ", "")
    if not s or s == "-":
        return "missing"
    for hint in _PRESALE_HINT:
        if hint in s:
            return "missing"
    s = s.replace("起", "")
    if not _WAN_RE.match(s):
        return "missing"
    if "万" in s:
        return "wan"
    if "元" in s:
        return "yuan"
    return "ambiguous"


def parse_price_wan(text):
    """把总表价格列解析成「万元」的 Decimal；不可用返回 None。

    >>> parse_price_wan("7.18万")
    Decimal('7.18')
    >>> parse_price_wan("71800元")
    Decimal('7.18')
    >>> parse_price_wan("预售 -") is None
    True
    """
    if text is None:
        return None
    s = str(text).strip().replace(" ", "")
    if not s or s == "-":
        return None
    for hint in _PRESALE_HINT:
        if hint in s:
            return None
    s = s.replace("起", "")
    m = _WAN_RE.match(s)
    if not m:
        return None
    val = Decimal(m.group("num"))
    unit = m.group("unit") or ""
    if unit == "元":
        val = (val / Decimal("10000")).quantize(Decimal("0.0001"))
    elif unit == "" and val > Decimal("1000"):
        # 无单位但数值很大：按「元」兜底，避免把 71800 当成 71800 万
        val = (val / Decimal("10000")).quantize(Decimal("0.0001"))
    return val.quantize(Decimal("0.01"))


def price_yuan(wan):
    """万元 → 元（Decimal，保留 2 位）。"""
    if wan is None:
        return None
    return (Decimal(wan) * Decimal("10000")).quantize(Decimal("0.01"))


def wan_text(wan):
    """万元 → 展示文本（去掉多余的 .00）。"""
    if wan is None:
        return "-"
    d = Decimal(wan).quantize(Decimal("0.01"))
    if d == d.to_integral_value():
        return "%d万" % int(d)
    return "%s万" % format(d.normalize(), "f")
