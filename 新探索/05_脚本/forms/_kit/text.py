# -*- coding: utf-8 -*-
"""_kit.text —— 数值与文案格式化，统一口径写法。

所有形态共用同一套"万/亿""涨跌""口径"表述，避免各插件各写一套。
"""
from .theme import DOWN, SUB, UP

BANNED_WORDS = ("最强", "第一品牌", "绝对", "永不自燃", "吊打", "碾压", "完爆", "史上最")


def wan(v, digits=1):
    """数值 → 万/亿，用于大数展示。"""
    if v is None:
        return "—"
    v = float(v)
    if abs(v) >= 1e8:
        return "%.2f亿" % (v / 1e8)
    if abs(v) >= 1e4:
        return ("%." + str(digits) + "f万") % (v / 1e4)
    if abs(v) >= 1e3:
        return "%.2f万" % (v / 1e4)
    return "{:,.0f}".format(v)


def pct(v, digits=1, signed=True):
    if v is None:
        return "—"
    s = ("%+." if signed else "%.") + str(digits) + "f%%"
    return s % float(v)


def tone(v, up_color=UP, down_color=DOWN):
    """涨用暖色、跌用青绿；零或空用灰。"""
    if v is None or v == 0:
        return SUB
    return up_color if v > 0 else down_color


def ratio(a, b):
    if not b:
        return None
    return round(a / b * 100, 1)


def cut_title(s, n=26):
    s = (s or "").strip()
    return s if len(s) <= n else s[: n - 1] + "…"


def caption(lines):
    """口径行：统一以"数据源"开头，末尾固定制图署名。"""
    out = list(lines)
    out.append("数据经本地台账核算，转载注明来源")
    return out