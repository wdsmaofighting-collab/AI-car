# -*- coding: utf-8 -*-
"""诊断：无 2025+ 档位的车型，页面到底显示了什么"""
import csv
import os
import re
from playwright.sync_api import sync_playwright

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")

JS = r"""
function () {
  var clean = function (s) { return (s || '').replace(/\s+/g, ' ').trim(); };
  var h = document.querySelector('div[class*="style_table_head"]');
  var chips = [];
  var els = Array.prototype.slice.call(document.querySelectorAll('div, span, a'));
  for (var i = 0; i < els.length; i++) {
    var t = clean(els[i].innerText);
    if (t.length > 0 && t.length < 40 && /^(年款|排量|座位数|在售|停售|全部)/.test(t)) chips.push(t);
  }
  return { head: h ? clean(h.innerText).slice(0, 400) : '', chips: chips.slice(0, 20),
           title: document.title };
}
"""

BASE = r"D:\work\副业\ai_-car\新探索"
MAP = os.path.join(BASE, "02_参数库", "原始", "ah_id_map.csv")
TARGETS = ["领克09", "坦克300", "捷途X70", "iCAR V27", "吉利银河A7 EV", "睿蓝7",
           "领克08 EM-P", "哈弗猛龙燃油版"]

m = {r["display_name"]: r for r in csv.DictReader(open(MAP, encoding="utf-8-sig", newline=""))}
with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    pg = b.new_page(user_agent=UA, viewport={"width": 1600, "height": 900})
    for name in TARGETS:
        r = m.get(name)
        if not r:
            print(name, "无映射")
            continue
        pg.goto("https://www.autohome.com.cn/config/series/%s.html" % r["ah_id"],
                timeout=60000, wait_until="load")
        pg.wait_for_timeout(6500)
        d = pg.evaluate(JS)
        yrs = re.findall(r"(\d{4})款", d["head"])
        print("\n===== %s (id=%s, page=%s)" % (name, r["ah_id"], r["ah_series"]))
        print("  标题:", d["title"][:50])
        print("  档位年份:", yrs)
        print("  chips:", " | ".join(d["chips"]))
        print("  head:", d["head"][:220])
    b.close()
