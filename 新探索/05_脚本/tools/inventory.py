# -*- coding: utf-8 -*-
"""数据存量盘点：按形态统计本地能出多少期（只读，不改数据）。

    python tools/inventory.py

输出 stdout 汇总 + tools/data_inventory.json。
用来回答两个问题：这个形态还能出几期、某个指标有多少车系覆盖。
"""
import collections
import csv
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
BASE = os.path.dirname(SCRIPTS)          # 新探索
TOTAL = os.path.join(BASE, "02_参数库", "车型配置总表.csv")
GMAP = os.path.join(BASE, "02_参数库", "集团映射表.csv")
OUTJ = os.path.join(HERE, "data_inventory.json")

EN_MAP = {"纯电动": "纯电", "插电式混合动力": "插混", "增程式": "增程",
          "油电混合": "混动", "汽油": "燃油", "柴油": "燃油",
          "汽油+48V轻混": "燃油", "汽油+CNG": "燃油"}


def num(s):
    if s is None:
        return None
    m = re.search(r"-?\d+(?:\.\d+)?", str(s))
    return float(m.group()) if m else None


def band(p):
    if p is None:
        return None
    if p < 10:
        return "10万内"
    if p < 15:
        return "10-15万"
    if p < 20:
        return "15-20万"
    if p < 30:
        return "20-30万"
    return "30万以上"


def load_cars():
    rows = []
    with open(TOTAL, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            e = (r.get("能源类型") or "").strip()
            rows.append({
                "car": (r.get("car") or "").strip(),
                "brand": (r.get("厂商") or "").strip(),
                "level": (r.get("级别") or "").strip(),
                "en": EN_MAP.get(e, "燃油"),
                "price": num(r.get("price")),
                "wl": num(r.get("WLTC综合油耗(L/100km)") or r.get("NEDC综合油耗(L/100km)")),
                "ev": num(r.get("CLTC纯电续航里程(km)") or r.get("WLTC纯电续航里程(km)")),
                "kwh": num(r.get("百公里耗电量(kWh/100km)")),
                "eco": (r.get("环保标准") or "").strip(),
            })
    # 车系去重：油耗/电耗取最小，续航取最大，价格取最低
    ser = {}
    for r in rows:
        k = r["car"]
        if not k:
            continue
        cur = ser.get(k)
        if cur is None:
            ser[k] = dict(r)
            continue
        for f, better in (("wl", "min"), ("kwh", "min"), ("ev", "max")):
            v = r[f]
            if v is None:
                continue
            if cur[f] is None or (better == "min" and v < cur[f]) or (better == "max" and v > cur[f]):
                cur[f] = v
        if cur["price"] is None or (r["price"] is not None and r["price"] < cur["price"]):
            cur["price"] = r["price"]
    return rows, [v for v in ser.values() if v["level"] and v["price"] is not None]


def main():
    allrows, cars = load_cars()
    res = {"总行数": len(allrows), "车系数": len(cars)}

    cell = collections.Counter((c["en"], c["level"], band(c["price"])) for c in cars)
    b2 = {k: v for k, v in cell.items() if v >= 5}
    res["B2_可用格子数"] = len(b2)
    res["B2_最大格车系数"] = max(b2.values()) if b2 else 0
    res["B2_格明细"] = sorted((["%s/%s/%s" % k, v] for k, v in b2.items()),
                              key=lambda x: -x[1])[:15]

    pair = collections.Counter()
    for c in cars:
        if c["en"] in ("纯电", "增程", "插混") and c["kwh"] is not None:
            pair[("电耗", c["level"], band(c["price"]))] += 1
        if c["en"] == "燃油" and c["wl"] is not None:
            pair[("油耗", c["level"], band(c["price"]))] += 1
    cells = pairs = 0
    for _k, n in pair.items():
        if n >= 2:
            pairs += n * (n - 1) // 2
            cells += 1
    res["A2_可配格子数"] = cells
    res["A2_理论配对数"] = pairs
    res["纯电_电耗+续航齐全车系"] = len(
        [c for c in cars if c["en"] == "纯电" and c["kwh"] is not None and c["ev"] is not None])
    res["燃油_油耗齐全车系"] = len([c for c in cars if c["en"] == "燃油" and c["wl"] is not None])

    gmap = {}
    if os.path.exists(GMAP):
        with open(GMAP, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                gmap[(r.get("brand") or "").strip()] = (r.get("group") or "").strip()
    gcount = collections.Counter()
    for c in cars:
        g = gmap.get(c["brand"]) or gmap.get(c["brand"].replace("汽车", ""))
        if g:
            gcount[g] += 1
    big = {g: n for g, n in gcount.items() if n >= 10}
    res["B4_集团数"] = len(gcount)
    res["B4_可对撞集团数(>=10车系)"] = len(big)
    res["B4_理论配对数"] = len(big) * (len(big) - 1) // 2 if len(big) >= 2 else 0
    res["B4_集团明细"] = sorted([list(x) for x in big.items()], key=lambda x: -x[1])[:12]

    n = len(cars) or 1
    res["覆盖率"] = {
        "级别": round(sum(1 for c in cars if c["level"]) / n * 100, 1),
        "价格": round(sum(1 for c in cars if c["price"] is not None) / n * 100, 1),
        "WLTC油耗": round(sum(1 for c in cars if c["wl"] is not None) / n * 100, 1),
        "CLTC续航": round(sum(1 for c in cars if c["ev"] is not None) / n * 100, 1),
        "百公里电耗": round(sum(1 for c in cars if c["kwh"] is not None) / n * 100, 1),
        "环保标准": round(sum(1 for c in cars if c["eco"]) / n * 100, 1),
    }
    with open(OUTJ, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    print("\n已写 %s" % OUTJ)


if __name__ == "__main__":
    main()