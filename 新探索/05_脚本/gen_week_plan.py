# -*- coding: utf-8 -*-
"""三形态整周排期入口：每日一条对比 + 一条新车速览 + 一条销量榜（铁律 68）。

链路：
  1) 复用老链路选题/文案能力，挑 7 条成熟对比行作为 compare 池；
  2) 编排层 build_week 分槽 → 各插件选题 → 字段映射 → 文案回填；
  3) 规整成 27 列台账行，校验后落 CSV + MD。

榜单口径：单月 202610（11 月榜未发，回退最新单月），价位段×能源混搭，Top5，起售价归段。
旧对比成品留存本地备用，不进新台账、不删除、不发布。
"""
import argparse
import collections
import csv
import os
import re
import subprocess
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

import gen_next_schedule as G
from forms import get_form
from forms.week_plan import build_week, summarize

# 台账 27 列（顺序与老台账一致，下游出图/成片/清单/自检按列名消费）
FIELDS = [
    "周次", "日期", "星期", "时点", "编号", "热度", "对比方式",
    "车A", "车B", "车C", "品牌A", "品牌B", "品牌C", "级别", "价差",
    "标题", "短标题", "配音", "描述", "素材A", "素材B", "素材C",
    "成图", "视频文件名", "状态", "高端", "BGM",
]
# 形态专属附加列（下游兼容空值，不影响 27 列主口径）
EXTRA_FIELDS = ["形态", "维度标签", "切面", "rows_ref", "数据月份", "数据批次", "数据来源",
                 "上市时间", "能源类型", "price", "file"]


def _norm_car(x):
    return re.sub(r"[\s.\-·()（）]", "", str(x or "")).lower()


def _pick_compare_pool(old_rows, n=7, excluded_norm=None):
    """从老链路选题里挑 n 条对比：三车 E 优先，再补两车 A/C/G；周内车系不撞。

    excluded_norm：上一周已用车系（归一化），本周对比避让，避免跨周同车重复。
    """
    excluded_norm = excluded_norm or set()
    e = [r for r in old_rows if r["对比方式"] == "E"]
    ag = [r for r in old_rows if r["对比方式"] in ("A", "C", "G")]
    pool, used = [], set()

    def _hit(rs):
        cs = [c for c in (rs.get("车A"), rs.get("车B"), rs.get("车C")) if c]
        return any(_norm_car(c) in excluded_norm for c in cs)

    def _take(rs):
        for r in rs:
            cs = [c for c in (r.get("车A"), r.get("车B"), r.get("车C")) if c]
            if any(c in used for c in cs):
                continue
            if _hit(r):
                continue
            pool.append(r)
            used.update(cs)
            return True
        return False

    for _ in range(3):
        _take(e)
    while len(pool) < n:
        if not _take(ag) and not _take(e):
            break
    return pool


def _week_used(hist_raw, pool):
    """本周选题避让集合：上周已用车系 + 本周对比已用车系，供单车速览排除。"""
    used = set(hist_raw)
    for r in pool:
        for k in ("车A", "车B", "车C"):
            v = (r.get(k) or "").strip()
            if v:
                used.add(v)
    return used


def _load_history_used(next_path):
    """读最近一周正式台账，返回 (原始车名集合, 归一化车名集合)，供跨周避让。"""
    d = os.path.join(G.C.BASE, "02_参数库")
    raw, norm = set(), set()
    if not os.path.isdir(d):
        return raw, norm
    cands = []
    for fn in os.listdir(d):
        if not fn.startswith("排期台账_") or not fn.endswith(".csv"):
            continue
        if "_旧_" in fn or fn == os.path.basename(next_path):
            continue
        cands.append(os.path.join(d, fn))
    def _file_date(p):
        m = re.match(r"排期台账_(\d{4}-\d{2}-\d{2})", os.path.basename(p))
        return m.group(1) if m else ""

    cands.sort(key=_file_date)  # 无日期别名文件排最后，日期台账按时间升序
    for p in cands[-1:]:  # 只避让最近一周，避免候选被历史抽干
        try:
            for r in csv.DictReader(open(p, encoding="utf-8-sig")):
                for k in ("车A", "车B", "车C"):
                    v = (r.get(k) or "").strip()
                    if v:
                        raw.add(v)
                        norm.add(_norm_car(v))
        except Exception:  # noqa: BLE001
            continue
    return raw, norm


def _filenames(rec):
    """按新槽位日期时点重算成图与成片文件名；rank/single 成图沿用编排层结果。

    成图前缀口径与绘制层一致：MM-DD 带横杠（12-07_...），不要去掉横杠。
    """
    mode = rec["对比方式"]
    day = rec["日期"][5:]
    hhmm = rec["时点"].replace(":", "")
    if mode == "E":
        img = "%s_%s_E_%svs%svs%s.png" % (day, hhmm, rec["车A"], rec["车B"], rec["车C"])
    elif mode in ("A", "C", "G"):
        img = "%s_%s_%s_%svs%s.png" % (day, hhmm, mode, rec["车A"], rec["车B"])
    else:
        img = rec.get("成图", "")
    video = "%s_%s_%s_%s_8s.mp4" % (
        rec["日期"], hhmm, mode.upper(), (rec["短标题"] or "对比").replace(" ", ""))
    return img, video


def _normalize(rows):
    """编排行 → 台账行：补周次/热度/成图/视频文件名，规整空值。"""
    out = []
    for rec in rows:
        mode = rec.get("形态")
        if mode == "compare":
            rec["对比方式"] = rec.get("对比方式") or "A"
        elif mode == "rank":
            rec["对比方式"] = "rank"
        elif mode == "single":
            rec["对比方式"] = "single"
        elif mode == "review_rank":
            rec["对比方式"] = "review"
        elif mode == "corp_rank":
            rec["对比方式"] = "corp"
        img, video = _filenames(rec)
        rec["成图"] = img
        rec["视频文件名"] = video
        rec.setdefault("周次", G.WK_LABEL)
        rec.setdefault("热度", "—")
        rec.setdefault("状态", "待生产")
        out.append(rec)
    return out


def _validate_compare(rows):
    """对比行走老文案校验；rank/single 走各自插件 check。"""
    probs = []
    compare = [r for r in rows if r["对比方式"] in ("A", "C", "G", "E")]
    probs += G.validate(compare)
    for r in rows:
        form_id = r.get("形态") or {"rank": "rank", "single": "single",
                                   "review": "review_rank"}.get(r["对比方式"])
        if form_id:
            try:
                probs += get_form(form_id).check(r, None)
            except Exception as e:  # noqa: BLE001
                probs.append("%s %s 自检异常：%r" % (r["日期"], r["时点"], e))
    # 标题/配音扎堆、套话、标签重复只在对比池内统计；跨形态撞名不算同质化
    probs += G.similarity_check(compare)
    # 集团榜内部多条（总览/分层/车型卡）同形态扎堆自检
    corp = [r for r in rows if r.get("形态") == "corp_rank"]
    probs += G.similarity_check(corp)
    return probs


def main():
    ap = argparse.ArgumentParser(description="三形态整周排期（对比+新车+榜单）")
    ap.add_argument("--start", required=True, help="该周周一 YYYY-MM-DD")
    ap.add_argument("--month", default="202610", help="榜单数据月份，默认 202610")
    ap.add_argument("--pool-n", type=int, default=7, help="本周对比条数，默认 7")
    ap.add_argument("--dry", action="store_true", help="不写台账，只打印")
    ap.add_argument("--out", help="台账 CSV 路径")
    ap.add_argument("--md", help="MD 输出路径")
    ap.add_argument("--label", default="", help="周次标签")
    ap.add_argument("--imgdir", help="成图目录名（相对 03_对比方案）")
    a = ap.parse_args()

    span = G.set_week(a.start, a.out, a.md, a.label, a.imgdir)
    print("目标周：%s（%s）" % (G.WK_LABEL, span))

    cars = G.load_master()
    pairs, trios, highs, mids = G.load_pool()
    old_rows = G.build(pairs, trios, highs, mids, cars)
    hist_raw, hist_norm = _load_history_used(G.SCHED_NEXT)
    pool = _pick_compare_pool(old_rows, a.pool_n, excluded_norm=hist_norm)
    print("对比池 %d 条（E %d｜A/C/G %d）；跨周避让已用车系 %d 台" % (
        len(pool),
        sum(1 for r in pool if r["对比方式"] == "E"),
        sum(1 for r in pool if r["对比方式"] in ("A", "C", "G")),
        len(hist_norm)))

    rows = build_week(a.start, month=a.month, used=_week_used(hist_raw, pool), compare_pool=pool)
    rows = _normalize(rows)

    probs = _validate_compare(rows)
    counts = summarize(rows)
    print("生成 %d 条：%s" % (len(rows), "｜".join("%s %d" % (k, v) for k, v in counts.items())))
    for r in rows:
        print("  %s %s %-7s %s" % (r["日期"], r["时点"], r["对比方式"], r.get("标题", "")))
    print("文案问题 %d 项" % len(probs))
    for p in probs:
        print("  ! " + p)

    if a.dry:
        print("\n--dry：不写台账")
        return
    if probs:
        print("\n文案问题未清零，已中止写入")
        sys.exit(1)

    if os.path.exists(G.SCHED_NEXT):
        bak = G.SCHED_NEXT.replace(".csv", "_旧_%s.csv" % __import__("datetime").datetime.now().strftime("%Y%m%d_%H%M"))
        import shutil
        shutil.copy2(G.SCHED_NEXT, bak)
        print("旧台账已备份：%s" % os.path.basename(bak))

    cols = FIELDS + [c for c in EXTRA_FIELDS if c not in FIELDS]
    with open(G.SCHED_NEXT, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print("已写台账：%s（%d 列 %d 行）" % (G.SCHED_NEXT, len(cols), len(rows)))

    py = sys.executable
    rc = subprocess.call([py, os.path.join(_HERE, "render_sched_md.py"),
                          "--sched", G.SCHED_NEXT, "--md", G.MD_OUT,
                          "--title", G.WK_LABEL.replace("（7 天 21 条）", ""),
                          "--imgdir", G.IMG_SUB])
    print("render_sched_md exit=%d" % rc)


if __name__ == "__main__":
    main()
