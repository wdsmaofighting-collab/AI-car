# -*- coding: utf-8 -*-
"""只查 MPV：服务端 outter_detail_type 过滤能拿到多少款"""
import json, urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36",
      "Referer": "https://www.dongchedi.com/"}


def f(q):
    u = "https://www.dongchedi.com/motor/pc/car/rank_data?" + q
    return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=25).read().decode("utf-8"))["data"]["list"]


if __name__ == "__main__":
    for params, label in [("outter_detail_type=20,21,22", "MPV 20,21,22"),
                          ("outter_detail_type=20,21,22,23,24", "MPV 20-24"),
                          ("outter_detail_type=0,1,2,3,4,5", "轿车 0-5")]:
        rows = f("month=202609&count=100&rank_data_type=11&" + params)
        print("[%s] 条数=%d" % (label, len(rows)))
        for r in rows[:8]:
            print("    %-14s %8s type=%s" % (r["series_name"], format(r["count"], ","), r["outter_detail_type"]))
