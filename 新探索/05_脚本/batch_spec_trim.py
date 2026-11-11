# -*- coding: utf-8 -*-
"""批量抓取 96 款的按档位参数（表头取 style_table_head）"""
import csv
import json
import os
import re
import time
from playwright.sync_api import sync_playwright

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")

JS = r"""
function () {
  var clean = function (s) { return (s || '').replace(/\s+/g, ' ').trim(); };
  var rows = Array.prototype.slice.call(document.querySelectorAll('div[class*="style_row"]'));
  var body = [];
  for (var i = 0; i < rows.length; i++) {
    var kids = Array.prototype.slice.call(rows[i].children);
    var arr = [];
    for (var j = 0; j < kids.length; j++) {
      if ((kids[j].className || '').indexOf('style_col') >= 0) arr.push(clean(kids[j].innerText));
    }
    if (arr.length > 1) body.push(arr);
  }
  var headEl = document.querySelector('div[class*="style_table_head"]');
  var head = headEl ? clean(headEl.innerText) : '';
  return { body: body, head: head };
}
"""

BASE = r"D:\work\副业\ai_-car\新探索"
RAW = os.path.join(BASE, "02_参数库", "原始")
OUT_DIR = os.path.join(BASE, "02_参数库", "分档参数")
MAP = os.path.join(RAW, "ah_id_map.csv")

NOISE = ["计算器", "询底价", "钉在左侧", "对比", "高亮不同参数", "隐藏相同参数", "隐藏暂无内容"]


def parse(d, display):
    body = d["body"]
    head = d["head"]
    if not body or not head:
        return None, "空数据"
    m = re.search(r"共(\d+)款车型", head)
    n_car = int(m.group(1)) if m else -1
    ncol = max(len(r) for r in body)
    trims = [t.strip() for t in re.findall(r"钉在左侧\s*(.*?)\s*对比", head)]
    if not trims:
        return None, "表头无配置名"
    if len(trims) != ncol - 1:
        return None, "表头%d / 列%d 不一致" % (len(trims), ncol - 1)
    if n_car != len(trims):
        return None, "共N款=%d / 解析%d 不一致" % (n_car, len(trims))

    fields = []
    for r in body:
        if r[0] and r[0] not in fields:
            fields.append(r[0])

    def cell(r, i):
        v = r[i] if i < len(r) else ""
        for w in NOISE:
            v = v.replace(w, "")
        return v.strip()

    rows = []
    for idx, trim in enumerate(trims, start=1):
        mm = re.match(r"^(.+?)\s*(\d{4})款\s*(.*)$", trim)
        if mm:
            year = mm.group(2) + "款"
            short = mm.group(3).strip()
            full = "%s %s %s" % (display, year, short)
        else:
            year, short, full = "", trim, display + " " + trim
        rec = {"full_name": full, "car": display, "year": year, "trim": short,
               "price": cell(body[0], idx)}
        for f in fields:
            for r in body:
                if r[0] == f:
                    rec[f] = cell(r, idx)
                    break
        rows.append(rec)
    return {"fields": fields, "rows": rows}, ""


def main():
    rows = list(csv.DictReader(open(MAP, encoding="utf-8-sig", newline="")))
    os.makedirs(OUT_DIR, exist_ok=True)
    ok, fail, skip = [], [], 0
    t0 = time.time()
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page(user_agent=UA, viewport={"width": 1600, "height": 900})
        for n, r in enumerate(rows, 1):
            ah = r["ah_id"]
            if str(r.get("hit", "")).endswith("!"):
                print("[%d/%d] %s 待核映射，跳过" % (n, len(rows), r["display_name"]), flush=True)
                continue
            path = os.path.join(OUT_DIR, "ah_trims_%s.csv" % ah)
            if os.path.exists(path) and os.path.getsize(path) > 5000:
                skip += 1
                print("[%d/%d] %s 已存在跳过" % (n, len(rows), r["display_name"]), flush=True)
                continue
            try:
                pg.goto("https://www.autohome.com.cn/config/series/%s.html" % ah,
                        timeout=60000, wait_until="load")
                pg.wait_for_timeout(6500)
                d = pg.evaluate(JS)
                res, err = parse(d, r["display_name"])
                if not res:
                    fail.append((r["display_name"], ah, err))
                    print("[%d/%d] %s 失败: %s" % (n, len(rows), r["display_name"], err), flush=True)
                    continue
                cols = ["full_name", "car", "year", "trim", "price"] + res["fields"]
                with open(path, "w", encoding="utf-8-sig", newline="") as f:
                    w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
                    w.writeheader()
                    w.writerows(res["rows"])
                json.dump({"car": r["display_name"], "ah_id": ah, "n_trim": len(res["rows"]),
                           "fields": res["fields"], "rows": res["rows"]},
                          open(os.path.join(OUT_DIR, "ah_trims_%s.json" % ah), "w",
                               encoding="utf-8"), ensure_ascii=False, indent=1)
                ok.append((r["display_name"], ah, len(res["rows"])))
                print("[%d/%d] %s %d档 %.0fs" % (n, len(rows), r["display_name"],
                                                 len(res["rows"]), time.time() - t0), flush=True)
            except Exception as e:
                fail.append((r["display_name"], ah, str(e)[:80]))
                print("[%d/%d] %s 异常 %s" % (n, len(rows), r["display_name"], str(e)[:50]), flush=True)
            time.sleep(1.2)
        b.close()

    print("\n=== 成功 %d / 跳过 %d / 失败 %d / 用时 %.1f 分钟 ==="
          % (len(ok), skip, len(fail), (time.time() - t0) / 60))
    for x in fail:
        print("  失败:", x)


if __name__ == "__main__":
    main()
