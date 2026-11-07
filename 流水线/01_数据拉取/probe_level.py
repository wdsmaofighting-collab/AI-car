# -*- coding: utf-8 -*-
"""检查车型类型过滤方式：客户端过滤 vs 服务端 outter_detail_type"""
import json, urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36",
      "Referer": "https://www.dongchedi.com/"}


def f(q):
    u = "https://www.dongchedi.com/motor/pc/car/rank_data?" + q
    return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=25).read().decode("utf-8"))["data"]["list"]


if __name__ == "__main__":
    a = f("month=202609&count=300&rank_data_type=11")
    print("全部 count=300:", len(a))
    mpv = [r for r in a if r.get("outter_detail_type") in (20, 21, 22, 23, 24)]
    print("  客户端过滤 MPV(20-24):", len(mpv), [(r["series_name"], r["outter_detail_type"]) for r in mpv])

    b = f("month=202609&count=300&rank_data_type=11&outter_detail_type=20,21,22")
    print("服务端 type=20,21,22:", len(b), [(r["series_name"], r["count"], r["outter_detail_type"]) for r in b[:6]])

    c = f("month=202609&count=300&rank_data_type=11&outter_detail_type=0,1,2,3,4,5")
    print("服务端 轿车:", len(c), [(r["series_name"], r["count"]) for r in c[:3]])

    d = f("month=202609&count=300&rank_data_type=11&outter_detail_type=10,11,12,13,14")
    print("服务端 SUV:", len(d), [(r["series_name"], r["count"]) for r in d[:3]])
