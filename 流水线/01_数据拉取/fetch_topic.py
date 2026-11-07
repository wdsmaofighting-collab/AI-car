# -*- coding: utf-8 -*-
"""按「主题」取数并落 JSON（供 rank_anim_video.py 渲染 / 铁律9-10 时效窗口径）

用法：
  python fetch_topic.py --topic 2026纯电SUV累计 --energy pure_ev --level SUV --time ytd
  python fetch_topic.py --topic 近半年插混轿车 --energy phev --level 轿车 --time 6m

口径：
  ytd = 逐月累加 1..N；遇到「与上月数据指纹完全相同」即判定该月未发布并停止累加
        （防 202610/202611 静默回退到 9 月后被重复计入，导致累计虚高）
  6m  = 接口内建 month=500（最近 6 个月）
  注意：month=1000 实测是「滚动近 12 个月」，不等于自然年累计，不可冒充「2026年度累计」
"""
import argparse, json, os, urllib.request

UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36",
    "Referer": "https://www.dongchedi.com/",
}
API = "https://www.dongchedi.com/motor/pc/car/rank_data"
ENERGY = {"all": None, "fuel": 0, "pure_ev": 1, "phev": 2, "erev": 3}
LEVEL = {"SUV": (10, 14), "轿车": (0, 5), "MPV": (20, 24)}
# 服务端级别过滤：接口 count 上限仅 100，客户端筛选会把 MPV 这类低销量类型几乎全丢掉，必须交给服务端
# 实测编码：SUV 10~14 / 轿车 0~5 / MPV 20~24（主力 MPV 为 24，20~22 是微型 MPV、轻客）
LEVEL_SERVER = {"SUV": "10,11,12,13,14", "轿车": "0,1,2,3,4,5", "MPV": "20,21,22,23,24"}
PRICE = {"0-5": (0, 5), "5-6": (5, 6), "6-7": (6, 7), "7-8": (7, 8), "8-9": (8, 9),
         "9-10": (9, 10), "10-11": (10, 11), "11-12": (11, 12), "12-13": (12, 13),
         "13-14": (13, 14), "14-15": (14, 15), "15-20": (15, 20), "20-30": (20, 30), "30+": (30, 999)}
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


def fetch(month, energy=None, level_types=None, count=100):
    p = ["month=%s" % month, "count=%s" % count, "rank_data_type=11"]
    if energy is not None:
        p.append("new_energy_type=%s" % energy)
    if level_types:
        p.append("outter_detail_type=%s" % level_types)
    url = API + "?" + "&".join(p)
    r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25)
    return json.loads(r.read().decode("utf-8"))["data"]["list"]


def fingerprint(rows):
    return tuple((r["series_id"], r["count"]) for r in rows[:3])


def merge_ytd(year, energy, level_types=None):
    agg, prev, used = {}, None, []
    for m in range(1, 13):
        mm = "%s%02d" % (year, m)
        try:
            rows = fetch(mm, energy, level_types)
        except Exception as e:
            print("  %s 拉取失败：%s" % (mm, e))
            break
        if not rows:
            break
        cur = fingerprint(rows)
        if prev is not None and cur == prev:
            print("  %s 指纹与上月一致 → 判定未发布，停止累加" % mm)
            break
        used.append(mm)
        for x in rows:
            d = agg.setdefault(x["series_id"], {
                "series_name": x["series_name"], "brand_name": x["brand_name"],
                "image": x["image"], "min_price": x["min_price"], "max_price": x["max_price"],
                "outter_detail_type": x["outter_detail_type"], "count": 0})
            d["count"] += x["count"]
        prev = cur
    return agg, used


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", required=True)
    ap.add_argument("--energy", default="all", choices=list(ENERGY))
    ap.add_argument("--level", default="", choices=["", "SUV", "轿车", "MPV"])
    ap.add_argument("--price", default="", choices=[""] + list(PRICE))
    ap.add_argument("--brand", default="")
    ap.add_argument("--year", default="2026")
    ap.add_argument("--time", default="ytd", choices=["ytd", "6m"])
    ap.add_argument("--top", type=int, default=10)
    ap.add_argument("--out", default="")
    a = ap.parse_args()

    en = ENERGY[a.energy]
    lt = LEVEL_SERVER[a.level] if a.level else None
    if a.time == "ytd":
        agg, used = merge_ytd(int(a.year), en, lt)
        rows, window = list(agg.values()), ("1-%d月" % int(used[-1][4:]) if used else "?")
    else:
        rows, window = fetch(500, en, lt), "近6个月"
    print("窗口 %s，原始 %d 条" % (window, len(rows)))

    if a.level:
        lo, hi = LEVEL[a.level]
        n0 = len(rows)
        rows = [r for r in rows if r.get("outter_detail_type") is not None and lo <= r["outter_detail_type"] <= hi]
        print("级别 %s：%d → %d" % (a.level, n0, len(rows)))
    if a.price:
        lo, hi = PRICE[a.price]
        n0 = len(rows)
        rows = [r for r in rows if r.get("min_price") and lo <= r["min_price"] < hi]
        print("价位 %s（%d<=起步价<%d万）：%d → %d" % (a.price, lo, hi, n0, len(rows)))
    if a.brand:
        n0 = len(rows)
        rows = [r for r in rows if a.brand in (r.get("brand_name") or "")]
        print("品牌 %s：%d → %d" % (a.brand, n0, len(rows)))

    if len(rows) < 5:
        print("⚠️ 有效数据 %d 条 < 5，铁律3：不可发布" % len(rows))

    rows.sort(key=lambda r: -r["count"])
    top = rows[: a.top]
    total = sum(r["count"] for r in top)
    for i, r in enumerate(top, 1):
        r["rank"] = r["orig_rank"] = i
        r["last_rank"] = 0
        r["climb"] = None
        r["share"] = round(r["count"] / total * 100, 1) if total else 0

    out = a.out or os.path.join(DATA, "%s_%s.json" % (a.topic, window))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(top, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("→ %s" % out)
    for r in top:
        print("  %2d. %-18s %-8s %9s  %4.1f%%" % (r["rank"], r["series_name"], r["brand_name"],
                                                  format(r["count"], ","), r["share"]))
    print("窗口标签：%s年%s" % (a.year, window) if a.time == "ytd" else "窗口标签：最近6个月")


if __name__ == "__main__":
    main()
