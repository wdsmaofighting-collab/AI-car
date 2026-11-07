# -*- coding: utf-8 -*-
"""探测指定月份懂车帝榜单数据是否已发布（铁律 9/10 时效窗校验）"""
import json, urllib.request

UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36",
    "Referer": "https://www.dongchedi.com/",
}


def fetch(month, count=100):
    url = (
        "https://www.dongchedi.com/motor/pc/car/rank_data"
        "?month=%s&count=%s&rank_data_type=11" % (month, count)
    )
    r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20)
    d = json.loads(r.read().decode("utf-8"))
    rows = []

    def walk(o):
        if isinstance(o, dict):
            if "series_name" in o and "count" in o:
                rows.append(o)
                return
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(d)
    return rows


if __name__ == "__main__":
    for m in ("202611", "202610", "202609"):
        try:
            rows = fetch(m)
            rows.sort(key=lambda x: x.get("rank", 999))
            print(
                m, "rows=", len(rows), "| top3:",
                [(r.get("series_name"), r.get("count")) for r in rows[:3]],
                flush=True,
            )
        except Exception as e:
            print(m, "ERR", e, flush=True)
