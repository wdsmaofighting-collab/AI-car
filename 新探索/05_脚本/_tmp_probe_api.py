# -*- coding: utf-8 -*-
"""抓车型库页面的异步接口，判断能否批量取车系列表"""
from playwright.sync_api import sync_playwright

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")

hits = []

with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    pg = b.new_page(user_agent=UA, viewport={"width": 1440, "height": 1000})

    def on_resp(r):
        try:
            ct = (r.headers.get("content-type") or "").lower()
            url = r.url
            if "json" in ct or "/ashx/" in url or "api" in url:
                if any(k in url for k in ["price", "car", "series", "brand", "ashx"]):
                    body = ""
                    try:
                        body = r.text()[:300]
                    except Exception:
                        body = "<无body>"
                    hits.append((r.status, url[:130], body))
        except Exception:
            pass

    pg.on("response", on_resp)
    pg.goto("https://www.autohome.com.cn/price/", timeout=45000, wait_until="load")
    pg.wait_for_timeout(6000)
    for i in range(4):
        pg.mouse.wheel(0, 1000)
        pg.wait_for_timeout(800)
    b.close()

print("命中接口:", len(hits))
for st, url, body in hits[:15]:
    print("\n[%s] %s" % (st, url))
    print("   ", body.replace("\n", " ")[:200])
