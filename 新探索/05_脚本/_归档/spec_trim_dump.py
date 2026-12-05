# -*- coding: utf-8 -*-
"""按配置档位导出参数：一个档位一行，列为全部参数字段

用法：python spec_trim_dump.py --id 6978 --name 吉利豪越L
"""
import argparse
import csv
import json
import os
import re
from playwright.sync_api import sync_playwright

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")

JS = r"""
() => {
  const clean = s => (s || '').replace(/\s+/g, ' ').trim();
  const rows = Array.from(document.querySelectorAll('div[class*="style_row"]'));
  const body = rows.map(r => {
    const kids = Array.from(r.children)
      .filter(c => (c.className || '').includes('style_col'));
    return kids.map(c => clean(c.innerText));
  }).filter(a => a.length > 1);
  // 表头档位名：全页扫，满足「XX 20xx款 ...」的文本
  const heads = [];
  Array.from(document.querySelectorAll('div, a, span')).forEach(e => {
    const t = clean(e.innerText);
    if (t && t.length < 60) heads.push(t);
  });
  return {body, heads};
}
"""

BASE = r"D:\work\副业\ai_-car\新探索"
OUT_DIR = os.path.join(BASE, "02_参数库", "分档参数")

NOISE = ["计算器", "询底价", "钉在左侧", "对比"]
HEAD_RE = re.compile(r"^\S+\s*20\d\d款\s+")   # 「款」后必须还有档位名，排除年款切换 tab


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", type=int, required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--wait", type=int, default=7000)
    args = ap.parse_args()

    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page(user_agent=UA, viewport={"width": 1600, "height": 900})
        pg.goto("https://www.autohome.com.cn/config/series/%d.html" % args.id,
                timeout=60000, wait_until="load")
        pg.wait_for_timeout(args.wait)
        d = pg.evaluate(JS)
        b.close()

    body = d["body"]
    ncol = max(len(r) for r in body)
    # 档位名去重 + 顺序（只保留不带修饰词的纯名称，按出现先后）
    trims = []
    for t in d["heads"]:
        tt = t
        for w in NOISE:
            tt = tt.replace(w, "")
        tt = tt.strip()
        if HEAD_RE.match(tt) and tt not in trims:
            trims.append(tt)
    # 校验：档位数应等于最大列数-1
    if len(trims) != ncol - 1:
        raise SystemExit("档位名 %d 个，数据列 %d 个，不一致，先修正表头提取"
                         % (len(trims), ncol - 1))

    # 字段收集
    fields, seen = [], set()
    for r in body:
        k = r[0]
        if k and k not in seen:
            seen.add(k)
            fields.append(k)

    def cell(r, i):
        v = r[i] if i < len(r) else ""
        for w in NOISE:
            v = v.replace(w, "")
        return v.strip()

    rows = []
    for idx, trim in enumerate(trims, start=1):
        m = re.match(r"^\S+\s*(\d{4})款\s*(.*)$", trim)
        year = m.group(1) + "款" if m else ""
        short = re.sub(r"^\S+\s*\d{4}款", "", trim).strip()
        rec = {"full_name": args.name + " " + trim.split(" ", 1)[1] if m else args.name + " " + trim,
               "car": args.name, "year": year, "trim": short,
               "price": cell(body[0], idx)}
        for f in fields:
            for r in body:
                if r[0] == f:
                    rec[f] = cell(r, idx)
                    break
        rows.append(rec)

    os.makedirs(OUT_DIR, exist_ok=True)
    out = os.path.join(OUT_DIR, "ah_trims_%d.csv" % args.id)
    cols = ["full_name", "car", "year", "trim", "price"] + fields
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)

    jout = os.path.join(OUT_DIR, "ah_trims_%d.json" % args.id)
    json.dump({"car": args.name, "ah_id": args.id, "n_trim": len(rows),
               "fields": fields, "rows": rows},
              open(jout, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("车型=%s  档位数=%d  字段数=%d" % (args.name, len(rows), len(fields)))
    for r in rows:
        print("  %-42s 指导价=%s" % (r["full_name"], r["price"]))
    print("已保存:", out)
    print("已保存:", jout)


if __name__ == "__main__":
    main()
