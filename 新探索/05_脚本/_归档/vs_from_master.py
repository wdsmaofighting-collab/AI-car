# -*- coding: utf-8 -*-
"""从车型配置总表出对比图（新版式）：自动选同价档位 + 10 项大众参数

用法：
  python vs_from_master.py --a "吉利豪越L" --b "奇瑞瑞虎8PRO"
"""
import argparse
import csv
import json
import os
import statistics
import subprocess
import sys

BASE = r"D:\work\副业\ai_-car\新探索"
MASTER = os.path.join(BASE, "02_参数库", "车型配置总表.csv")
CAR_DIR = os.path.join(BASE, "01_素材库", "车图")
OUT_DIR = os.path.join(BASE, "03_对比方案")
SCRIPT2 = os.path.join(BASE, "05_脚本", "make_vs_card2.py")


def fnum(s):
    try:
        return float(str(s).replace("万", "").replace(",", "").strip())
    except Exception:
        return None


def dims(r):
    s = (r.get("长*宽*高(mm)") or "").replace("×", "*")
    p = [x for x in s.split("*") if x.strip()]
    if len(p) == 3:
        try:
            return [int(float(x)) for x in p]
        except Exception:
            pass
    return [0, 0, 0]


def intv(v):
    try:
        return int(float(str(v).replace(",", "")))
    except Exception:
        return 0


def g(r, *keys):
    for k in keys:
        v = (r.get(k) or "").strip()
        if v and v != "-":
            return v
    return ""


def latest_pool(rows, car):
    ts = [r for r in rows if r["car"] == car and fnum(r["price"])]
    if not ts:
        raise SystemExit("总表里没有 %s" % car)
    years = sorted({r["year"] for r in ts if r["year"]})
    return ([r for r in ts if r["year"] == years[-1]] if years else ts), (years[-1] if years else ""), len(ts)


def med(rows, car):
    pool, _, _ = latest_pool(rows, car)
    return statistics.median([fnum(r["price"]) for r in pool])


def pair(rows, a, b):
    """两车最新年款档位里：先锚定中位价中点，再取价差最小的组合"""
    pa, ya, na = latest_pool(rows, a)
    pb, yb, nb = latest_pool(rows, b)
    target = (med(rows, a) + med(rows, b)) / 2
    best = None
    for ra in pa:
        for rb in pb:
            x, y = fnum(ra["price"]) or 0, fnum(rb["price"]) or 0
            score = abs(x - y) + 0.5 * abs((x + y) / 2 - target)
            if best is None or score < best[0]:
                best = (score, ra, rb)
    return best[1], best[2], ya, yb, na, nb


def fmt_size(v):
    return v.replace("*", "×")


def fmt_trans(r):
    t = g(r, "变速箱类型").replace("变速箱", "")
    for x in ("(DCT)", "(AT)", "(CVT)", "(MT)"):
        t = t.replace(x, "")
    if "单速" in t or "固定齿比" in t:
        return "单速"
    n = g(r, "挡位个数")
    if n and "挡" not in t:
        return "%s挡%s" % (n, t)
    return t


def fmt_power(r):
    d = g(r, "排量(L)")
    h = g(r, "最大马力(Ps)") or g(r, "系统综合马力(Ps)") or g(r, "电动机总马力(Ps)")
    e = g(r, "能源类型")
    if d:
        tag = "%sT" % d.rstrip("0").rstrip(".") if d.replace(".", "").isdigit() else d
        if float(d) < 1.0:
            tag = "%sL" % d
    elif "增程" in e or "插混" in e or "插电" in e:
        tag = "插混"
    else:
        tag = "纯电"
    return "%s · %s马力" % (tag, h) if h else tag


def fmt_box(v):
    return v.replace("-", "–") + "L" if v and "L" not in v else v


def fmt_warranty(v):
    v = v.replace("或", "/").replace("万公里", "万km").replace("公里", "km")
    for cn, num in (("四", "4"), ("三", "3"), ("五", "5")):
        v = v.replace(cn + "年", num + "年")
    return v


def fmt_fuel(v):
    try:
        return "%.1fL/100km" % float(v)
    except Exception:
        return (v + "L/100km") if v else ""


def build_rows(ra, rb):
    rows = []

    def add(label, va, vb):
        if va and vb:
            rows.append([label, va, vb])

    add("车身尺寸", fmt_size(g(ra, "长*宽*高(mm)")), fmt_size(g(rb, "长*宽*高(mm)")))
    add("轴距", (g(ra, "轴距(mm)") + "mm") if g(ra, "轴距(mm)") else "", (g(rb, "轴距(mm)") + "mm") if g(rb, "轴距(mm)") else "")
    add("座位", (g(ra, "座位数(个)") + "座") if g(ra, "座位数(个)") else "", (g(rb, "座位数(个)") + "座") if g(rb, "座位数(个)") else "")
    add("动力", fmt_power(ra), fmt_power(rb))
    add("变速箱", fmt_trans(ra), fmt_trans(rb))
    add("油耗", fmt_fuel(g(ra, "WLTC综合油耗(L/100km)")), fmt_fuel(g(rb, "WLTC综合油耗(L/100km)")))
    add("纯电续航", (g(ra, "CLTC纯电续航里程(km)") + "km") if g(ra, "CLTC纯电续航里程(km)") else "",
        (g(rb, "CLTC纯电续航里程(km)") + "km") if g(rb, "CLTC纯电续航里程(km)") else "")
    add("快充", (g(ra, "电池快充时间(小时)") + "h") if g(ra, "电池快充时间(小时)") else "",
        (g(rb, "电池快充时间(小时)") + "h") if g(rb, "电池快充时间(小时)") else "")
    add("后备厢", fmt_box(g(ra, "后备厢容积(L)")), fmt_box(g(rb, "后备厢容积(L)")))
    add("中控屏", g(ra, "中控屏幕尺寸"), g(rb, "中控屏幕尺寸"))
    add("整备质量", (g(ra, "整备质量(kg)") + "kg") if g(ra, "整备质量(kg)") else "", (g(rb, "整备质量(kg)") + "kg") if g(rb, "整备质量(kg)") else "")
    add("质保", fmt_warranty(g(ra, "整车质保")), fmt_warranty(g(rb, "整车质保")))
    add("驱动", g(ra, "驱动方式"), g(rb, "驱动方式"))
    return rows[:10]


def build(rows, car, r):
    d = dims(r)
    return {
        "name": car,
        "trim": r["trim"], "year": r["year"], "file": r["file"],
        "img": os.path.join(CAR_DIR, r["file"]),
        "price": "%g万" % (fnum(r["price"]) or 0),
        "spec": {"len_mm": d[0], "width_mm": d[1], "height_mm": d[2],
                 "wheelbase_mm": intv(r.get("轴距(mm)")),
                 "price": fnum(r["price"]) or 0},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    ap.add_argument("--sub", default="")
    ap.add_argument("--title", default="")
    args = ap.parse_args()

    rows = list(csv.DictReader(open(MASTER, encoding="utf-8-sig", newline="")))
    ra, rb, ya, yb, na, nb = pair(rows, args.a, args.b)

    A = build(rows, args.a, ra)
    B = build(rows, args.b, rb)
    params = build_rows(ra, rb)
    pa, pb = A["spec"]["price"], B["spec"]["price"]

    if args.title:
        title = args.title
    else:
        title = "%s PK %s" % (args.a, args.b)
    if args.sub:
        sub = args.sub
    elif abs(pa - pb) < 0.01:
        sub = "同为 %g 万，谁更值？" % pa
    else:
        sub = "%g 万 vs %g 万，谁更值？" % (pa, pb)

    data = {"title": title, "sub": sub, "a": A, "b": B, "rows": params,
            "foot": ""}
    stem = "%s_vs_%s" % (args.a, args.b)
    os.makedirs(OUT_DIR, exist_ok=True)
    jp = os.path.join(OUT_DIR, stem + ".json")
    with open(jp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    out = os.path.join(OUT_DIR, stem + "_对比图.png")
    print("A: %s | %s %s | %s" % (args.a, ra["year"], ra["trim"], A["price"]))
    print("B: %s | %s %s | %s" % (args.b, rb["year"], rb["trim"], B["price"]))
    print("参数行 %d:" % len(params))
    for p in params:
        print("   %-8s %-24s %-24s" % (p[0], p[1], p[2]))
    for p in (A["img"], B["img"]):
        if not os.path.exists(p):
            raise SystemExit("找不到车图: %s" % p)

    subprocess.run([sys.executable, SCRIPT2, "--json", jp, "--out", out], check=True)


if __name__ == "__main__":
    main()
