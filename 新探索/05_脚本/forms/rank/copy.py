# -*- coding: utf-8 -*-
"""销量榜文案：榜题 / 口播（只点冠亚军）/ 话题标签（铁律 70）。"""
from forms._kit import voice as V
from forms.rank import snapshot


def _cn(n):
    """销量口语化：12345 → 1万2千3。"""
    n = int(n or 0)
    if n >= 10000:
        w, k = n // 10000, (n % 10000) // 1000
        return "%d万%d千" % (w, k) if k else "%d万" % w
    return str(n)


def compose_copy(rec, idx):
    """返回 标题 / 短标题 / 配音 / 描述。

    rec 需含：维度标签 label、榜单行 rows（前两名用于口播）。
    """
    rows = snapshot.resolve_rows(rec)
    label = rec.get("维度标签") or (rec.get("标题") or "销量榜").replace("销量榜", "").strip() or "销量榜"
    head = "%s销量榜" % label

    if len(rows) >= 2:
        a, b = rows[0]["series_name"], rows[1]["series_name"]
        cnt = _cn(rows[0]["count"])
        vo = [
            "%s榜，%s卖了%s台第一，%s第二。" % (label, a, cnt, b),
            "%s销量前两名：%s领跑，%s紧随其后。" % (label, a, b),
            "看%s榜，%s拿了头名，%s排第二。" % (label, a, b),
        ]
        legacy = vo[idx % len(vo)]
    elif rows:
        a = rows[0]["series_name"]
        legacy = "%s榜，%s卖了%s台第一。" % (label, a, _cn(rows[0]["count"]))
    else:
        legacy = "%s榜，本期上榜车型见画面。" % label

    # 新文案由 _kit.voice 的 rank 钩子生成（差值/反差开头）；legacy 仅回退用
    voice = V.speak("rank", rec, legacy=legacy)

    title = head
    # 平台短标题/话题不支持间隔号等特殊字符，发布前清洗
    short = label[:16].replace("·", "")
    tags = [label, rows[0]["series_name"]] if rows else [label]
    tags = [t.replace("·", "") for t in tags if t]
    desc = V.caption(voice, tags, "第三方零售口径 · 完整排名看图")
    return {"标题": title, "短标题": short, "配音": voice, "描述": desc}
