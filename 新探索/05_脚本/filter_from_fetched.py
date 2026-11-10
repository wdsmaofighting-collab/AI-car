# -*- coding: utf-8 -*-
"""从已落盘的榜单全集里筛指定品牌，避免重复请求（防封）

用法：python filter_from_fetched.py --from <全量json> --brands "奇瑞,星途,捷途,iCAR" --out <输出json>
"""
import argparse
import json
import os

BASE = r"D:\work\副业\ai_-car\新探索"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="src", required=True)
    ap.add_argument("--brands", required=True, help="逗号分隔，精确匹配 brand_name")
    ap.add_argument("--series", default="", help="逗号分隔，精确匹配车系名（可与品牌同时用）")
    ap.add_argument("--out", required=True)
    ap.add_argument("--tag", default="")
    args = ap.parse_args()

    data = json.load(open(args.src, encoding="utf-8"))
    rows = data.get("fetched_all") or []
    want = [b.strip() for b in args.brands.split(",") if b.strip()]
    want_series = [s.strip() for s in args.series.split(",") if s.strip()]

    hit = [v for v in rows if (v.get("brand") or "") in want
           and (not want_series or (v.get("series") or "") in want_series)]
    print("全量 %d 条，指定品牌 %d 个，命中 %d 款" % (len(rows), len(want), len(hit)))

    # 未命中的品牌名提示（用于发现命名差异）
    brands = {}
    for v in rows:
        brands[v.get("brand")] = brands.get(v.get("brand"), 0) + 1
    for b in want:
        if b not in brands:
            print("  [未在榜] %s" % b)

    for v in sorted(hit, key=lambda x: (x.get("brand"), -x.get("count", 0))):
        print("  %-10s %-14s 销量%7d  %s-%s万  %s/%s" % (
            v.get("brand"), v.get("series"), v.get("count", 0), v.get("min_price"),
            v.get("max_price"), "/".join(v.get("levels", [])), "/".join(v.get("energies", []))))

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump({"brands": want, "tag": args.tag, "fetched_all": rows, "matched": hit},
                  f, ensure_ascii=False, indent=1)
    print("已保存:", args.out)


if __name__ == "__main__":
    main()
