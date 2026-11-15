# -*- coding: utf-8 -*-
r"""生成「可对比车型池」：把能配对的车型全部算出来，剔除最近用过的，输出 MD + CSV。

用法：
  python build_candidate_pool.py                     # 默认扫全部 排期台账_*.csv 做排除（历史累积）
  python build_candidate_pool.py --exclude 本周,下周   # 只看这两本台账，忽略 _旧_/_备份_
  python build_candidate_pool.py --per-level-pairs 30 --per-level-trios 15
  python build_candidate_pool.py --high 45           # 高端门槛临时下探到 45 万（仅补量，正式口径仍是 60 万）
  python build_candidate_pool.py --keep-used         # 保留已用过的车（只在文档里标 ✗）

输出口径：CSV 一张表同时装两类行
  类型 = 两车 / 三车 / 高端 / 中门槛  → 可选候选，`已用` 为空
  类型 = 已用                       → 已经排过/发布过的车，`已用` = 是，`用在哪` 记台账出处
"""
import argparse
import collections
import csv
import datetime
import glob
import itertools
import os
import re
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import week_config as C  # noqa: E402

MASTER = C.MASTER
SCHED_THIS = os.path.join(C.BASE, "02_参数库", "排期台账_本周.csv")
SCHED_NEXT = os.path.join(C.BASE, "02_参数库", "排期台账_下周.csv")
OUT_MD = os.path.join(C.BASE, "06_文档", "可对比车型池.md")
OUT_CSV = os.path.join(C.BASE, "02_参数库", "可对比车型池.csv")
# 总表缺失的 ≥60 万豪华车由 fetch_high_cars.py 补录，这里合并进来
SUPP = os.path.join(C.BASE, "02_参数库", "补录_豪华车.csv")
BRAND_HINT = ["梅赛德斯-迈巴赫", "雷克萨斯", "保时捷", "宝马", "奔驰", "奥迪", "路虎", "林肯", "丰田", "大众"]


def _vendor_of(name):
    for b in BRAND_HINT:
        if name.startswith(b):
            return b
    return ""


def _price(raw):
    try:
        return float((raw or "").replace("万", "").strip())
    except ValueError:
        return None


def load_cars():
    """按车系聚合：入门价 / 顶配价 / 级别 / 厂商 / 能源 / 素材图"""
    cars = {}
    for r in csv.DictReader(open(MASTER, encoding="utf-8-sig")):
        p = _price(r.get("price"))
        if p is None:
            continue
        name = r.get("car") or ""
        d = cars.get(name)
        if d is None:
            cars[name] = {"min": p, "max": p, "级别": r.get("级别") or "",
                          "厂商": r.get("厂商") or "",
                          "能源": {r.get("能源类型") or ""},
                          "file": r.get("file") or "", "year": r.get("year") or ""}
        else:
            d["min"] = min(d["min"], p)
            d["max"] = max(d["max"], p)
            d["能源"].add(r.get("能源类型") or "")
            if not d["级别"]:
                d["级别"] = r.get("级别") or ""
    # 合并补录的豪华车（总表没有的车系）
    if os.path.exists(SUPP):
        with open(SUPP, encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                name = (r.get("车系") or "").strip()
                if not name or name in cars:
                    continue
                try:
                    p = float((r.get("指导价万") or "").strip())
                except ValueError:
                    continue
                cars[name] = {"min": p, "max": p, "级别": (r.get("级别") or "").strip(),
                              "厂商": _vendor_of(name),
                              "能源": {(r.get("能源") or "").strip()},
                              "file": "", "year": ""}
    return cars


def used_cars(which):
    """收集已用过的车。

    which 含 "all" 时扫描 02_参数库 下所有 排期台账_*.csv（本周 / 下周 / _旧_ / _备份_ 全算），
    这样台账每周滚动后历史自动累积，不用另外维护一张表。
    """
    used = {}
    picks = []
    if "all" in which:
        for p in sorted(glob.glob(os.path.join(C.BASE, "02_参数库", "排期台账_*.csv"))):
            picks.append((os.path.basename(p).replace("排期台账_", "").replace(".csv", ""), p))
    else:
        for tag, path in (("本周", SCHED_THIS), ("下周", SCHED_NEXT)):
            if tag in which and os.path.exists(path):
                picks.append((tag, path))
    for tag, path in picks:
        clean = ("备份" not in tag) and ("旧_" not in tag)
        for r in csv.DictReader(open(path, encoding="utf-8-sig")):
            key = (r.get("日期", ""), r.get("时点", ""), r.get("对比方式", ""))
            for k in ("车A", "车B", "车C"):
                v = (r.get(k) or "").strip()
                if not v or v in ("Top5",):
                    continue
                slot = used.setdefault(v, {})
                # 同一场次在多本台账里重复出现时，只留正式台账（不带 _备份_/_旧_）的出处
                if key not in slot or clean:
                    slot[key] = tag
    return {car: ["%s %s %s %s" % (tag, k[0], k[1], k[2]) for k, tag in sorted(slot.items())]
            for car, slot in used.items()}


def _energy(d):
    return "/".join(sorted(x for x in d["能源"] if x)) or "—"


def build_pairs(by_level, gap, per_level, max_use, banned):
    out = []
    for lv, lst in sorted(by_level.items()):
        cands = []
        for a, b in itertools.combinations(lst, 2):
            if a in banned or b in banned:
                continue
            diff = abs(cars[a]["min"] - cars[b]["min"])
            if diff > gap:
                continue
            same_vendor = 0 if cars[a]["厂商"] != cars[b]["厂商"] else 1
            cands.append((round(diff, 2), same_vendor, a, b))
        # 优先「有微小价差」的组合（差几千才有钩子），同价放后面
        cands.sort(key=lambda x: (0 if 0 < x[0] <= gap else 1, x[0], x[1], x[2]))
        usage = collections.Counter()
        bucket_cnt = collections.Counter()
        picked = []
        for diff, same_vendor, a, b in cands:
            if usage[a] >= max_use or usage[b] >= max_use:
                continue
            # 同一级别、同一 0.5 万价位段最多 3 条，避免整池都是"差 100 块"
            bucket = int(cars[a]["min"] // 0.5)
            if bucket_cnt[bucket] >= 3:
                continue
            picked.append({"级别": lv, "车A": a, "车B": b, "车C": "", "价差": diff,
                           "类型": "两车", "高端": "否",
                           "入门价": "%.2f/%.2f" % (cars[a]["min"], cars[b]["min"]),
                           "备注": "" if not same_vendor else "同厂商"})
            usage[a] += 1
            usage[b] += 1
            bucket_cnt[bucket] += 1
            if len(picked) >= per_level:
                break
        out.extend(picked)
    return out


def build_trios(by_level, tri_gap, per_level, max_use, banned):
    out = []
    for lv, lst in sorted(by_level.items()):
        pool = [c for c in lst if c not in banned]
        if len(pool) < 3:
            continue
        cands = []
        for a in pool:
            near = sorted((c for c in pool if c != a), key=lambda c: abs(cars[c]["min"] - cars[a]["min"]))
            for b, c in itertools.combinations(near[:4], 2):
                trio = tuple(sorted((a, b, c)))
                span = max(cars[x]["min"] for x in trio) - min(cars[x]["min"] for x in trio)
                if span > tri_gap:
                    continue
                vendors = len({cars[x]["厂商"] for x in trio})
                cands.append((round(span, 2), -vendors, trio))
        cands.sort(key=lambda x: (x[0], x[1], x[2]))
        usage = collections.Counter()
        seen = set()
        picked = []
        for span, neg_vendors, trio in cands:
            if trio in seen:
                continue
            if any(usage[x] >= max_use for x in trio):
                continue
            seen.add(trio)
            srt = sorted(trio, key=lambda x: cars[x]["min"])
            picked.append({"级别": lv, "车A": srt[0], "车B": srt[1], "车C": srt[2],
                           "价差": span, "类型": "三车", "高端": "否",
                           "入门价": "/".join("%.2f" % cars[x]["min"] for x in srt),
                           "备注": "" if -neg_vendors >= 3 else ("跨 %d 个厂商" % -neg_vendors)})
            for x in trio:
                usage[x] += 1
            if len(picked) >= per_level:
                break
        out.extend(picked)
    return out


def build_mid(cars_all, low, high, gap, limit, banned):
    """中门槛对：low ≤ 入门价 < high（默认 40–60 万），价差 ≤ gap，允许跨级别"""
    def _base(name):
        return re.sub(r"(PHEV|EV|DM|HEV|DM-i)$", "", name or "", flags=re.I).strip()

    pool = [c for c in cars_all if low <= cars[c]["min"] < high and c not in banned]
    cands = []
    for a, b in itertools.combinations(pool, 2):
        if _base(a) == _base(b):
            continue
        diff = abs(cars[a]["min"] - cars[b]["min"])
        if diff > gap:
            continue
        lv_same = 0 if cars[a]["级别"] == cars[b]["级别"] else 1
        vendor_diff = 0 if cars[a]["厂商"] != cars[b]["厂商"] else 1
        cands.append((round(diff, 2), lv_same, vendor_diff, a, b))
    cands.sort(key=lambda x: (x[0], x[1], x[2], x[3]))
    usage = collections.Counter()
    out = []
    for diff, lv_same, vendor_diff, a, b in cands:
        if usage[a] >= 2 or usage[b] >= 2:
            continue
        lv = cars[a]["级别"] if lv_same == 0 else "%s / %s" % (cars[a]["级别"], cars[b]["级别"])
        note = "跨级别" if lv_same else ""
        if vendor_diff:
            note = (note + "，同厂商").strip("，")
        out.append({"级别": lv, "车A": a, "车B": b, "车C": "", "价差": diff,
                    "类型": "中门槛", "高端": "中",
                    "入门价": "%.2f/%.2f" % (cars[a]["min"], cars[b]["min"]),
                    "备注": note})
        usage[a] += 1
        usage[b] += 1
        if len(out) >= limit:
            break
    return out


def build_high(cars_all, high_bar, gap, limit, banned):
    """高端对：入门价 ≥ high_bar，价差 ≤ gap，允许跨级别（"能不能替代"选题）"""
    def _base(name):
        # 同车不同动力（仰望U7PHEV / U7EV 之类）不算对比题材
        return re.sub(r"(PHEV|EV|DM|HEV|DM-i)$", "", name or "", flags=re.I).strip()

    pool = [c for c in cars_all if cars[c]["min"] >= high_bar and c not in banned]
    cands = []
    for a, b in itertools.combinations(pool, 2):
        if _base(a) == _base(b):
            continue
        diff = abs(cars[a]["min"] - cars[b]["min"])
        if diff > gap:
            continue
        lv_same = 0 if cars[a]["级别"] == cars[b]["级别"] else 1
        cands.append((round(diff, 2), lv_same, a, b))
    cands.sort(key=lambda x: (x[0], x[1], x[2]))
    usage = collections.Counter()
    out = []
    for diff, lv_same, a, b in cands:
        if usage[a] >= 2 or usage[b] >= 2:
            continue
        lv = cars[a]["级别"] if lv_same == 0 else "%s / %s" % (cars[a]["级别"], cars[b]["级别"])
        out.append({"级别": lv, "车A": a, "车B": b, "车C": "", "价差": diff,
                    "类型": "高端", "高端": "是",
                    "入门价": "%.2f/%.2f" % (cars[a]["min"], cars[b]["min"]),
                    "备注": "跨级别" if lv_same else ""})
        usage[a] += 1
        usage[b] += 1
        if len(out) >= limit:
            break
    return out


def render_md(rows, used, args):
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    L = []
    L.append("# 可对比车型池")
    L.append("")
    L.append("> 生成时间：%s｜数据源：`02_参数库\\车型配置总表.csv` + `02_参数库\\补录_豪华车.csv`（共 %d 车系）｜生成脚本：`05_脚本\\build_candidate_pool.py`" % (now, len(cars)))
    L.append("> 用法：排期时**直接从这份清单里取**，不要临时想车。取走的条目在台账里登记，下次重跑脚本会自动排除。")
    L.append("")
    L.append("## 0. 生成规则")
    L.append("")
    L.append("| 项 | 规则 |")
    L.append("|---|---|")
    L.append("| 两车对 | 同级别，入门价差 ≤ %.1f 万，不同厂商优先，每级最多 %d 条 |" % (args.gap, args.per_level_pairs))
    L.append("| 三车组 | 同级别，三台入门价极差 ≤ %.1f 万，每级最多 %d 条 |" % (args.tri_gap, args.per_level_trios))
    L.append("| 高端对 | 入门价 ≥ %.0f 万，价差 ≤ %.1f 万，允许跨级别，最多 %d 条 |" % (args.high, args.high_gap, args.high_limit))
    L.append("| 中门槛对 | 入门价 40–%.0f 万，价差 ≤ %.1f 万，允许跨级别，最多 %d 条 |" % (args.high, args.mid_gap, args.mid_limit))
    L.append("| 去重 | 每台车最多出现 %d 次，避免整周都在看同几台车 |" % args.max_usage)
    L.append("| 排除 | 已从 %s 台账里用过的车中剔除（%d 台） |" % (args.exclude.replace(",", "+"), len(used)))
    L.append("| 已用标记 | 机读版里 `类型=已用` 的行 = 排过/发布过的车，`用在哪` 记出处；取车只看 两车/三车/高端/中门槛 四类 |")
    L.append("")
    L.append("**硬规则**：每天至少 1 条三车（E）+ 1 条两车；每周至少 2 条高端，高端对比**必须**用 `无人扶我青云志.mp3` 配 BGM。")
    L.append("")

    for title, key in (("1. 两车对（A / C / D / G 版式）", "两车"),
                       ("2. 三车组（E 版式专用）", "三车"),
                       ("3. 高端对（≥%.0f 万，旗舰，必须用「无人扶我青云志」）" % args.high, "高端"),
                       ("4. 中门槛对（40–%.0f 万，同样用「无人扶我青云志」）" % args.high, "中门槛")):
        sub = [r for r in rows if r["类型"] == key]
        L.append("## " + title)
        L.append("")
        L.append("共 %d 条。" % len(sub))
        L.append("")
        if key == "三车":
            L.append("| # | 级别 | 三台（按价格从低到高） | 入门价（万） | 极差 | 备注 |")
            L.append("|---|---|---|---|---|---|")
            for i, r in enumerate(sub, 1):
                L.append("| %d | %s | %s / %s / %s | %s | %s | %s |" % (
                    i, r["级别"], r["车A"], r["车B"], r["车C"], r["入门价"], r["价差"], r["备注"] or "—"))
        else:
            L.append("| # | 级别 | 车A | 车B | 入门价（万） | 价差 | 备注 |")
            L.append("|---|---|---|---|---|---|---|")
            for i, r in enumerate(sub, 1):
                L.append("| %d | %s | %s | %s | %s | %s | %s |" % (
                    i, r["级别"], r["车A"], r["车B"], r["入门价"], r["价差"], r["备注"] or "—"))
        L.append("")

    if used:
        L.append("## 5. 已用过（本次已排除）")
        L.append("")
        L.append("| 车 | 用在哪 |")
        L.append("|---|---|")
        for c in sorted(used):
            L.append("| %s | %s |" % (c, "；".join(used[c])))
        L.append("")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser(description="生成可对比车型池")
    ap.add_argument("--gap", type=float, default=1.0, help="两车入门价差上限（万）")
    ap.add_argument("--tri-gap", dest="tri_gap", type=float, default=3.0, help="三车极差上限（万）")
    ap.add_argument("--high", type=float, default=60.0, help="高端门槛（万，≥60 万才算高端；40–60 万算中门槛）")
    ap.add_argument("--high-gap", dest="high_gap", type=float, default=12.0, help="高端对价差上限（万）")
    ap.add_argument("--high-limit", dest="high_limit", type=int, default=20, help="高端对条数")
    ap.add_argument("--mid-limit", dest="mid_limit", type=int, default=24, help="中门槛对条数")
    ap.add_argument("--mid-gap", dest="mid_gap", type=float, default=8.0, help="中门槛对价差上限（万）")
    ap.add_argument("--per-level-pairs", dest="per_level_pairs", type=int, default=20)
    ap.add_argument("--per-level-trios", dest="per_level_trios", type=int, default=10)
    ap.add_argument("--max-usage", dest="max_usage", type=int, default=3)
    ap.add_argument("--exclude", default="all", help="all=扫全部 排期台账_*.csv（默认）；或逗号分隔：本周,下周")
    ap.add_argument("--keep-used", dest="keep_used", action="store_true")
    a = ap.parse_args()

    global cars
    cars = load_cars()
    used = used_cars([x.strip() for x in a.exclude.split(",") if x.strip()])
    banned = set() if a.keep_used else set(used)

    by_level = collections.defaultdict(list)
    for c, d in cars.items():
        if c in banned or not d["级别"]:
            continue
        by_level[d["级别"]].append(c)

    rows = []
    rows += build_pairs(by_level, a.gap, a.per_level_pairs, a.max_usage, banned)
    rows += build_trios(by_level, a.tri_gap, a.per_level_trios, a.max_usage, banned)
    rows += build_high(cars, a.high, a.high_gap, a.high_limit, banned)
    rows += build_mid(cars, 40.0, a.high, a.mid_gap, a.mid_limit, banned)

    # 已用过的车不进候选，但要在同一张 CSV 里留行，供排期时核对「这台是不是发过」
    used_rows = []
    for c in sorted(used):
        d = cars.get(c)
        if not d:
            continue
        used_rows.append({
            "类型": "已用", "级别": d["级别"] or "", "车A": c, "车B": "", "车C": "",
            "入门价": ("%.2f" % d["min"]) if d["min"] else "", "价差": "" , "高端": "", "备注": "",
            "已用": "是", "用在哪": "；".join(used[c]),
        })

    out_rows = []
    for r in rows:
        out_rows.append({**r, "已用": "", "用在哪": ""})
    out_rows += used_rows

    open(OUT_MD, "w", encoding="utf-8").write(render_md(rows, used, a))
    with open(OUT_CSV, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["类型", "级别", "车A", "车B", "车C", "入门价", "价差", "高端", "备注", "已用", "用在哪"])
        w.writeheader()
        for r in out_rows:
            w.writerow({k: r.get(k, "") for k in w.fieldnames})

    cnt = collections.Counter(r["类型"] for r in rows)
    print("写入 %s" % OUT_MD)
    print("机读版 %s" % OUT_CSV)
    print("两车对 %d 条｜三车组 %d 条｜高端对 %d 条｜中门槛对 %d 条｜合计 %d 条｜已用标记 %d 台" % (
        cnt["两车"], cnt["三车"], cnt["高端"], cnt["中门槛"], len(rows), len(used_rows)))
    print("覆盖级别：%s" % "、".join(sorted({r["级别"] for r in rows if r["类型"] != "高端"})))


if __name__ == "__main__":
    main()
