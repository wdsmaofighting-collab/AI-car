# -*- coding: utf-8 -*-
"""探测汽车之家车型库能否批量拿到车系 id"""
from playwright.sync_api import sync_playwright

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")

JS = r"""
() => {
  const out = [];
  document.querySelectorAll('a[href]').forEach(a => {
    const h = a.getAttribute('href') || '';
    const t = (a.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 20);
    if (/price\/brand-|config\/series|price\/series/.test(h)) out.push({h, t});
  });
  return out.slice(0, 60);
}
"""

with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    pg = b.new_page(user_agent=UA, viewport={"width": 1440, "height": 900})
    for url in ["https://www.autohome.com.cn/price/",
                "https://www.autohome.com.cn/price/brand-33.html"]:
        print("\n=====", url)
        try:
            pg.goto(url, timeout=45000, wait_until="load")
            pg.wait_for_timeout(5000)
            d = pg.evaluate(JS)
            print("链接数:", len(d))
            for x in d[:25]:
                print("   %-45s %s" % (x["h"], x["t"]))
        except Exception as e:
            print("失败:", e)
    b.close()
