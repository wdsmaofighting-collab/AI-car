# -*- coding: utf-8 -*-
"""全量导出某车系参数页的所有字段（最低配值），并按分类整理

用法：python spec_dump.py --id 6978 --name 吉利豪越L
"""
import argparse
import json
import os
from playwright.sync_api import sync_playwright

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")

JS_ROWS = r"""
() => {
  const clean = s => (s || '').replace(/\s+/g, ' ').trim();
  const rows = Array.from(document.querySelectorAll('div[class*="style_row"]'));
  return rows.map(r => {
    const cols = Array.from(r.querySelectorAll('div[class*="style_col"]'));
    return {n: cols.length,
            k: cols[0] ? clean(cols[0].innerText) : '',
            v: cols[1] ? clean(cols[1].innerText) : ''};
  });
}
"""

CATS = ["基本参数", "车身", "发动机", "电动机", "变速箱", "底盘转向", "车轮制动",
        "被动安全", "主动安全", "驾驶操控", "驾驶硬件", "驾驶功能",
        "外观/防盗", "内部配置", "座椅配置", "多媒体配置", "灯光配置",
        "玻璃/后视镜", "空调/冰箱", "智能化配置", "选装包", "电池/充电"]

BASE = r"D:\work\副业\ai_-car\新探索"
RAW = os.path.join(BASE, "02_参数库", "原始")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", type=int, required=True)
    ap.add_argument("--name", default="车型")
    ap.add_argument("--wait", type=int, default=6000)
    args = ap.parse_args()

    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page(user_agent=UA, viewport={"width": 1440, "height": 900})
        pg.goto("https://www.autohome.com.cn/config/series/%d.html" % args.id,
                timeout=60000, wait_until="load")
        pg.wait_for_timeout(args.wait)
        rows = pg.evaluate(JS_ROWS)
        # 配置档位数量：表头车型列
        b.close()

    cur = "其他"
    groups, seen = {}, set()
    data = {}
    for r in rows:
        k, v = r["k"], r["v"]
        if not k:
            continue
        if k in CATS and (not v or v == k):
            cur = k
            continue
        if k in seen:          # 同名字段只留首个（最低配）
            continue
        seen.add(k)
        groups.setdefault(cur, []).append({"k": k, "v": v})
        data[k] = v

    total = sum(len(x) for x in groups.values())
    print("=== %s (ah_id=%d) 共提取 %d 个字段 ===" % (args.name, args.id, total))
    for cat, items in groups.items():
        if not items:
            continue
        print("\n【%s】%d 项" % (cat, len(items)))
        for it in items:
            print("   %-26s %s" % (it["k"][:26], it["v"][:44]))

    os.makedirs(RAW, exist_ok=True)
    out = os.path.join(RAW, "ah_full_%d.json" % args.id)
    json.dump({"name": args.name, "ah_id": args.id, "total": total,
               "groups": groups, "data": data}, open(out, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("\n已保存:", out)


if __name__ == "__main__":
    main()
