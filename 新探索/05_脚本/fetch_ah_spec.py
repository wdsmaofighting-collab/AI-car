# -*- coding: utf-8 -*-
"""抓汽车之家车系参数：长/宽/高/轴距 + 在售年款（Playwright 渲染，免登录）"""
import json
import re
import sys
from playwright.sync_api import sync_playwright

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")

SERIES = {"吉利豪越L": 6978, "奇瑞瑞虎8PRO": 6547}


def grab(pg, name, sid):
    pg.goto("https://www.autohome.com.cn/config/series/%d.html" % sid, timeout=60000,
            wait_until="domcontentloaded")
    pg.wait_for_timeout(6000)
    txt = pg.inner_text("body")
    out = {"series_id": sid, "name": name}
    for key, field in (("长度", "len_mm"), ("宽度", "width_mm"),
                       ("高度", "height_mm"), ("轴距", "wheelbase_mm")):
        m = re.search(key + r"\s*[(（]?mm[)）]?\s*\n?\s*(\d{3,5})", txt)
        out[field] = int(m.group(1)) if m else None
    yrs = re.findall(r"(20\d{2})款", txt)
    out["model_years"] = sorted(set(yrs))[-3:] if yrs else []
    pm = re.search(r"厂商指导价\s*[（(]元[)）]\s*[|｜]?\s*([\d.]+)\s*万", txt)
    out["guide_price_wan"] = float(pm.group(1)) if pm else None
    out["title"] = pg.title()[:60]
    return out


with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    pg = b.new_page(user_agent=UA)
    res = []
    for name, sid in SERIES.items():
        try:
            r = grab(pg, name, sid)
        except Exception as e:
            r = {"name": name, "error": repr(e)[:100]}
        print(json.dumps(r, ensure_ascii=False))
        res.append(r)
    b.close()

path = r"D:\work\副业\ai_-car\新探索\02_参数库\原始\ah_spec_豪越L_瑞虎8PRO.json"
with open(path, "w", encoding="utf-8") as f:
    json.dump(res, f, ensure_ascii=False, indent=1)
print("saved:", path)
