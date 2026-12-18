# -*- coding: utf-8 -*-
"""_kit.recipes —— 渲染 / 文案 / 自检的统一实现。

render 只有 5 个分支，对应 5 种版式；新增形态只要 pick 出对的版式参数。
"""
import json
import os

from core import config as C
from core.paths import image_dir, open_image_target

from . import draw, theme
from . import check as check_mod
from . import voice


def _save(im, rec, imgdir=None):
    name = rec.get("成图") or ("%s.png" % abs(hash(rec.get("标题", ""))))
    # 目标目录来自任务作用域（显式 imgdir 优先）；O_EXCL 独占创建，已存在即 fail closed，
    # 不存在"先检查再写"的竞争窗口。
    with open_image_target(imgdir or image_dir(), name) as (out, fp):
        theme.footer(im).save(fp, format="PNG")
    # 行坐标 sidecar，供视频逐行动效对齐
    n = len(rec.get("rows") or [])
    if rec.get("版式") == "rank" and n:
        slots = draw.row_slots(n)
        meta = {"rows": [{"y0": int(a), "y1": int(b)} for a, b in slots]}
        with open(os.path.splitext(out)[0] + ".rows.json", "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False)
    return out


def render(form_id, rec, idx=0, imgdir=None):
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
    return _save(im, rec, imgdir)


def _voice(rec, form_id=""):
    """口播：交给 voice 模块按形态出钩子（见 voice.py）。

    这里只做兼容——没有 form_id 的旧调用按版式兜底，不再念"第1第2第3"。
    """
    return voice.speak(form_id, rec)


def _desc(rec, form_id=""):
    return voice.describe(form_id, rec)


def copy(form_id, rec, idx=0):
    return {
        "标题": "%s｜%s" % (rec["标题"], rec.get("副标") or ""),
        "短标题": rec["标题"],
        "配音": voice.speak(form_id, rec),
        "描述": voice.describe(form_id, rec),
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
        # 片头必须先静置完整卡：视频号取首帧当缩略图，漏传 card_lead 会截出纯色底
        # （2026-12-12 实测 7 条专题片首帧 std=0.0，根因就是这里没传、默认 0.0）
        res = video_kit.compose(img, copy(form_id, rec, idx), bgm=bgm, mode=mode,
                                force=force, form_id=form_id, idx=idx,
                                card_lead=getattr(C, "CARD_LEAD", 0.3))
        # api/pipeline 按 res["out"] 取产物名，统一在这里对齐，别让每个调用方各写一遍
        if isinstance(res, dict) and res.get("ok"):
            res.setdefault("out", res.get("mp4"))
        return res
    except Exception as e:  # pragma: no cover
        return {"ok": False, "reason": str(e), "form": form_id}