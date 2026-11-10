# -*- coding: utf-8 -*-
"""定位表头行：看数据行的父容器结构"""
from playwright.sync_api import sync_playwright

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")

JS = r"""
function () {
  var clean = function (s) { return (s || '').replace(/\s+/g, ' ').trim(); };
  var rows = Array.prototype.slice.call(document.querySelectorAll('div[class*="style_row"]'));
  var first = rows[0] || null;
  var out = { rowCount: rows.length, ncol: 0, parentClass: '', kids: [] };
  if (first) {
    var kids = Array.prototype.slice.call(first.children);
    var cols = [];
    for (var i = 0; i < kids.length; i++) {
      if ((kids[i].className || '').indexOf('style_col') >= 0) cols.push(kids[i]);
    }
    out.ncol = cols.length;
    var par = first.parentElement;
    if (par) {
      out.parentClass = String(par.className || '').slice(0, 70);
      var pk = Array.prototype.slice.call(par.children).slice(0, 5);
      for (var j = 0; j < pk.length; j++) {
        out.kids.push({ i: j, cls: String(pk[j].className || '').slice(0, 50),
                        txt: clean(pk[j].innerText).slice(0, 150) });
      }
    }
  }
  return out;
}
"""

with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    pg = b.new_page(user_agent=UA, viewport={"width": 1600, "height": 900})
    for sid in [6004, 6814, 6978]:
        pg.goto("https://www.autohome.com.cn/config/series/%d.html" % sid,
                timeout=60000, wait_until="load")
        pg.wait_for_timeout(7000)
        d = pg.evaluate(JS)
        print("\n===== %d  rows=%d  ncol=%d" % (sid, d["rowCount"], d["ncol"]))
        print("  parent class:", d["parentClass"])
        for k in d["kids"]:
            print("   child%d [%s] %s" % (k["i"], k["cls"], k["txt"]))
    b.close()
