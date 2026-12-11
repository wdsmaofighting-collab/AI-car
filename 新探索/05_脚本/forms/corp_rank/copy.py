# -*- coding: utf-8 -*-
"""corp_rank 文案：标题 / 短标题 / 口播 / 话题。

口径：口播只念主体 + 在售款数（≤30 字），不逐款念车名；
标题/副标/口播/卡面禁止出现销量/规模/产销/卖了/台 等字样（铁律 58/60）。
"""
import re

from forms._kit import voice as V
from forms.corp_rank import snapshot

MAXVO = 30


def _clean_name(t):
    """标题/短标题用：只留中文/数字/字母，去空格与标点。"""
    return "".join(ch for ch in (t or "") if ("\u4e00" <= ch <= "\u9fff" or ch.isdigit() or ch.isalpha()))


def _clean_tag(v):
    """话题清洗：去空格，中英混排优先取中文段（AITO 问界 → 问界）。"""
    v = (v or "").strip()
    parts = [p for p in v.split() if p]
    if not parts:
        return ""
    zh = [p for p in parts if re.search(r"[\u4e00-\u9fff]", p)]
    return (zh[0] if zh else parts[-1]).replace(" ", "")


def _fit(voice, fallback):
    """口播超 30 字换兜底短句，不硬切出残句。"""
    return voice if len(voice) <= MAXVO else fallback


def compose_copy(rec, idx):
    data = snapshot.resolve(rec)
    rows, items = data["rows"], data["items"]
    kind = rec.get("卡型")
    subject = _clean_name(rec.get("主体名") or "")

    if kind == "detail":
        n = len(items)
        vo_pool = [
            "%s 在售 %d 款车型，见画面。" % (subject, n),
            "%s 目前在售 %d 款，一起盘点。" % (subject, n),
            "盘点 %s 在售的 %d 款车型。" % (subject, n),
        ]
        legacy = _fit(vo_pool[idx % len(vo_pool)], "%s 在售车型见画面。" % subject)
        title = "%s在售车型全览" % subject
        tags = [subject, "在售车型", "车系盘点"]
        short = (subject + "在售车型")[:16]
    elif kind == "branches":
        total = sum(b["count"] for b in rows)
        voice_pool = [
            "%s 共 %d 款车，%d 个子品牌。" % (subject, total, len(rows)),
            "%s 布局 %d 个子品牌，在售 %d 款。" % (subject, len(rows), total),
            "看 %s 旗下各子品牌车型布局。" % subject,
        ]
        legacy = _fit(voice_pool[idx % len(voice_pool)], "%s 品牌布局见画面。" % subject)
        title = "%s品牌布局" % subject
        tags = [subject, "品牌布局", "车系盘点"]
        short = (subject + "品牌布局")[:16]
    else:
        if len(rows) >= 2:
            a, b = rows[0]["corp"], rows[1]["corp"]
            ca = rows[0]["series_count"]
            vo_pool = [
                "各品牌车系盘点，%s 在售 %d 款第一，%s 第二。" % (a, ca, b),
                "%s 在售款数领先，%s 紧随其后。" % (a, b),
                "车系盘点，%s 排第一，%s 排第二。" % (a, b),
            ]
        elif rows:
            a = rows[0]["corp"]
            vo_pool = ["车系盘点，%s 上榜。" % a]
        else:
            vo_pool = ["本期上榜品牌见画面。"]
        legacy = _fit(vo_pool[idx % len(vo_pool)], "各品牌车系盘点，见画面。")
        title = "各品牌在售车系盘点"
        tags = ["车系盘点", "在售车款"] + [r["corp"] for r in rows[:2]]
        short = title[:16]

    # 新文案由 _kit.voice 的 corp_rank 钩子生成；legacy 仅回退用
    voice = V.speak("corp_rank", rec, legacy=legacy)

    # 话题去空格/取中文段，去重保序，落 2~3 个
    seen, clean_tags = set(), []
    for t in tags:
        t = _clean_tag(t)
        if t and t not in seen:
            seen.add(t)
            clean_tags.append(t)
    tags = clean_tags[:3]
    if len(short) < 6:
        short = (short + "盘点")[:16]
    desc = V.caption(voice, tags, "车系数量口径 · 逐款看图")
    return {"标题": title, "短标题": short, "配音": voice, "描述": desc}
