# -*- coding: utf-8 -*-
"""corp_rank 专属自检（通用项由 core.gate 统一跑）。

口径闸：禁销量/规模/产销词；行数/款数落在版式区间；主体名/明细非空；缺值留 —。
单条文案长度/标点/话题数量对齐现役 validate 闸门；跨条扎堆由编排层相似度自检。
"""
import re

from forms.corp_rank import snapshot

# 禁词：本形态主指标为在售车系数，不等于销量，卡面/文案不得出现规模类表述
MAX_CELLS = 12
FORBIDDEN = ["销量", "产销", "规模", "卖了", "台", "辆", "排行第一的销量"]

# 各卡型版式区间：(最小条数, 最大条数, 说明)
LIMITS = {
    "overview": (5, 10, "总览榜 5~10 行"),
    "branches": (1, 20, "分层卡 1~20 个子品牌"),
    "detail": (1, 12, "车型卡每页 1~12 款"),
}


def _bad_punct(text):
    return [ch for ch in str(text or "")
            if not ("\u4e00" <= ch <= "\u9fff" or ch.isdigit() or ch.isalpha() or ch == " ")]


def check(rec, prof=None):
    problems = []
    data = snapshot.resolve(rec)
    rows, items = data["rows"], data["items"]
    kind = rec.get("卡型")

    # 1. 禁词扫描：标题 / 配音 / 描述 / 短标题
    for field in ("标题", "配音", "描述", "短标题"):
        text = str(rec.get(field) or "")
        for w in FORBIDDEN:
            if w in text:
                problems.append("文案含禁词「%s」：%s" % (w, field))

    # 1b. 单条文案闸门（对齐现役 validate）：长度 / 标点 / 话题数量 / 小数价
    title = str(rec.get("标题") or "")
    short = str(rec.get("短标题") or "")
    voice = str(rec.get("配音") or "")
    if len(title) > 20:
        problems.append("标题超20字(%d)：%s" % (len(title), title))
    if _bad_punct(title):
        problems.append("标题含标点：%s" % "".join(_bad_punct(title)))
    if not (6 <= len(short) <= 16):
        problems.append("短标题%d字超范围：%s" % (len(short), short))
    if _bad_punct(short):
        problems.append("短标题含标点：%s" % "".join(_bad_punct(short)))
    if len(voice) > 30:
        problems.append("配音%d字超30：%s" % (len(voice), voice))
    if re.search(r"\d+\.\d+\s*万", voice):
        problems.append("配音含小数价格：%s" % voice)
    tags = [t for t in str(rec.get("描述") or "").split("#")[1:] if t.strip()]
    if not (2 <= len(tags) <= 3):
        problems.append("话题%d个(要求2~3)" % len(tags))

    # 2. 版式条数区间（车型卡按当前页条数）
    lo, hi, desc = LIMITS.get(kind, (1, 12, "明细"))
    if kind == "detail":
        page = int(rec.get("页码", 1))
        start = (page - 1) * MAX_CELLS
        n = len(items[start:start + MAX_CELLS])
    else:
        n = len(rows)
    if not (lo <= n <= hi):
        problems.append("%s，实际 %d 条" % (desc, n))

    # 3. 缺值 / 空明细
    if not rec.get("主体名") and not rec.get("标题"):
        problems.append("缺少主体名/标题")
    if kind == "detail" and not items:
        problems.append("车型明细为空")
    if kind in ("overview", "branches") and not rows:
        problems.append("榜单行为空")

    # 4. 明细缺值留 —，不得编价格/能源（铁律 58/60）
    for it in items:
        if it.get("price") is None:
            continue
        if not isinstance(it.get("price"), (int, float)):
            problems.append("价格字段非数值：%s" % it.get("name"))
    return problems
