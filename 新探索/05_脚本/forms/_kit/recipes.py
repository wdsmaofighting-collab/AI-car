# -*- coding: utf-8 -*-
"""_kit.recipes —— 渲染 / 文案 / 自检的统一实现。

render 只有 5 个分支，对应 5 种版式；新增形态只要 pick 出对的版式参数。
"""
import json
import os

from core import config as C

from . import draw, theme
from . import check as check_mod


def _save(im, rec):
    name = rec.get("成图") or ("%s.png" % abs(hash(rec.get("标题", ""))))
    os.makedirs(C.IMGDIR, exist_ok=True)
    out = os.path.join(C.IMGDIR, name)
    theme.footer(im).save(out)
    # 行坐标 sidecar，供视频逐行动效对齐
    n = len(rec.get("rows") or [])
    if rec.get("版式") == "rank" and n:
        slots = draw.row_slots(n)
        meta = {"rows": [{"y0": int(a), "y1": int(b)} for a, b in slots]}
        with open(os.path.splitext(out)[0] + ".rows.json", "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False)
    return out


def render(form_id, rec, idx=0):
    im, d = theme.new_card()
    theme.header(d, im, rec["标题"], rec.get("副标"), rec.get("标签"))
    kind = rec.get("版式")
    if kind == "rank":
        draw.col_head(d, rec.get("cols", []), name=rec.get("名称列", "品牌 / 车系"))
        draw.rank_rows(im, d, rec.get("rows", []), rec.get("cols", []),
                       asset=rec.get("asset", "logo"),
                       meter=rec.get("meter"),
                       asset_kind=rec.get("asset_kind"),
                       sub_size=rec.get("sub_size", 19))
    elif kind == "rank2":
        draw.rank_rows2(im, d, rec.get("rows", []))
    elif kind == "vs":
        draw.vs_pair(im, d, rec.get("left") or {}, rec.get("right") or {})
    elif kind == "epair":
        draw.energy_pair(im, d, rec.get("left") or {}, rec.get("right") or {},
                         img_h=rec.get("img_h", 300))
    elif kind == "credit":
        draw.credit_panels(im, d, rec.get("left") or {}, rec.get("right") or {},
                           tip=rec.get("tip"), footer=rec.get("footer"))
    elif kind == "gpair":
        draw.group_pair(im, d, rec.get("left") or {}, rec.get("right") or {})
    elif kind == "gtree":
        draw.group_tree(im, d, rec.get("集团", ""), rec.get("品牌们", []))
    elif kind == "bar":
        draw.col_head(d, [{"w": 142, "label": rec.get("营收列名", "数值")}] + (rec.get("cols") or []),
                      name=rec.get("名称列", "集团"), name_x=116 if rec.get("asset") == "logo" else 44)
        draw.bar_h(im, d, rec.get("rows", []), val_fmt=rec.get("val_fmt"),
                   cols=rec.get("cols"), asset=rec.get("asset") == "logo",
                   max_bar=rec.get("max_bar", 340))
    elif kind == "series":
        draw.series_bar(im, d, rec.get("xs", []), rec.get("series", []),
                        brand=rec.get("brand"), head=rec.get("head"))
    elif kind == "brief":
        draw.brief(im, d, rec.get("rows", []))
    else:
        raise ValueError("未知版式：%s" % kind)
    theme.note_lines(d, rec.get("notes", []))
    return _save(im, rec)


def _wan(s):
    """数值转口播口径：196,494 → 19.6万；不足一万原样念。"""
    try:
        n = float(str(s).replace(",", "").replace("，", ""))
    except (TypeError, ValueError):
        return str(s or "")
    if n >= 10000:
        return "%.1f万" % (n / 10000.0)
    return ("%d" % n) if n == int(n) else ("%.1f" % n)


def _voice(rec):
    kind = rec.get("版式")
    head = "%s。%s。" % (rec["标题"], rec.get("副标") or "")
    if kind == "rank":
        lines = []
        for r in rec.get("rows", [])[:3]:
            name = (r.get("title") or "").replace("/", " ").split(" ")[0].strip()
            vals = "，".join(_wan(v) for v in r.get("vals", [])[:2] if v)
            lines.append("第%d，%s，%s" % (r.get("rank", 0), name, vals))
        return head + "。".join(lines) + "。完整榜单见图。"
    if kind == "rank2":
        # 大行卡：title 里常带一长串车系名（"斯巴鲁 森林人/力狮/傲虎…"），
        # 只念第一段（品牌或细分），再把主数值转成"万"，否则一条能念到 30 秒
        lines = []
        for r in rec.get("rows", [])[:3]:
            name = (r.get("title") or "").replace("/", " ").split(" ")[0].strip()
            v = (r.get("vals") or [""])[0]
            lines.append("第%d，%s，%s" % (r.get("rank", 0), name, _wan(v)))
        return head + "。".join(lines) + "。完整榜单见图。"
    if kind == "bar":
        top = rec.get("rows", [])[:3]

        def _bt(x):
            if isinstance(x, dict):
                return (x.get("name") or x.get("title") or "",
                        "{:,.0f}".format(x.get("value") or 0))
            return x[0], (x[2] if len(x) > 2 else "")

        return head + "。".join("%s，%s 亿" % _bt(t) for t in top) + "。"
    if kind == "vs":
        return head + "左侧%s，右侧%s，逐项对比见图。" % (
            (rec.get("left") or {}).get("head", ""), (rec.get("right") or {}).get("head", ""))
    if kind == "series":
        return head + "整体走势逐月抬升，2 月受春节影响为低点。"

    def _kv(d, key):
        for row in d.get("rows") or []:
            if row and row[0] == key:
                return row[1]
        return ""

    if kind == "epair":
        L, R = rec.get("left") or {}, rec.get("right") or {}
        return head + "%s 指导价 %s、%s；%s 指导价 %s、%s。逐项对比见图。" % (
            L.get("car", ""), _kv(L, "指导价"), _kv(L, "百公里电耗"),
            R.get("car", ""), _kv(R, "指导价"), _kv(R, "百公里电耗"))
    if kind == "gpair":
        L, R = rec.get("left") or {}, rec.get("right") or {}
        return head + "%s 在售 %s 款、%s 个品牌；%s 在售 %s 款、%s 个品牌。明细见图。" % (
            L.get("group", ""), L.get("total", ""), L.get("nbrand", ""),
            R.get("group", ""), R.get("total", ""), R.get("nbrand", ""))
    if kind == "gtree":
        return head + "%s 旗下 %d 个品牌的产品树，行高按在售车系数排。" % (
            rec.get("集团", ""), len(rec.get("品牌们") or []))
    if kind == "brief":
        ts = [(r.get("title") or "") for r in (rec.get("rows") or [])[:3]]
        ts = [t for t in ts if t]
        return head + ("%s。一共六条，都在这张图里。" % "、".join(ts) if ts else "")
    # 兜底：有结论句就念结论，没有就只说标题+副标，别硬凑，也别留两个句号
    tail = (rec.get("footer") or rec.get("tip") or "").strip(" 。；;，,")
    if tail and len(tail) > 6:
        return head + tail + "。"
    return head.rstrip("。") + "。"


def _desc(rec):
    tag = rec.get("标签") or "车市"
    return ("%s｜%s\n%s\n#AI评车 #%s #汽车数据" %
            (rec["标题"], rec.get("副标") or "", _voice(rec)[:120], tag.replace(" ", "")))


def copy(form_id, rec, idx=0):
    return {
        "标题": "%s｜%s" % (rec["标题"], rec.get("副标") or ""),
        "短标题": rec["标题"],
        "配音": _voice(rec),
        "描述": _desc(rec),
    }


def check(form_id, rec, prof=None):
    notes = [t for t, _ in (rec.get("notes") or [])]
    rows = rec.get("rows") or []
    texts = [rec.get("标题", ""), rec.get("副标", "")]
    if rec.get("版式") == "rank":
        return check_mod.run(rows, notes, min_rows=8, texts=texts)
    return check_mod.banned(texts) + check_mod.footprint(notes)


def video(form_id, rec, idx=0, force=False, bgm=None, mode=None):
    """成片入口：交给通用视频管线；未接通时返回可诊断结果，不抛错。"""
    try:
        from . import video_kit
        img = render(form_id, rec, idx)
        return video_kit.compose(img, copy(form_id, rec, idx), bgm=bgm, mode=mode, force=force)
    except Exception as e:  # pragma: no cover
        return {"ok": False, "reason": str(e), "form": form_id}