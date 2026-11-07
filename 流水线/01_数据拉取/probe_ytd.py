# -*- coding: utf-8 -*-
"""校验年度累计口径：接口内建 month=1000 vs 逐月累加(去重)"""
import json, urllib.request

UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36",
    "Referer": "https://www.dongchedi.com/",
}


def fetch(month, count=300, energy=None):
    p = ["month=%s" % month, "count=%s" % count, "rank_data_type=11"]
    if energy is not None:
        p.append("new_energy_type=%s" % energy)
    url = "https://www.dongchedi.com/motor/pc/car/rank_data?" + "&".join(p)
    r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25)
    return json.loads(r.read().decode("utf-8"))["data"]["list"]


def fp(rows):
    """数据指纹：前 3 名的 series_id+count"""
    return tuple((r["series_id"], r["count"]) for r in rows[:3])


def ytd_dedup(year):
    """逐月累加，遇到与上一月完全相同的数据指纹即判定回退并停止"""
    agg, prev, used = {}, None, []
    for m in range(1, 13):
        mm = "%s%02d" % (year, m)
        try:
            rows = fetch(mm)
        except Exception as e:
            print("  %s ERR %s" % (mm, e))
            break
        if not rows:
            break
        cur = fp(rows)
        if prev is not None and cur == prev:
            print("  %s 与上月数据指纹相同 → 判定未发布，停止累加" % mm)
            break
        used.append(mm)
        for x in rows:
            d = agg.setdefault(x["series_id"], {"name": x["series_name"], "count": 0})
            d["count"] += x["count"]
        prev = cur
    return agg, used


if __name__ == "__main__":
    print("=== 接口内建 month=1000（年度累计）top5 ===")
    rows = fetch(1000)
    for r in rows[:5]:
        print("  %-16s %s" % (r["series_name"], format(r["count"], ",")))

    print("\n=== 逐月累加（指纹去重）===")
    agg, used = ytd_dedup(2026)
    print("  实际计入月份:", used)
    top = sorted(agg.values(), key=lambda x: -x["count"])[:5]
    for r in top:
        print("  %-16s %s" % (r["name"], format(r["count"], ",")))
