# -*- coding: utf-8 -*-
"""从汽车之家抓 ≥60 万豪华车参数，写入 02_参数库\补录_豪华车.csv

用法：
  python fetch_high_cars.py --search          # 只匹配车系 id 并打印，供人工核对
  python fetch_high_cars.py                   # 抓取并写 CSV
"""
import argparse
import csv
import json
import os
import re
import sys
import urllib.request

from playwright.sync_api import sync_playwright

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
API_HDR = {"User-Agent": UA, "Referer": "https://www.autohome.com.cn/"}
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "02_参数库", "补录_豪华车.csv")

TARGETS = [
    ("宝马", "宝马X7", "宝马X7"),
    ("奔驰", "奔驰GLS", "奔驰GLS"),
    ("保时捷", "Cayenne", "保时捷Cayenne"),
    ("路虎", "揽胜", "路虎揽胜"),
    ("林肯", "领航员", "林肯领航员"),
    ("宝马", "宝马7系", "宝马7系"),
    ("奔驰", "奔驰S级", "奔驰S级"),
    ("奥迪", "奥迪A8", "奥迪A8"),
    ("保时捷", "Panamera", "保时捷Panamera"),
    ("雷克萨斯", "雷克萨斯LM", "雷克萨斯LM"),
    ("丰田", "埃尔法", "丰田埃尔法"),
    ("宝马", "宝马i7", "宝马i7"),
    ("奔驰", "奔驰EQS", "奔驰EQS"),
    ("奔驰", "迈巴赫S级", "梅赛德斯-迈巴赫S级"),
    ("保时捷", "Taycan", "保时捷Taycan"),
    ("路虎", "卫士", "路虎卫士"),
    ("大众", "途锐", "大众途锐"),
]


def api(url):
    req = urllib.request.Request(url, headers=API_HDR)
    return json.loads(urllib.request.urlopen(req, timeout=25).read().decode("utf-8", "ignore"))


def brand_ids():
    j = api("https://www.autohome.com.cn/ashx/AjaxIndexCarFind.ashx?type=1&value=%E4%B8%80")
    out = {}
    for b in (j.get("result") or {}).get("branditems") or []:
        out.setdefault(b["name"], b["id"])
    return out


def series_of(bid):
    j = api("https://www.autohome.com.cn/ashx/AjaxIndexCarFind.ashx?type=3&value=%d" % bid)
    out = []
    for f in (j.get("result") or {}).get("factoryitems") or []:
        for s in f.get("seriesitems") or []:
            out.append((s["name"], s["id"]))
    return out


def grab_text(pg, sid):
    pg.goto("https://www.autohome.com.cn/config/series/%d.html" % sid, timeout=60000,
            wait_until="domcontentloaded")
    pg.wait_for_timeout(4500)
    for _ in range(6):
        pg.mouse.wheel(0, 900)
        pg.wait_for_timeout(600)
    pg.wait_for_timeout(1500)
    return pg.inner_text("body").replace("\u00a0", " ")


def _seg(txt, key):
    """字段名之后的内容，去掉紧跟的括号单位"""
    i = txt.find(key)
    if i < 0:
        return None
    s = txt[i + len(key):]
    s = re.sub(r"^[（(][^）)]*[）)]", "", s, count=1)
    return s.lstrip(" \t\n")


def val(txt, key, maxlen=26):
    s = _seg(txt, key)
    if not s:
        return None
    ln = s.split("\n")[0].strip()
    ln = re.sub(r"\s{2,}", " ", ln)
    return ln[:maxlen] if ln else None


def num(txt, key, pat=r"(\d+(?:\.\d+)?"):
    s = _seg(txt, key)
    if not s:
        return None
    ln = s.split("\n")[0].strip()
    m = re.search(pat + r")", ln)
    return m.group(1) if m else None


def parse(txt):
    return {
        "指导价万": num(txt, "厂商指导价"),
        "级别": val(txt, "级别", 10),
        "能源": val(txt, "能源类型", 18),
        "长": num(txt, "长度(mm)"),
        "宽": num(txt, "宽度(mm)"),
        "高": num(txt, "高度(mm)"),
        "轴距": num(txt, "轴距(mm)"),
        "整备kg": num(txt, "整备质量"),
        "排量L": num(txt, "排量(L)"),
        "马力": num(txt, "最大马力"),
        "功率kW": num(txt, "最大功率(kW)"),
        "扭矩Nm": num(txt, "最大扭矩"),
        "电机kW": num(txt, "电动机总功率"),
        "纯电续航km": num(txt, "续航里程"),
        "油耗WLTC": num(txt, "WLTC综合油耗"),
        "驱动": val(txt, "驱动方式", 10),
        "前悬架": val(txt, "前悬架类型", 24),
        "后悬架": val(txt, "后悬架类型", 24),
        "变速箱": val(txt, "变速箱", 22),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--search", action="store_true", help="只打印 id 匹配结果")
    args = ap.parse_args()

    bids = brand_ids()
    picked = []
    for brand, kw, out in TARGETS:
        bid = bids.get(brand)
        if bid is None:
            print("MISS brand:", brand)
            continue
        cands = [(n, i) for n, i in series_of(bid) if kw in n]
        if not cands:
            print("MISS series:", out)
            continue
        best = sorted(cands, key=lambda x: (len(x[0]), x[1]))[0]
        picked.append((out, best[0], best[1]))

    if args.search:
        for out, real, sid in picked:
            print("%-18s -> id=%-6d name=%s" % (out, sid, real))
        return

    rows = []
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page(user_agent=UA)
        for out, real, sid in picked:
            try:
                d = parse(grab_text(pg, sid))
                d["车系"] = out
                d["之家名"] = real
                d["series_id"] = sid
                rows.append(d)
                print("OK  %-18s %s万 %s %sx%sx%s 马力=%s 电机=%s 续航=%s 油耗=%s" % (
                    out, d["指导价万"], d["级别"], d["长"], d["宽"], d["高"],
                    d["马力"], d["电机kW"], d["纯电续航km"], d["油耗WLTC"]))
            except Exception as e:
                print("ERR %-18s %r" % (out, e))
        b.close()

    if rows:
        cols = ["车系", "之家名", "series_id", "指导价万", "级别", "能源", "长", "宽", "高",
                "轴距", "整备kg", "排量L", "马力", "功率kW", "扭矩Nm", "电机kW",
                "纯电续航km", "油耗WLTC", "驱动", "前悬架", "后悬架", "变速箱"]
        cols = [c for c in cols]
        with open(OUT, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            for r in rows:
                w.writerow({k: r.get(k, "") for k in cols})
        print("写入", OUT, len(rows), "行")


if __name__ == "__main__":
    main()
