# -*- coding: utf-8 -*-
"""P1-a：枚举懂车帝榜单，筛出「吉利」品牌 2026 年在售车系清单（低频请求，防封）

用法：python collect_brand_candidates.py --brand 吉利 --month 202609
产出：新探索/02_参数库/原始/brand_candidates_<brand>_<month>.json
"""
import argparse
import json
import os
import time
import urllib.request

UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Referer": "https://www.dongchedi.com/",
}
API = "https://www.dongchedi.com/motor/pc/car/rank_data"
ENERGY = [(None, "all"), (0, "fuel"), (1, "pure_ev"), (2, "phev"), (3, "erev")]
LEVEL = {"SUV": "10,11,12,13,14", "轿车": "0,1,2,3,4,5", "MPV": "20,21,22,23,24"}
BASE = r"D:\work\副业\ai_-car\新探索"
OUT_DIR = os.path.join(BASE, "02_参数库", "原始")


def fetch(month, energy, level, count=100):
    p = ["month=%s" % month, "count=%s" % count, "rank_data_type=11"]
    if energy is not None:
        p.append("new_energy_type=%s" % energy)
    if level:
        p.append("outter_detail_type=%s" % level)
    url = API + "?" + "&".join(p)
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode("utf-8"))["data"]["list"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--brand", default="吉利")
    ap.add_argument("--month", default="202609")
    ap.add_argument("--delay", type=float, default=1.2, help="每次请求后间隔秒数")
    args = ap.parse_args()

    os.makedirs(OUT_DIR, exist_ok=True)
    agg = {}
    reqs = 0
    for e, e_name in ENERGY:
        for lv, lv_types in LEVEL.items():
            try:
                rows = fetch(args.month, e, lv_types)
            except Exception as ex:
                print("ERR %s/%s: %r" % (e_name, lv, ex))
                time.sleep(args.delay * 2)
                continue
            reqs += 1
            for r in rows:
                sid = r["series_id"]
                if sid not in agg:
                    agg[sid] = {
                        "series_id": sid,
                        "brand": r.get("brand_name"),
                        "series": r.get("series_name"),
                        "image": r.get("image"),
                        "min_price": r.get("min_price"),
                        "max_price": r.get("max_price"),
                        "outter_detail_type": r.get("outter_detail_type"),
                        "levels": [],
                        "energies": [],
                        "count": 0,
                    }
                if lv not in agg[sid]["levels"]:
                    agg[sid]["levels"].append(lv)
                if e_name not in agg[sid]["energies"]:
                    agg[sid]["energies"].append(e_name)
                agg[sid]["count"] += r.get("count") or 0
            print("  %-8s %-4s rows=%d" % (e_name, lv, len(rows)), flush=True)
            time.sleep(args.delay)

    print("\n=== 全量车系数: %d, 请求数: %d ===" % (len(agg), reqs))
    brands = {}
    for v in agg.values():
        brands[v["brand"]] = brands.get(v["brand"], 0) + 1
    print("品牌分布:", json.dumps(brands, ensure_ascii=False))

    hit = [v for v in agg.values() if args.brand in (v["brand"] or "")]
    print("\n=== 命中「%s」: %d 款 ===" % (args.brand, len(hit)))
    for v in sorted(hit, key=lambda x: -x["count"]):
        print("  %-10s %-12s 销量%7d  %s-%s万  %s/%s" % (
            v["brand"], v["series"], v["count"], v["min_price"], v["max_price"],
            "/".join(v["levels"]), "/".join(v["energies"])))

    out = os.path.join(OUT_DIR, "brand_candidates_%s_%s.json" % (args.brand, args.month))
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"brand": args.brand, "month": args.month, "fetched_all": list(agg.values()),
                   "matched": hit}, f, ensure_ascii=False, indent=1)
    print("\n已保存:", out)


if __name__ == "__main__":
    main()
