# -*- coding: utf-8 -*-
"""定位参数页配置列头的稳定容器"""
from playwright.sync_api import sync_playwright

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")

JS = r"""
() => {
  const clean = s => (s || '').replace(/\s+/g, ' ').trim();
  const r = {};
  // 各候选 class 片段
  ['style_col_title', 'style_header', 'style_car', 'style_name', 'style_th', 'style_top']
    .forEach(k => {
      const els = Array.from(document.querySelectorAll('div[class*="' + k + '"]'));
      if (els.length) r[k] = els.slice(0, 14).map(e => clean(e.innerText).slice(0, 45));
    });
  // 全页含“款”的文本，按长度分组
  const all = [];
  Array.from(document.querySelectorAll('div, a, span')).forEach(e => {
    const t = clean(e.innerText);
    if (t && t.length < 60 && /20\d\d款/.test(t)) all.push(t);
  });
  r['_all'] = all.slice(0, 40);
  return r;
}
"""

with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    pg = b.new_page(user_agent=UA, viewport={"width": 1600, "height": 900})
    for sid in [6019, 6978]:
        try:
            pg.goto("https://www.autohome.com.cn/config/series/%d.html" % sid,
                    timeout=60000, wait_until="load")
            pg.wait_for_timeout(7000)
            d = pg.evaluate(JS)
            print("\n===== series", sid)
            for k, v in d.items():
                if k == "_all":
                    continue
                print("  [%s] %d 个" % (k, len(v)))
                for x in v[:12]:
                    print("      ", x)
            print("  [_all] 样例:")
            for x in d["_all"][:8]:
                print("      ", x)
        except Exception as e:
            print(sid, "失败", e)
    b.close()
