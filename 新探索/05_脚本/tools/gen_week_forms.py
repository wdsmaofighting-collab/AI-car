# -*- coding: utf-8 -*-
"""按下周排期：17 形态混排进 7 天 21 槽，产出可直接出图的台账。

背景：老 `gen_next_schedule.py` 只会排 21 条 compare，导致一周 rank 占 14 条、
12 个专题形态一条不上（本周 12-07~12-13 就是这个形状，也是同质化的直接来源）。
这个入口按 catalog 里的形态清单重新分槽：

    日更 14 条   compare 4 / single 3 / rank 3 / review_rank 2 / corp_rank 2
    专题 7 条    industry_brief 1 / recall_rank 1 / brand_sales 1 / segment_rank 1
                export_brand 1 / region_export 1 / group_series 1

分槽原则（都写进 PLAN 里，改动只改这张表）：
1. 同形态一天最多 1 条；rank 从「价位×能源 7 组」换成「级别 3 子项」，
   因为 7 组上周已用满，再排必撞题。
2. 专题只排时效最紧的 7 个（阈值 ≤35 天）；年/季形态（双积分、营收、保值率）
   不占周内槽位，按月单独排。
3. 每条都走各形态自己的 plan.fill_rows，产出的就是完整台账行（含 rows_ref、
   成图、素材、文案），出图出片链路可直接吃，不需要二次补数。

用法：
    python tools/gen_week_forms.py --dry      # 只打印分槽与取数结果
    python tools/gen_week_forms.py            # 写台账 CSV + MD（旧文件自动备份）
    python tools/gen_week_forms.py --start 2026-12-21
"""
import argparse
import collections
import csv
import datetime
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
sys.path.insert(0, SCRIPTS)

import forms  # noqa: E402
import gen_next_schedule as G  # noqa: E402
from forms._kit import catalog, picks, voice  # noqa: E402

WEEKDAY = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

# 数据月份：12 月未出，榜单统一取 11 月
DATA_MONTH = "202611"

# ---------------------------------------------------------------- 21 槽分槽表
# (日偏移, 时点, 形态, ctx)   ctx 会原样传给对应插件的 fill_rows / pick_week
PLAN = [
    # 用户要求：原本排在周日 07:00 的级别·MPV 榜提到周一 07:00，本周车市快讯顺延到周日
    (0, "07:00", "rank", {"sub_idx": 2}),
    (0, "11:00", "single", {}),
    (0, "19:00", "compare", {"slot_mode": "E"}),
    (1, "07:00", "rank", {"sub_idx": 0}),
    (1, "11:00", "review_rank", {"mode": "综合"}),
    (1, "19:00", "compare", {"slot_mode": "A"}),
    (2, "07:00", "recall_rank", {}),
    (2, "11:00", "corp_rank", {"cut": "overview"}),
    (2, "19:00", "single", {}),
    (3, "07:00", "brand_sales", {}),
    (3, "11:00", "segment_rank", {}),
    (3, "19:00", "compare", {"slot_mode": "C"}),
    (4, "07:00", "rank", {"sub_idx": 1}),
    (4, "11:00", "export_brand", {}),
    (4, "19:00", "single", {}),
    (5, "07:00", "region_export", {}),
    (5, "11:00", "corp_rank", {"cut": "branches:吉利控股"}),
    (5, "19:00", "compare", {"slot_mode": "E"}),
    (6, "07:00", "industry_brief", {}),
    (6, "11:00", "review_rank", {"mode": "主动安全"}),
    (6, "19:00", "group_series", {}),
]


def _week_dates(start):
    d0 = datetime.date.fromisoformat(start)
    if d0.weekday() != 0:
        raise SystemExit("--start 必须是周一")
    return [(d0 + datetime.timedelta(days=i)).isoformat() for i in range(7)], d0


def _slot(dates, off, tm, fid, no):
    return {
        "槽位": {"07:00": 1, "11:00": 2, "19:00": 3}[tm],
        "日期": dates[off], "星期": WEEKDAY[off], "时点": tm,
        "编号": str(no), "形态": fid,
    }


def _compare_pool(dates):
    """借老排期引擎的选题/文案能力造 21 条对比行，再按天取用。"""
    G.set_week(dates[0], out_csv=os.devnull, out_md=os.devnull, label="", img_sub=None)
    cars = G.load_master()
    pools = G.load_pool()
    return G.build(pools[0], pools[1], pools[2], pools[3], cars)


def _pick_compare(by_day, days, mode):
    """按天从池里挑一条指定对比方式的对比行；没有就退到同族其他方式。"""
    order = {"E": ["E"], "A": ["A", "C", "G", "D"], "C": ["C", "A", "D", "G"]}[mode]
    for d in days:
        for r in by_day.get(d, []):
            if r.get("对比方式") in order:
                return r
    return None


def _safe(s):
    """文件名安全化：去掉路径非法字符与空格。"""
    return re.sub(r'[\\/:*?"<>|\s]+', "", str(s or "")).strip() or "x"


def _naming(rows):
    """统一命名：成图按「台账里的真实日期+时点」，成片按「日期_时点_短标题_8s」。

    对比行的成图是选题池预先算好的（里面的时点常是 11:00），
    不按台账重写会出现「19:00 的片子套着 11:00 的图片名」，发布时对不上号。
    """
    for i, r in enumerate(rows, 1):
        r["编号"] = str(i)
        form = r.get("形态", "x")
        mmdd = (r.get("日期") or "").replace("-", "")[4:]
        hhmm = (r.get("时点") or "").replace(":", "")
        if form == "compare":
            mode = (r.get("对比方式") or "").upper()
            cars = "vs".join([x for x in (r.get("车A"), r.get("车B"), r.get("车C")) if x][:3])
            r["成图"] = _safe("%s_%s_%s_%s.png" % (mmdd, hhmm, mode, cars))
        elif not r.get("成图"):
            r["成图"] = _safe("%s_%s_%s.png" % (form, mmdd, hhmm))
        st = _safe(r.get("短标题") or r.get("标题") or form)
        r["视频文件名"] = "%s_%s_%s_8s.mp4" % (r.get("日期"), hhmm, st)
    return rows


def build_plan(start, dry=False):
    dates, _d0 = _week_dates(start)
    pool = _compare_pool(dates)
    by_day = collections.defaultdict(list)
    for r in pool:
        by_day[r["日期"]].append(r)

    # compare 的四天：与 PLAN 里 compare 落位一致
    cmp_days, want = [], []
    for off, tm, fid, ctx in PLAN:
        if fid == "compare":
            cmp_days.append(dates[off])
            want.append(ctx.get("slot_mode", "A"))
    cmps = {}
    for d, m in zip(cmp_days, want):
        r = _pick_compare(by_day, [d], m)
        if r:
            cmps[d] = (m, r)

    # 按形态归组：批量形态一次 fill_rows（used 自动累积，车不撞），单条形态逐条造
    # rank 不再批量：它的 sub_idx 要能按 PLAN 显式指定（MPV 已提到周一）
    BATCH = {"compare", "single"}
    buckets = collections.defaultdict(list)
    for off, tm, fid, ctx in PLAN:
        buckets[fid].append((off, tm, ctx))

    rows = []
    for fid, items in buckets.items():
        plugin = forms.get_form(fid)
        if fid in picks.PICKS:
            label, recs = picks.pick(fid)
            for off, tm, ctx in items[:1]:
                rec = dict(recs[0])
                rec.update({"日期": dates[off], "星期": WEEKDAY[off], "时点": tm,
                            "形态": fid, "状态": "待生产", "编号": "1",
                            "配音": voice.speak(fid, rec),
                            "描述": voice.describe(fid, rec),
                            "短标题": rec.get("短标题") or rec.get("标题") or "",
                            "槽位": {"07:00": 1, "11:00": 2, "19:00": 3}[tm]})
                rows.append(rec)
            continue
        if fid == "compare":
            for off, tm, ctx in items:
                d = dates[off]
                if d not in cmps:
                    print("  ! compare %s 无可用池行" % d)
                    continue
                _m, src = cmps[d]
                rec = dict(src)
                rec.update({"日期": d, "星期": WEEKDAY[off], "时点": tm, "形态": fid,
                            "状态": "待生产", "编号": "1",
                            "槽位": {"07:00": 1, "11:00": 2, "19:00": 3}[tm]})
                # 对比行的口播来自选题池，句式更带结论；只做字数与句末收口
                rec["配音"] = voice.normalize(rec.get("配音") or "") or voice.speak(fid, rec)
                if not rec.get("描述"):
                    rec["描述"] = voice.describe(fid, rec)
                rows.append(rec)
            continue
        if fid in BATCH:
            slots = [_slot(dates, off, tm, fid, i + 1) for i, (off, tm, _c) in enumerate(items)]
            ctx = {"month": DATA_MONTH, "mode": "level"} if fid == "rank" else {}
            plugin.fill_rows(rows, slots, ctx, set())
            continue
        # single 之外的日更（review_rank / corp_rank / rank）与专题一样逐条造，因为 ctx 逐条不同
        for off, tm, ctx in items:
            ctx2 = dict(ctx)
            if fid == "rank":
                ctx2.setdefault("month", DATA_MONTH)
                ctx2.setdefault("mode", "level")
            got = []
            plugin.fill_rows(got, [_slot(dates, off, tm, fid, 1)], ctx2, set())
            rows.extend(got)

    rows.sort(key=lambda r: (r.get("日期", ""), r.get("时点", "")))
    return _naming(rows)


def validate(rows):
    """能不能直接做视频：数据行非空 + 文案齐全 + 成图名唯一。"""
    probs = []
    seen_img = set()
    for r in rows:
        tag = "%s %s %s" % (r.get("日期"), r.get("时点"), r.get("形态"))
        fid0 = r.get("形态")
        if fid0 == "compare":
            n, need = (3 if r.get("车C") else 2), 2
        elif fid0 == "single":                       # 单车形态，一台车就是完整的一条
            n, need = (1 if r.get("车A") else 0), 1
        else:
            n, need = len(r.get("rows") or r.get("items") or []), 2
        if n < need:
            probs.append("%s：数据行 %d（不足 %d）" % (tag, n, need))
        if not (r.get("标题") or r.get("短标题")):
            probs.append("%s：缺标题" % tag)
        if not r.get("配音"):
            probs.append("%s：缺口播" % tag)
        if len(r.get("配音") or "") > 40:
            probs.append("%s：口播 %d 字（超 40）" % (tag, len(r["配音"])))
        img = r.get("成图")
        if img in seen_img:
            probs.append("%s：成图重名 %s" % (tag, img))
        seen_img.add(img)
    modes = collections.Counter(r.get("形态") for r in rows)
    for fid, c in modes.items():
        limit = 4 if fid in ("compare", "single", "rank", "review_rank", "corp_rank") else 1
        if c > limit:
            probs.append("形态 %s 一周 %d 条（上限 %d）" % (fid, c, limit))
    days = collections.Counter(r.get("日期") for r in rows)
    for fid in modes:
        for d, _ in days.items():
            k = sum(1 for r in rows if r.get("日期") == d and r.get("形态") == fid)
            if k > 1:
                probs.append("%s 在 %s 出现 %d 条（同日同形态）" % (fid, d, k))
    return probs


def to_md(rows, span, probs):
    cnt = collections.Counter(r.get("形态") for r in rows)
    out = ["# 下周排期 · %s（%d 条）\n" % (span, len(rows)),
           "形态分布：" + "、".join("%s %d" % (catalog.BY_ID[k]["label"] if k in catalog.BY_ID else k, v)
                                for k, v in cnt.most_common()) + "\n",
           "| 日期 | 星期 | 时点 | 形态 | 数据 | 标题 | 口播 |",
           "|---|---|---|---|---|---:|---|"]
    for r in rows:
        fid = r.get("形态", "")
        if fid == "compare":
            n = 3 if r.get("车C") else 2
        elif fid == "single":
            n = 1 if r.get("车A") else 0
        else:
            n = len(r.get("rows") or r.get("items") or [])
        out.append("| %s | %s | %s | %s%s | %d | %s | %s |"
                   % (r.get("日期"), r.get("星期"), r.get("时点"),
                      catalog.BY_ID[fid]["tier"] if fid in catalog.BY_ID else "",
                      catalog.BY_ID[fid]["label"] if fid in catalog.BY_ID else fid,
                      n, (r.get("短标题") or r.get("标题") or "")[:20], (r.get("配音") or "")[:44]))
    if probs:
        out.append("\n## 未通过项\n")
        for p in probs:
            out.append("- " + p)
    else:
        out.append("\n## 校验：全部通过（数据行够、文案齐、无同日同形态、无重名成图）\n")
    return "\n".join(out)


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2026-12-14", help="该周周一")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()

    rows = build_plan(a.start, a.dry)
    probs = validate(rows)
    dates, d0 = _week_dates(a.start)
    span = "%s至%s" % (dates[0], (d0 + datetime.timedelta(days=6)).strftime("%m-%d"))
    md = to_md(rows, span, probs)
    print(md)

    if a.dry:
        print("\n--dry：不写台账")
        return 0 if not probs else 1

    fields = []
    for r in rows:
        for k in r.keys():
            if k not in fields:
                fields.append(k)
    out = os.path.join(catalog.BASE, "02_参数库", "排期台账_%s.csv" % span)
    if os.path.exists(out):
        bak = out.replace(".csv", "_旧_%s.csv" % datetime.datetime.now().strftime("%Y%m%d_%H%M"))
        shutil.copy2(out, bak)
        print("旧台账已备份：%s" % os.path.basename(bak))
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            rr = {k: (json.dumps(r[k], ensure_ascii=False) if isinstance(r.get(k), (list, dict)) else r.get(k, ""))
                  for k in fields}
            w.writerow(rr)
    mdpath = os.path.join(catalog.BASE, "06_文档", "排期_%s.md" % span)
    os.makedirs(os.path.dirname(mdpath), exist_ok=True)
    with open(mdpath, "w", encoding="utf-8") as f:
        f.write(md)
    print("\n台账：%s（%d 条 / %d 字段）" % (out, len(rows), len(fields)))
    print("文档：%s" % mdpath)
    return 0 if not probs else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
