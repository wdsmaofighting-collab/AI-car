# -*- coding: utf-8 -*-
"""从全量清单排出「一周 7 天 × 早/中/晚 3 条」的车型对比排期

- 不依赖销量：按「级别覆盖 + 对比方式配比 + 车不重复」选条
- 时点：08:00 / 11:30 / 18:00（用户已定）
- 只用 A（同价对位）/ C（越级挑战）/ G（纯电vs燃油）/ D（单项极限）
  E（三车同框）会出现两台同款车、F（新旧款）两张素材同图，两节暂不排
输出：
  02_参数库\\排期台账.csv      逐条台账（状态列留给执行时打勾）
  06_文档\\排期_<起>-<止>.md   给人看的排期表
"""
import csv
import datetime as dt
import difflib
import os
import re

BASE = r"D:\work\副业\ai_-car\新探索"
LISTMD = os.path.join(BASE, "06_文档", "对比图清单_全量.md")
OUT_CSV = os.path.join(BASE, "02_参数库", "排期台账.csv")

START = dt.date(2026, 11, 13)          # 明天起 7 天
DAYS = 7
TIMES = ["08:00", "11:30", "18:00"]
# 21 个槽位的对比方式（同一天不出两条同方式）
SLOTS = [
    ["A", "D", "C"],
    ["C", "A", "A"],
    ["A", "A", "C"],
    ["G", "A", "A"],
    ["A", "D", "C"],
    ["C", "A", "G"],
    ["A", "A", "C"],
]
MAX_PER_LEVEL = 4          # 一个级别一周最多 4 条，避免扎堆
MAX_PER_BRAND = 4          # 一个品牌一周最多 4 条


def parse():
    sec, recs = None, []
    for line in open(LISTMD, encoding="utf-8"):
        line = line.rstrip()
        if line.startswith("## "):
            sec = line[3:].split(" ")[0]
            continue
        if not line.startswith("|") or sec not in ("A", "C", "G", "D", "E", "F"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 9 or not cells[0].isdigit():
            continue
        recs.append({
            "no": cells[0], "mode": sec,
            "a": cells[1], "b": cells[2], "gap": cells[3], "level": cells[4],
            "imgs": cells[5], "title": cells[6], "st": cells[7], "vo": cells[8],
        })
    return recs


def imgs_of(s):
    return re.findall(r"`([^`]+)`", s or "")


def too_close(a, b):
    """同车系互为前后缀（小鹏P7 vs 小鹏P7+）不构成对比选题"""
    if not a or not b:
        return True
    if a.startswith(b) or b.startswith(a):
        return True
    return difflib.SequenceMatcher(None, a, b).ratio() > 0.88


def main():
    recs = parse()
    usable = []
    for r in recs:
        if r["mode"] in ("A", "C", "G", "D"):
            if r["mode"] == "D":
                usable.append(r)
                continue
            ims = imgs_of(r["imgs"])
            # 双车必须真的是两台不同的车、两张不同的图，且不是同车系前后缀
            if (r["a"] and r["b"] and r["a"] != r["b"] and len(set(ims)) == 2
                    and not too_close(r["a"], r["b"])):
                usable.append(r)
    print("清单 %d 条，可用 %d 条（已排除 E/F 与同车同图）" % (len(recs), len(usable)))

    by_mode, by_level = {}, {}
    for r in usable:
        by_mode.setdefault(r["mode"], []).append(r)
        by_level.setdefault(r["level"], []).append(r)

    used_cars, level_cnt, brand_cnt, used_pairs = set(), {}, {}, set()
    used_d_tags = set()
    plan = []
    pool = {m: list(v) for m, v in by_mode.items()}

    for di in range(DAYS):
        day = START + dt.timedelta(days=di)
        for ti, t in enumerate(TIMES):
            mode = SLOTS[di][ti]
            cand = None
            # 同级别、同品牌出现少的优先；跳过已用过的车与车对
            for r in sorted(pool.get(mode, []),
                            key=lambda x: (level_cnt.get(x["level"], 0),
                                           brand_cnt.get(x["a"].split("L")[0], 0), x["no"])):
                if mode == "D":
                    # 单项榜同一维度（如都是 10万内×后备厢）一周只排一条
                    if r["level"] in used_d_tags or r["no"] in used_pairs:
                        continue
                else:
                    if r["a"] in used_cars or r["b"] in used_cars:
                        continue
                    if r["no"] in used_pairs:
                        continue
                if level_cnt.get(r["level"], 0) >= MAX_PER_LEVEL:
                    continue
                cand = r
                break
            if not cand:
                continue
            plan.append({"date": day, "time": t, "rec": cand})
            used_pairs.add(cand["no"])
            level_cnt[cand["level"]] = level_cnt.get(cand["level"], 0) + 1
            if cand["mode"] != "D":
                used_cars.update([cand["a"], cand["b"]])
                for c in (cand["a"], cand["b"]):
                    brand_cnt[c] = brand_cnt.get(c, 0) + 1
            else:
                used_d_tags.add(cand["level"])

    print("排出 %d 条" % len(plan))
    lv = {}
    for p in plan:
        lv[p["rec"]["level"].split("→")[0]] = lv.get(p["rec"]["level"].split("→")[0], 0) + 1
    print("级别分布:", "  ".join("%s%d" % (k, v) for k, v in sorted(lv.items())))
    mc = {}
    for p in plan:
        mc[p["rec"]["mode"]] = mc.get(p["rec"]["mode"], 0) + 1
    print("方式分布:", mc)
    twice = [c for c in used_cars if sum(
        1 for p in plan if c in (p["rec"]["a"], p["rec"]["b"])) > 1]
    print("重复出现两次以上的车: %d %s" % (len(twice), twice[:5]))

    wk = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
    fields = ["周次", "日期", "星期", "时点", "编号", "对比方式", "车A", "车B", "级别",
              "价差", "标题", "短标题", "配音", "素材A", "素材B", "状态"]
    rows = []
    for p in plan:
        r = p["rec"]
        ims = imgs_of(r["imgs"]) + ["", ""]
        rows.append({
            "周次": START.isocalendar()[1],
            "日期": p["date"].isoformat(),
            "星期": wk[p["date"].weekday()],
            "时点": p["time"],
            "编号": r["no"],
            "对比方式": r["mode"],
            "车A": r["a"],
            "车B": r["b"],
            "级别": r["level"],
            "价差": r["gap"],
            "标题": r["title"],
            "短标题": r["st"],
            "配音": r["vo"],
            "素材A": ims[0],
            "素材B": ims[1],
            "状态": "待出图",
        })
    with open(OUT_CSV, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    md = os.path.join(BASE, "06_文档", "排期_%s至%s.md"
                      % (START.isoformat(), (START + dt.timedelta(days=DAYS - 1)).isoformat()))
    with open(md, "w", encoding="utf-8") as f:
        f.write("# 车型对比排期 %s ~ %s（21 条）\n\n"
                % (START.isoformat(), (START + dt.timedelta(days=DAYS - 1)).isoformat()))
        f.write("> 时点：08:00 / 11:30 / 18:00。方式：A 同价对位｜C 越级｜G 纯电vs燃油｜D 单项极限。\n")
        f.write("> 不掺销量口径：按级别覆盖、方式配比、车不重复来选。\n\n")
        cur = None
        for p in plan:
            r = p["rec"]
            if p["date"] != cur:
                cur = p["date"]
                f.write("\n## %s %s\n\n" % (cur.isoformat(), wk[cur.weekday()]))
                f.write("| 时点 | 编号 | 方式 | 车A | 车B | 级别 | 标题 |\n|---|---|---|---|---|---|---|\n")
            f.write("| %s | %s | %s | %s | %s | %s | %s |\n"
                    % (p["time"], r["no"], r["mode"], r["a"], r["b"], r["level"], r["title"]))
    print("台账:", OUT_CSV)
    print("排期表:", md)


if __name__ == "__main__":
    main()
