# -*- coding: utf-8 -*-
r"""按「价位段 × 能源大类」把车系归类：X 万预算有哪些电车、哪些油车。

用法：
  python build_price_bands.py                     # 粗表 + 细表都写
  python build_price_bands.py --coarse            # 只写粗表（13 档）
  python build_price_bands.py --show --min 8 --max 12
  python build_price_bands.py --energy 纯电 --show

输出：
  02_参数库\价位段车型清单.csv      粗表：13 档（5万以内 / 5-6 / 6-7 / 7-8 / 8-10 / 10-12 / 12-15 /
                                    15-20 / 20-25 / 25-30 / 30-40 / 40-60 / 60以上）
  02_参数库\价位段车型清单_细.csv   细表：3–30 万每 1 万一段，30–60 万每 5 万一段，60 万以上

口径：
  - 车系级，取该车系「该能源大类」的最低入门价（同一车系既有纯电又有插混时分别计入两类）
  - 数据源：02_参数库\车型配置总表.csv + 02_参数库\补录_豪华车.csv
  - 只落数据，不出图、不进 06_文档、不参与排期选车（与 可对比车型池.csv 相互独立）
"""
import argparse
import collections
import csv
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import week_config as C  # noqa: E402
from build_candidate_pool import _price, MASTER, SUPP  # noqa: E402

OUT_CSV = os.path.join(C.BASE, "02_参数库", "价位段车型清单.csv")
OUT_FINE = os.path.join(C.BASE, "02_参数库", "价位段车型清单_细.csv")

# 粗表：低价段切 1 万宽，往上逐步放大
COARSE = [
    ("5万以内", 0, 5), ("5-6万", 5, 6), ("6-7万", 6, 7), ("7-8万", 7, 8),
    ("8-10万", 8, 10), ("10-12万", 10, 12), ("12-15万", 12, 15), ("15-20万", 15, 20),
    ("20-25万", 20, 25), ("25-30万", 25, 30), ("30-40万", 30, 40), ("40-60万", 40, 60),
    ("60万以上", 60, 9999),
]


def fine_bands():
    """细表：3–30 万每 1 万一段，30–60 万每 5 万一段，60 万以上一档"""
    b = [("%d-%d万" % (lo, lo + 1), lo, lo + 1) for lo in range(3, 30)]
    b += [("%d-%d万" % (lo, lo + 5), lo, lo + 5) for lo in range(30, 60, 5)]
    b.append(("60万以上", 60, 9999))
    return b


ORDER = ["纯电", "插混/增程", "油电混", "纯燃油"]
MAX_SHOW = 20  # 单格车型超过这么多就截断，避免一格刷屏


def energy_class(raw):
    """把总表 8 种能源类型归成 4 大类"""
    e = (raw or "").strip()
    if not e:
        return ""
    if "纯电" in e:
        return "纯电"
    if "插电" in e or "增程" in e:
        return "插混/增程"
    if "油电" in e or "轻混" in e or "48V" in e:
        return "油电混"
    if "汽油" in e or "柴油" in e or "CNG" in e:
        return "纯燃油"
    return ""


def collect():
    """(车系, 能源大类) -> (最低价, 级别, 厂商)"""
    best = {}
    with open(MASTER, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            p = _price(r.get("price"))
            car = (r.get("car") or "").strip()
            cls = energy_class(r.get("能源类型"))
            if p is None or not car or not cls:
                continue
            k = (car, cls)
            if k not in best or p < best[k][0]:
                best[k] = (p, (r.get("级别") or "").strip(), (r.get("厂商") or "").strip())
    if os.path.exists(SUPP):
        with open(SUPP, encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                car = (r.get("车系") or "").strip()
                cls = energy_class(r.get("能源"))
                try:
                    p = float((r.get("指导价万") or "").strip())
                except ValueError:
                    continue
                if not car or not cls:
                    continue
                k = (car, cls)
                if k not in best or p < best[k][0]:
                    best[k] = (p, (r.get("级别") or "").strip(), "")
    return best


def build(best, bands, lo_lim=None, hi_lim=None, only_energy=None):
    groups = collections.defaultdict(list)
    for (car, cls), (p, lv, vendor) in best.items():
        if lo_lim is not None and p < lo_lim:
            continue
        if hi_lim is not None and p >= hi_lim:
            continue
        if only_energy and cls != only_energy:
            continue
        for label, lo, hi in bands:
            if lo <= p < hi:
                groups[(label, cls)].append((p, car, lv))
                break
    rows, seen = [], set()
    for label, lo, hi in bands:
        for cls in ORDER:
            items = sorted(groups.get((label, cls), []))
            if not items or (label, cls) in seen:
                continue
            seen.add((label, cls))
            names = [c for _, c, _ in items[:MAX_SHOW]]
            text = "、".join(names) + ("… 等%d台" % len(items) if len(items) > MAX_SHOW else "")
            rows.append(collections.OrderedDict([
                ("价格段", label),
                ("价格区间(万)", "%.0f-%.0f" % (lo, hi) if hi < 9999 else "%.0f以上" % lo),
                ("能源大类", cls),
                ("车系数", len(items)),
                ("最低价", "%.2f" % items[0][0]),
                ("最高价", "%.2f" % items[-1][0]),
                ("车型", text),
            ]))
    return rows


def write(rows, path):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print("写入 %s（%d 组）" % (path, len(rows)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--min", type=float, default=None, help="只看价格 >= 该值（万）")
    ap.add_argument("--max", type=float, default=None, help="只看价格 < 该值（万）")
    ap.add_argument("--energy", default=None, choices=ORDER, help="只看某一能源大类")
    ap.add_argument("--show", action="store_true", help="只打印，不写文件")
    ap.add_argument("--coarse", action="store_true", help="只写粗表，不写细表")
    a = ap.parse_args()

    best = collect()
    coarse = build(best, COARSE, a.min, a.max, a.energy)
    fine = build(best, fine_bands(), a.min, a.max, a.energy)
    if not coarse:
        print("没有命中任何车系")
        return

    print("粗表 %d 组｜细表 %d 组｜车系记录 %d 条（同车系多能源分别计入）"
          % (len(coarse), len(fine), sum(r["车系数"] for r in coarse)))
    for r in coarse:
        print("%-8s %-6s %3d台  %s" % (r["价格段"], r["能源大类"], r["车系数"], r["车型"][:70]))

    if a.show:
        return
    write(coarse, OUT_CSV)
    if not a.coarse:
        write(fine, OUT_FINE)


if __name__ == "__main__":
    main()
