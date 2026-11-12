# -*- coding: utf-8 -*-
"""排期 v2：支持「本周剩余 3 天 9 条（热度优先）+ 下周 7 天 21 条（多样性优先）」

与 v1 的区别
- 可指定日期区间与天数，不再写死 START/DAYS
- 本周用销量热度（候选池 count 的 min(两侧)）排序抢流量，下周沿用级别/品牌配额保多样性
- 台账多出「品牌A/品牌B/热度/描述/成图/视频文件名」等视频号发布直接要用的列
- 描述含 8~10 个话题，且必含两台车的品牌名

输出
  02_参数库/排期台账_本周.csv、排期台账_下周.csv
  06_文档/排期_本周_<起>至<止>.md、排期_下周_<起>至<止>.md
"""
import csv
import datetime as dt
import difflib
import json
import os
import re

BASE = r"D:\work\副业\ai_-car\新探索"
LISTMD = os.path.join(BASE, "06_文档", "对比图清单_全量.md")
POOL = os.path.join(BASE, "02_参数库", "候选车系池_懂车帝740.json")
LIB = os.path.join(BASE, "02_参数库", "车型素材库_合计.csv")

TIMES = ["08:00", "11:30", "18:00"]
WK = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

# 本周剩余 3 天：爆款优先，A 5 / G 2 / C 1 / D 1
THIS_WEEK_SLOTS = [
    ["A", "G", "A"],   # 周五 11-13
    ["C", "A", "D"],   # 周六 11-14
    ["A", "G", "A"],   # 周日 11-15
]
# 下周 7 天：沿用原配比 A 11 / C 6 / G 2 / D 2
NEXT_WEEK_SLOTS = [
    ["A", "D", "C"],
    ["C", "A", "A"],
    ["A", "A", "C"],
    ["G", "A", "A"],
    ["A", "D", "C"],
    ["C", "A", "G"],
    ["A", "A", "C"],
]

MAX_PER_LEVEL = 4
MAX_PER_BRAND = 4
BANDS = [("10万内", 0, 10), ("10至15万", 10, 15), ("15至20万", 15, 20),
         ("20至30万", 20, 30), ("30万以上", 30, 99)]


def load_sales():
    pool = json.load(open(POOL, encoding="utf-8"))
    return {x["series"]: x.get("count") or 0 for x in pool}


def load_lib():
    """display_name / plate_text → 素材库行"""
    idx = {}
    for r in csv.DictReader(open(LIB, encoding="utf-8-sig")):
        for k in (r.get("display_name"), r.get("plate_text")):
            if k:
                idx[k] = r
    return idx


def parse():
    sec, recs = None, []
    for line in open(LISTMD, encoding="utf-8"):
        line = line.rstrip()
        if line.startswith("## "):
            sec = line[3:].split(" ")[0]
            continue
        if not line.startswith("|") or sec not in ("A", "C", "G", "D"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 9 or not cells[0].isdigit():
            continue
        recs.append({"no": cells[0], "mode": sec, "a": cells[1], "b": cells[2],
                     "gap": cells[3], "level": cells[4], "imgs": cells[5],
                     "title": cells[6], "st": cells[7], "vo": cells[8]})
    return recs


def imgs_of(s):
    return re.findall(r"`([^`]+)`", s or "")


def too_close(a, b):
    if not a or not b:
        return True
    if a.startswith(b) or b.startswith(a):
        return True
    return difflib.SequenceMatcher(None, a, b).ratio() > 0.88


def clean_brand(b):
    for suf in ("汽车", "新能源"):
        b = b.replace(suf, "")
    return b.strip()


def tag(s):
    """话题词清洗：去空格和标点"""
    return re.sub(r"[^\w\u4e00-\u9fa5]", "", s or "")


def price_w(text):
    m = re.search(r"(\d+\.?\d*)\s*万", text or "")
    return float(m.group(1)) if m else None


def band_of(p):
    for name, lo, hi in BANDS:
        if p is not None and lo <= p < hi:
            return name
    return "30万以上"


def gap_word(g):
    """0.01万 → 就差 100 块；0.47万 → 差 4700 块"""
    p = price_w(g)
    if p is None:
        return "价格几乎一样"
    yuan = int(round(p * 10000))
    if yuan == 0:
        return "同价"
    if yuan < 10000:
        return "就差 %d 块" % yuan
    return "差 %g 万" % round(p, 2)


def band_from_st(st):
    """短标题里已经写好了正确价格带（如「18万级中型车怎么选」），优先用它"""
    m = re.search(r"(\d+)万级", st or "")
    return ("%s万级" % m.group(1)) if m else ""


def is_ev(row):
    return "ev" in (row.get("energy") or "").lower()


A_HOOKS = [
    "{a} 和 {b} 摆一起，{band}，{gap}。这个价位最能打的就它俩，你选谁？",
    "{band}，{a} 对上 {b}，{gap}。一个是{ba}的招牌，一个是{bb}的主力，你站哪边？",
    "别急着订车。{a} 和 {b} {gap}，{lv}这档先把参数看完再决定。",
    "{a} 硬碰 {b}：{band}，{gap}。参数我全摆出来了，你替谁说话？",
    "同为 {band}，{a} 和 {b} 谁更值？{gap}，差距全藏在细节里。",
]


MASTER = os.path.join(BASE, "02_参数库", "车型配置总表.csv")
METRIC_COL = {
    "后备厢": ("后备厢容积(L)", "max", "L"),
    "纯电续航": ("CLTC纯电续航里程(km)", "max", "km"),
    "轴距": ("轴距(mm)", "max", "mm"),
    "马力": ("最大马力(Ps)", "max", "Ps"),
    "油耗最低": ("WLTC综合油耗(L/100km)", "min", "L"),
    "中控屏": ("中控屏幕尺寸", "max", "英寸"),
    "车长": ("长*宽*高(mm)", "max", "mm"),
    "质保最长": ("整车质保", "max", "年"),
}
_master = []


def load_master():
    global _master
    if not _master:
        _master = list(csv.DictReader(open(MASTER, encoding="utf-8-sig")))
    return _master


def _n(v):
    if v is None:
        return None
    s = str(v).strip()
    if not s or s in ("-", "暂无"):
        return None
    s = s.split("/")[0].split("-")[-1]
    m = re.findall(r"\d+\.?\d*", s.replace(",", ""))
    return float(m[0]) if m else None


_by_car = {}


def master_by_car():
    if not _by_car:
        for r in load_master():
            _by_car.setdefault(r.get("car") or "", []).append(r)
    return _by_car


def pair_price(a, b):
    """复算清单生成时用的配对档：两车价差最小的组合，返回其中点价"""
    by = master_by_car()
    best = None
    for x in by.get(a, []):
        for y in by.get(b, []):
            px, py = _n(x.get("price")), _n(y.get("price"))
            if px is None or py is None:
                continue
            g = abs(px - py)
            if best is None or g < best[0]:
                best = (g, (px + py) / 2.0)
    return best[1] if best else None


def d_top(level_tag):
    """「10万内→后备厢」→ Top5 [(值, 车名)]，用于把榜单词条写进描述"""
    m = re.match(r"(.+?)→(.+)", level_tag or "")
    if not m:
        return None
    band, metric = m.group(1).strip(), m.group(2).strip()
    rng = next(((lo, hi) for n, lo, hi in BANDS if n == band), None)
    col, mode, unit = METRIC_COL.get(metric, (None, None, ""))
    if not rng or not col:
        return None
    best = {}
    for row in load_master():
        car = row.get("car") or ""
        p = _n(row.get("price"))
        v = _n(row.get(col))
        if p is None or v is None or not (rng[0] <= p < rng[1]):
            continue
        cur = best.get(car)
        if cur is None or (mode == "max" and v > cur[0]) or (mode == "min" and v < cur[0]):
            best[car] = (v, row.get("trim") or "")
    if len(best) < 3:
        return None
    ordered = sorted(((v, c) for c, (v, _t) in best.items()),
                     reverse=(mode == "max"))[:5]
    return band, metric, unit, ordered


def d_info(r):
    got = d_top(r["level"])
    if not got:
        return r["st"] or r["title"]
    band, metric, unit, top = got
    lead = int(round(top[0][0] - top[1][0])) if len(top) > 1 else 0
    if top[0][0] >= 100:
        vtxt = "%d%s" % (int(round(top[0][0])), unit)
    else:
        vtxt = "%g%s" % (round(top[0][0], 1), unit)
    return ("%s，%s最狠的五台车排了个序：第一名 %s 是 %s，领先第二名 %d%s。"
            "这个价位买车，你最看重哪项？" % (band, metric, top[0][1], vtxt, lead, unit))


def build_desc(r, la, lb, idx=0, d_text=""):
    ba = clean_brand(la.get("brand") or "")
    bb = clean_brand(lb.get("brand") or "")
    # 价格带按「配对那一档」的中点价算：两台车各自最低配往往差好几级，
    # 用最低价兜底会写出「10至15万」却实际在比 23 万的档
    mid = pair_price(r["a"], r["b"]) if r["mode"] != "D" else None
    if r["mode"] == "D":
        band = (r["level"] or "").split("→")[0] or "同价位"
    elif mid is not None:
        band = band_of(mid)
    else:
        band = band_from_st(r["st"]) or "同价位"
    gap = gap_word(r["gap"])
    lv0 = (r["level"] or "").split("→")[0]
    lv_hi = (r["level"] or "").split("→")[-1]
    a, b = r["a"], r["b"]
    lv_tag = lv0

    if r["mode"] == "A":
        body = A_HOOKS[idx % len(A_HOOKS)].format(
            a=a, b=b, band=band, gap=gap, lv=lv0, ba=ba, bb=bb)
    elif r["mode"] == "G":
        ev, oil = (a, b) if is_ev(la) else (b, a)
        body = "%s 和 %s 摆一个价，%s，%s。一年两万公里，电费油费差多少，账算完再决定。" % (
            ev, oil, band, gap)
        lv_tag = lv_hi
    elif r["mode"] == "C":
        body = "%s 想越级打 %s：%s，%s。小一号的车凭什么抢大一号的客？" % (
            a, b, gap, band)
        lv_tag = lv_hi
    else:
        body = d_text or (r["st"] or r["title"])
        lv_tag = ""

    if r["mode"] == "D":
        topics = ["#%s" % tag((r["level"] or "").replace("→", "")), "#Top5",
                  "#%s" % tag(band), "#车型对比", "#买车怎么选", "#汽车知识"]
    else:
        topics = ["#%s" % tag(ba), "#%s" % tag(bb), "#%s" % tag(a), "#%s" % tag(b),
                  "#%s" % tag(lv_tag), "#%s" % tag(band), "#车型对比", "#买车怎么选", "#汽车知识"]
    seen, uniq = set(), []
    for t in topics:
        if t not in seen and len(t) > 1:
            seen.add(t)
            uniq.append(t)
    return body + "\n\n" + " ".join(uniq[:10])


def plan_week(recs, slots, start, sales, lib, used_cars, level_cnt, brand_cnt, used_d, hot_first):
    plan = []
    for di, modes in enumerate(slots):
        day = start + dt.timedelta(days=di)
        for ti, mode in enumerate(modes):
            cand = None
            pool = [r for r in recs if r["mode"] == mode]
            if mode != "D":
                pool = [r for r in pool if r["a"] and r["b"] and r["a"] != r["b"]
                        and len(set(imgs_of(r["imgs"]))) == 2 and not too_close(r["a"], r["b"])]
            if hot_first:
                def key(r):
                    sa = sales.get((lib.get(r["a"]) or {}).get("series"), 0)
                    sb = sales.get((lib.get(r["b"]) or {}).get("series"), 0)
                    return (-min(sa, sb) if mode != "D" else 0, -max(sa, sb), int(r["no"]))
            else:
                def key(r):
                    sa = sales.get((lib.get(r["a"]) or {}).get("series"), 0)
                    sb = sales.get((lib.get(r["b"]) or {}).get("series"), 0)
                    return (level_cnt.get(r["level"].split("→")[0], 0),
                            brand_cnt.get(r["a"], 0), -min(sa, sb), int(r["no"]))
            for r in sorted(pool, key=key):
                lv = r["level"].split("→")[0]
                if mode == "D":
                    if r["level"] in used_d or r["no"] in used_pairs_global:
                        continue
                else:
                    if r["a"] in used_cars or r["b"] in used_cars:
                        continue
                    if r["no"] in used_pairs_global:
                        continue
                if level_cnt.get(lv, 0) >= MAX_PER_LEVEL:
                    continue
                if brand_cnt.get(r["a"], 0) >= MAX_PER_BRAND:
                    continue
                cand = r
                break
            if not cand:
                print("  [缺口] %s %s 方式%s 无可用条目" % (day.isoformat(), TIMES[ti], mode))
                continue
            plan.append({"date": day, "time": TIMES[ti], "rec": cand})
            used_pairs_global.add(cand["no"])
            lv = cand["level"].split("→")[0]
            level_cnt[lv] = level_cnt.get(lv, 0) + 1
            if mode == "D":
                used_d.add(cand["level"])
            else:
                used_cars.update([cand["a"], cand["b"]])
                for c in (cand["a"], cand["b"]):
                    brand_cnt[c] = brand_cnt.get(c, 0) + 1
    return plan


used_pairs_global = set()

fields = ["周次", "日期", "星期", "时点", "编号", "对比方式", "车A", "车B", "品牌A", "品牌B",
          "级别", "价差", "热度", "标题", "短标题", "配音", "描述", "素材A", "素材B",
          "成图", "视频文件名", "状态"]


def emit(plan, out_csv, out_md, title, note):
    rows = []
    for i, p in enumerate(plan):
        r = p["rec"]
        la = lib.get(r["a"], {})
        lb = lib.get(r["b"], {})
        ims = imgs_of(r["imgs"]) + ["", ""]
        sa = sales.get(la.get("series"), 0)
        sb = sales.get(lb.get("series"), 0)
        hot = min(sa, sb) if r["mode"] != "D" else ""
        short_a = (r["a"] or "").replace(clean_brand(la.get("brand") or ""), "") or r["a"]
        vfile = "%s_%s_%s_%s_vs_%s_9s.mp4" % (
            p["date"].isoformat(), p["time"].replace(":", ""), r["mode"], short_a,
            (r["b"] or "").replace(clean_brand(lb.get("brand") or ""), "") or r["b"])
        img = ""
        if r["mode"] != "D" and ims[0]:
            img = os.path.join("03_对比方案", "本周成图", "%s_%s_%s.png" % (
                p["date"].isoformat(), p["time"].replace(":", ""), r["mode"]))
        rows.append({
            "周次": title, "日期": p["date"].isoformat(), "星期": WK[p["date"].weekday()],
            "时点": p["time"], "编号": r["no"], "对比方式": r["mode"],
            "车A": r["a"], "车B": r["b"],
            "品牌A": clean_brand(la.get("brand") or ""), "品牌B": clean_brand(lb.get("brand") or ""),
            "级别": r["level"], "价差": r["gap"], "热度": hot,
            "标题": r["title"], "短标题": r["st"], "配音": r["vo"],
            "描述": build_desc(r, la, lb, i, d_info(r) if r["mode"] == "D" else ""),
            "素材A": ims[0], "素材B": ims[1],
            "成图": img, "视频文件名": vfile, "状态": "待出图",
        })
    with open(out_csv, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    with open(out_md, "w", encoding="utf-8") as f:
        f.write("# %s\n\n" % title)
        f.write("> %s\n\n" % note)
        f.write("> 时点 08:00 / 11:30 / 18:00｜成片 ≤9 秒｜封面取 8.3s 帧｜"
                "发布必勾「原创」「含 AI 生成」｜永久不加合集\n\n")
        cur = None
        for p, row in zip(plan, rows):
            if p["date"] != cur:
                cur = p["date"]
                f.write("\n## %s %s\n\n" % (cur.isoformat(), WK[cur.weekday()]))
            f.write("### %s ｜%s ｜%s\n\n" % (p["time"], row["对比方式"], row["标题"]))
            f.write("| 项 | 内容 |\n|---|---|\n")
            f.write("| 车 | %s  vs  %s |\n" % (row["车A"], row["车B"]))
            f.write("| 品牌 | %s / %s |\n" % (row["品牌A"], row["品牌B"]))
            f.write("| 级别 / 价差 | %s / %s |\n" % (row["级别"], row["价差"]))
            if row["热度"] != "":
                f.write("| 两侧销量(热度参考) | %s 台 |\n" % row["热度"])
            f.write("| 短标题 | %s |\n" % row["短标题"])
            f.write("| 配音稿 | %s |\n" % row["配音"])
            f.write("| 素材 | `%s` / `%s` |\n" % (row["素材A"], row["素材B"]))
            f.write("| 成图 | %s |\n" % (row["成图"] or "—（榜单类，脚本直出）"))
            f.write("| 成片命名 | `%s` |\n" % row["视频文件名"])
            f.write("\n**发布描述**\n\n```\n%s\n```\n\n" % row["描述"])
    print("  台账 %s（%d 行）" % (out_csv, len(rows)))
    print("  排期 %s" % out_md)
    return rows


def main():
    global lib, sales
    sales = load_sales()
    lib = load_lib()
    recs = parse()
    print("清单可用 %d 条（A/C/G/D）" % len(recs))

    used_cars, level_cnt, brand_cnt, used_d = set(), {}, {}, set()

    print("\n=== 本周剩余 3 天，热度优先 ===")
    start1 = dt.date(2026, 11, 13)
    p1 = plan_week(recs, THIS_WEEK_SLOTS, start1, sales, lib,
                   used_cars, level_cnt, brand_cnt, used_d, hot_first=True)
    r1 = emit(p1, os.path.join(BASE, "02_参数库", "排期台账_本周.csv"),
              os.path.join(BASE, "06_文档", "排期_本周_2026-11-13至2026-11-15.md"),
              "本周排期 2026-11-13 ~ 11-15（3 天 9 条）",
              "本周三天按「两侧销量热度」优先选条，目的是先跑一版试流量；"
              "每天早/中/晚各一条，同一天不重方式。")

    print("\n=== 下周 7 天，多样性优先（避开本周已用车）===")
    start2 = dt.date(2026, 11, 16)
    p2 = plan_week(recs, NEXT_WEEK_SLOTS, start2, sales, lib,
                   used_cars, level_cnt, brand_cnt, used_d, hot_first=False)
    r2 = emit(p2, os.path.join(BASE, "02_参数库", "排期台账_下周.csv"),
              os.path.join(BASE, "06_文档", "排期_下周_2026-11-16至2026-11-22.md"),
              "下周排期 2026-11-16 ~ 11-22（7 天 21 条）",
              "下周按级别覆盖与方式配比选条（A 11 / C 6 / G 2 / D 2），"
              "并避开本周已用过的车。")

    for name, rows in (("本周", r1), ("下周", r2)):
        mc = {}
        for x in rows:
            mc[x["对比方式"]] = mc.get(x["对比方式"], 0) + 1
        lv = {}
        for x in rows:
            lv[x["级别"].split("→")[0]] = lv.get(x["级别"].split("→")[0], 0) + 1
        cars = [x["车A"] for x in rows] + [x["车B"] for x in rows if x["对比方式"] != "D"]
        dup = [c for c in set(cars) if cars.count(c) > 1]
        print("\n%s %d 条 方式%s 级别%d类 重复车%d" % (name, len(rows), mc, len(lv), len(dup)))


if __name__ == "__main__":
    main()
