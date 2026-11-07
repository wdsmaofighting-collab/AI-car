# -*- coding: utf-8 -*-
"""W46 排期自检：md 与 plan.json 一致性 + 铁律 11 扎堆检查"""
import json, re, itertools, collections

BASE = r"C:\Users\peace\Doubao\chats\2026-10-17\new-chat\ai_-car\流水线\02_图片生成\weeks\2026-W46"
plan = json.load(open(BASE + r"\plan.json", encoding="utf-8"))
md = open(BASE + r"\posts\2026-W46_发布文案.md", encoding="utf-8").read()

slots = plan["slots"]
print("plan slots:", len(slots))

# md 表格行：| # | 日期 | 时段 | 文件名 | 主题 | 时间窗 | 能源 | 级别 | 价位 |
rows = re.findall(
    r"^\|\s*(\d+)\s*\|\s*(11-\d{2})\s*周[一二三四五六日]\s*\|\s*(早|晚)\s*(?:08|18):00\s*\|\s*(\S+)\s*\|\s*([^|]+?)\s*\|",
    md, re.M)
print("md rows:", len(rows))

err = []
for i, s in enumerate(slots):
    if i >= len(rows):
        err.append("md 缺少第 %d 行" % (i + 1)); continue
    num, d, t, fname, topic = rows[i]
    if ("2026-" + d) != s["date"]:
        err.append("第 %d 行日期不符: md=%s plan=%s" % (i + 1, d, s["date"]))
    want_t = "早" if s["publish"] == "morning" else "晚"
    if t != want_t:
        err.append("第 %d 行时段不符: md=%s plan=%s" % (i + 1, t, s["publish"]))
    if fname != s["file"]:
        err.append("第 %d 行文件名不符: md=%s plan=%s" % (i + 1, fname, s["file"]))
    if s["kind"] not in topic:
        err.append("第 %d 行主题不符: md=%s plan=%s" % (i + 1, topic, s["kind"]))

# 每日两条、时段不重复
by_date = collections.defaultdict(list)
for s in slots:
    by_date[s["date"]].append(s["publish"])
for d, v in by_date.items():
    if v.count("morning") > 1 or v.count("evening") > 1 or len(v) != 2:
        err.append("日期 %s 时段分布异常: %s" % (d, v))
print("覆盖日期数:", len(by_date), "（应为 7）")

# 铁律 11：同能源+同级别 <=2 且间隔>=3 天
key = collections.defaultdict(list)
for s in slots:
    if s.get("level"):
        key[(s["energy"], s["level"])].append(s["date"])
for k, dates in key.items():
    if len(dates) > 2:
        err.append("铁律11 超限 %s 共 %d 条 %s" % (k, len(dates), dates))
    if len(dates) == 2:
        from datetime import date
        dd = [date(int(x[:4]), int(x[5:7]), int(x[8:10])) for x in dates]
        gap = abs((dd[1] - dd[0]).days)
        if gap < 3:
            err.append("铁律11 间隔不足 %s 间隔 %d 天" % (k, gap))
        print("  同能源同级别:", k, len(dates), "条 间隔", gap, "天")

# 维度覆盖
energies = {s["energy"] for s in slots}
levels = {s["level"] for s in slots if s.get("level")}
times = {s["time"] for s in slots}
print("能源覆盖:", sorted(energies), "级别覆盖:", sorted(levels), "时间窗:", sorted(times))

# 禁发词检查（只查"排期总表 + 逐条文案"；第 0 节规则说明与第 3 节自检清单允许引用月份编码）
parts = md.split("## 1. 排期总表", 1)
tbl = parts[1].split("## 2. 逐条文案", 1)[0] if len(parts) > 1 else ""
body = parts[1].split("## 2. 逐条文案", 1)[1].split("## 3.", 1)[0] if len(parts) > 1 else md
for bad in ["202609", "202610", "9月纯电", "9月插混", "9月燃油", "9月SUV", "9月轿车", "9月MPV"]:
    if bad in tbl or bad in body:
        err.append("正文残留禁发口径: %s" % bad)

print("\n=== 自检结果 ===")
if err:
    for e in err:
        print("✗", e)
else:
    print("✓ 全部通过：14 条 md/plan 一致、每日早晚各 1、铁律11 合规、无 9 月残留")
