# -*- coding: utf-8 -*-
"""拉汽车之家品牌树，匹配 96 款的 ah_id"""
import csv
import json
import os
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
URL = "https://www.autohome.com.cn/web-main/car/web/price/treeMenu?extendseries=1"
BASE = r"D:\work\副业\ai_-car\新探索"
RAW = os.path.join(BASE, "02_参数库", "原始")
CSV = os.path.join(BASE, "02_参数库", "车型素材库_合计.csv")
OUTMAP = os.path.join(BASE, "02_参数库", "原始", "ah_id_map.csv")

# 懂车帝品牌 -> 汽车之家品牌候选
BRAND_ALIAS = {
    "吉利汽车": ["吉利汽车", "吉利"],
    "吉利银河": ["吉利银河", "吉利汽车"],
    "睿蓝汽车": ["睿蓝汽车", "睿蓝"],
    "五菱汽车": ["五菱汽车", "五菱"],
    "奇瑞风云": ["奇瑞风云", "奇瑞"],
    "捷途山海": ["捷途山海", "捷途"],
    "奇瑞QQ": ["奇瑞QQ", "奇瑞"],
}


def norm(s):
    return (s or "").replace(" ", "").replace("-", "").replace("·", "").replace("　", "").lower()


def main():
    req = urllib.request.Request(URL, headers={"User-Agent": UA,
                                               "Referer": "https://www.autohome.com.cn/price/"})
    d = json.loads(urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore"))
    os.makedirs(RAW, exist_ok=True)
    json.dump(d, open(os.path.join(RAW, "ah_tree.json"), "w", encoding="utf-8"),
              ensure_ascii=False)

    brands, series_all = {}, []
    for g in d.get("result") or []:
        for b in g.get("branditems", []):
            for f in b.get("fctitems", []) or []:
                for s in f.get("seriesitems", []) or []:
                    brands.setdefault(norm(b["name"]), b["name"])
                    series_all.append({"bid": b["id"], "brand": b["name"],
                                       "sid": s["id"], "name": s["name"],
                                       "state": s.get("state"), "spec": s.get("speccount")})

    print("品牌 %d 个，车系 %d 条" % (len(brands), len(series_all)))

    rows = list(csv.DictReader(open(CSV, encoding="utf-8-sig", newline="")))
    mapping, miss = [], []
    for r in rows:
        cand_brands = BRAND_ALIAS.get(r["brand"], [r["brand"]])
        nb = norm(r["series"])
        best = None
        for cb in cand_brands:
            for s in series_all:
                if norm(s["brand"]) != norm(cb):
                    continue
                if norm(s["name"]) == nb:
                    if not best or (s["spec"] or 0) > (best["spec"] or 0):
                        best = s
        if not best:   # 退一步：全局同名
            for s in series_all:
                if norm(s["name"]) == nb:
                    best = s
                    break
        if best:
            mapping.append({"file": r["file"], "display_name": r["display_name"],
                            "brand": r["brand"], "series": r["series"],
                            "ah_brand": best["brand"], "ah_series": best["name"],
                            "ah_id": best["sid"], "spec": best["spec"]})
        else:
            miss.append((r["display_name"], r["brand"], r["series"]))

    with open(OUTMAP, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(mapping[0].keys()))
        w.writeheader()
        w.writerows(mapping)

    print("匹配成功 %d / %d，未匹配 %d" % (len(mapping), len(rows), len(miss)))
    if miss:
        print("未匹配:")
        for m in miss:
            print("   ", m)
    print("映射表:", OUTMAP)


if __name__ == "__main__":
    main()
