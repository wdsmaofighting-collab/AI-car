# -*- coding: utf-8 -*-
"""拉品牌树接口，检查是否含车系 id"""
import json
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")

URL = "https://www.autohome.com.cn/web-main/car/web/price/treeMenu?extendseries=1"

req = urllib.request.Request(URL, headers={"User-Agent": UA,
                                           "Referer": "https://www.autohome.com.cn/price/"})
raw = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")
d = json.loads(raw)
res = d.get("result") or []
print("首字母分组:", len(res))
if res:
    b0 = res[0]["branditems"][0]
    print("第一个品牌键:", list(b0.keys()))
    print("品牌数:", sum(len(g["branditems"]) for g in res))
    print("样例:", json.dumps(b0, ensure_ascii=False)[:600])
