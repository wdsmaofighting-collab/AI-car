import csv, json, collections

BASE = r"D:\work\副业\ai_-car\新探索"
mas = list(csv.DictReader(open(BASE + r"\02_参数库\车型配置总表.csv", encoding="utf-8-sig")))
pool = json.load(open(BASE + r"\02_参数库\候选车系池_懂车帝740.json", encoding="utf-8"))
heat = {}
for it in (pool if isinstance(pool, list) else pool.get("cars", [])):
    if isinstance(it, dict):
        n = it.get("series") or ""
        c = it.get("count") or 0
        if n and isinstance(c, (int, float)):
            heat[n] = c


def h_of(car):
    if car in heat:
        return heat[car]
    best = 0
    for k, v in heat.items():
        if k and (k in car or car in k) and len(k) >= 4:
            best = max(best, v)
    return best

by = collections.defaultdict(list)
for r in mas:
    by[r["car"]].append(r)

def low(car):
    ps = []
    for r in by[car]:
        s = (r.get("price") or "").replace("万", "").strip()
        try:
            ps.append(float(s))
        except Exception:
            pass
    return min(ps) if ps else None

ROWS = []
for car, rs in by.items():
    p = low(car)
    if p is None:
        continue
    ROWS.append({"car": car, "lv": rs[0].get("级别") or "", "low": p,
                 "n": len(rs), "heat": h_of(car)})

USED = {"大众朗逸", "日产轩逸", "比亚迪元UP", "零跑A10", "吉利银河星愿", "大众速腾",
        "丰田凯美瑞", "大众帕萨特", "比亚迪宋ProDM", "长安启源Q05",
        "吉利豪越L", "奇瑞瑞虎8PRO", "哈弗H6"}

for lv, band in [("紧凑型车", (7, 10)), ("紧凑型SUV", (9, 12)), ("中型车", (15, 20)),
                 ("小型SUV", (7, 10)), ("中大型SUV", (20, 26))]:
    rows = [r for r in ROWS if r["lv"] == lv and band[0] <= r["low"] < band[1]]
    rows.sort(key=lambda r: -r["heat"])
    print("\n=== %s %d-%d万 候选 %d 台 ===" % (lv, band[0], band[1], len(rows)))
    for r in rows[:8]:
        print("  %-14s 起价%5.2f万  档%d  热度%-8s %s" % (
            r["car"], r["low"], r["n"], r["heat"], "已用" if r["car"] in USED else ""))
