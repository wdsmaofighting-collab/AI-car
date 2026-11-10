# -*- coding: utf-8 -*-
"""从已知车系参数页扩散收集其他车系 id"""
from playwright.sync_api import sync_playwright

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")

JS = r"""
() => {
  const out = [];
  document.querySelectorAll('a[href*="/config/series/"]').forEach(a => {
    const m = (a.getAttribute('href') || '').match(/config\/series\/(\d+)/);
    if (!m) return;
    const p = a.parentElement;
    const txt = ((p ? p.innerText : '') || a.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 40);
    out.push({id: m[1], txt});
  });
  // 车系卡片：带价格的中文名
  const cards = [];
  document.querySelectorAll('a[href*="autohome.com.cn/"]').forEach(a => {
    const h = a.getAttribute('href') || '';
    const m = h.match(/^\/?(\d{2,6})\/?$/) || h.match(/autohome\.com\.cn\/(\d{2,6})\//);
    const t = (a.innerText || '').replace(/\s+/g, ' ').trim();
    if (m && t && t.length < 30) cards.push({id: m[1], t});
  });
  return {links: out.slice(0, 250), cards: cards.slice(0, 150)};
}
"""

with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    pg = b.new_page(user_agent=UA, viewport={"width": 1440, "height": 1000})
    for sid in [6978, 6547, 8585]:
        pg.goto("https://www.autohome.com.cn/config/series/%d.html" % sid,
                timeout=60000, wait_until="load")
        pg.wait_for_timeout(7000)
        for i in range(6):
            pg.mouse.wheel(0, 1200)
            pg.wait_for_timeout(600)
        d = pg.evaluate(JS)
        print("\n===== series", sid, " links=", len(d["links"]), " cards=", len(d["cards"]))
        seen = set()
        for x in d["links"]:
            if x["id"] in seen:
                continue
            seen.add(x["id"])
            print("   %-6s %s" % (x["id"], x["txt"]))
        print("   -- cards:")
        for x in d["cards"][:40]:
            print("   %-6s %s" % (x["id"], x["t"]))
    b.close()
