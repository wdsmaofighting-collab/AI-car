r"""按 8 种对比方式统计可出图数量（纯本地计算）"""
import csv
import collections
import itertools
import json
import re

MASTER = r"D:\work\副业\ai_-car\新探索\02_参数库\车型配置总表.csv"


def num(s):
    if s is None:
        return None
    s = str(s).strip()
    if not s or s in ("-", "暂无"):
        return None
    m = re.findall(r"\d+\.?\d*", str(s).replace(",", ""))
    return float(m[0]) if m else None


rows = list(csv.DictReader(open(MASTER, encoding="utf-8-sig")))
cars = collections.defaultdict(lambda: {"level": None, "prices": [], "years": set(), "energy": set()})
for r in rows:
    c = r["car"]
    cars[c]["level"] = r.get("级别")
    cars[c]["years"].add(r.get("year"))
    e = (r.get("能源类型") or "").strip()
    if e:
        cars[c]["energy"].add(e)
    p = num(r.get("price"))
    if p:
        cars[c]["prices"].append(p)

levels = collections.defaultdict(list)
for c, v in cars.items():
    levels[v["level"]].append(c)

EV = {"纯电动"}
OIL = {"汽油", "柴油", "汽油+48V轻混系统"}


def min_gap(a, b):
    best = None
    for x in cars[a]["prices"]:
        for y in cars[b]["prices"]:
            d = abs(x - y)
            if best is None or d < best:
                best = d
    return best


# A 同价对位：同级别，最优档位价差 <= 0.5 万
A = []
print("=== 同级两两（H 上限）与同价对位（A）===")
for lv, cs in sorted(levels.items(), key=lambda kv: -len(kv[1])):
    n = len(cs)
    h = n * (n - 1) // 2
    ok = 0
    for a, b in itertools.combinations(cs, 2):
        g = min_gap(a, b)
        if g is not None and g <= 0.5:
            ok += 1
            A.append((a, b))
    print(f"  {lv:10s} 车系{n:3d}  同级对{h:5d}  其中同价(<=0.5万){ok:5d}")

# C 越级挑战：级别不同、价差 <= 1 万
ADJ = {
    "小型SUV": {"紧凑型SUV"}, "紧凑型SUV": {"中型SUV", "小型SUV"},
    "中型SUV": {"中大型SUV", "紧凑型SUV"}, "中大型SUV": {"大型SUV", "中型SUV"},
    "大型SUV": {"中大型SUV"},
    "小型车": {"紧凑型车"}, "紧凑型车": {"中型车", "小型车"},
    "中型车": {"中大型车", "紧凑型车"}, "中大型车": {"中型车"},
    "紧凑型MPV": {"中型MPV"}, "中型MPV": {"中大型MPV", "紧凑型MPV"},
    "中大型MPV": {"中型MPV"},
}
C = []
for lv, cs in levels.items():
    for lv2 in ADJ.get(lv, ()):
        for a in cs:
            for b in levels.get(lv2, []):
                g = min_gap(a, b)
                if g is not None and g <= 1.0:
                    C.append((a, b, lv, lv2))
print("\n=== C 越级挑战（相邻级别，价差<=1万）===", len(C))
cc = collections.Counter((x[2], x[3]) for x in C)
for k, v in cc.most_common():
    print("  ", k, v)

# G 纯电 vs 燃油
G = []
for a, b in itertools.combinations(list(cars), 2):
    ea, eb = cars[a]["energy"], cars[b]["energy"]
    if (ea & EV and eb & OIL) or (eb & EV and ea & OIL):
        g = min_gap(a, b)
        if g is not None and g <= 0.5:
            G.append((a, b))
print("\n=== G 纯电 vs 燃油（价差<=0.5万）===", len(G))

# E 三车同框：同级别、同属 2 万宽价格桶、>=3 款
E = 0
ebuckets = collections.Counter()
for lv, cs in levels.items():
    for c in cs:
        for p in {round(x) for x in cars[c]["prices"]}:
            ebuckets[(lv, int(p) // 2)] += 1
for k, n in ebuckets.items():
    if n >= 3:
        E += n * (n - 1) * (n - 2) // 6
print("=== E 三车同框（同级别+2万价格桶，C(n,3)）===", E)
print("   可用桶数（>=3款）", sum(1 for n in ebuckets.values() if n >= 3))

# F 新旧款
F = [c for c, v in cars.items() if len([y for y in v["years"] if y]) >= 2]
print("\n=== F 新旧款（同车系>=2个年款）===", len(F))

# D 单项极限：价格带 x 指标
BANDS = [("10万内", 0, 10), ("10-15万", 10, 15), ("15-20万", 15, 20), ("20-30万", 20, 30), ("30万以上", 30, 99)]
count_in_band = []
for name, lo, hi in BANDS:
    n = 0
    for c, v in cars.items():
        if any(lo <= p < hi for p in v["prices"]):
            n += 1
    count_in_band.append((name, n))
print("\n=== D 各价格带车系数 ===")
for name, n in count_in_band:
    print(f"  {name:8s} {n:3d}")
print("  可出图：带内>=5款的带数 x 指标数")

# 去重后的独特车对
uniq = set()
for a, b in A:
    uniq.add(tuple(sorted((a, b))))
for a, b, _, _ in C:
    uniq.add(tuple(sorted((a, b))))
for a, b in G:
    uniq.add(tuple(sorted((a, b))))
print("\n=== 独特车对（A+C+G 并集）===", len(uniq))
print("A", len(A), "C", len(C), "G", len(G))
