# -*- coding: utf-8 -*-
"""
参数对比引擎：输入两个汽车之家车系 id，抓参数页 → 结构化 → 语义归并优势项
用法:
  python spec_compare.py --a 8585 --b 8499 --name-a 缤果Pro --name-b "QQ3 EV" --out xxx.json
"""
import argparse
import json
import os
import re
from playwright.sync_api import sync_playwright

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")

JS_ROWS = """
() => {
  const clean = s => (s || '').replace(/\\s+/g, ' ').trim();
  return Array.from(document.querySelectorAll('div[class*="style_row"]')).map(r => {
    const cols = Array.from(r.querySelectorAll('div[class*="style_col"]'));
    return {k: cols[0] ? clean(cols[0].innerText) : '',
            v: cols[1] ? clean(cols[1].innerText) : ''};
  }).filter(x => x.k || x.v);
}
"""

FIELDS = [
    ("price", "厂商指导价(元)", "num"),
    ("level", "级别", "str"),
    ("energy", "能源类型", "str"),
    ("range_km", "CLTC纯电续航里程(km)", "num"),
    ("fast_charge_h", "电池快充时间(小时)", "num"),
    ("power_kw", "最大功率(kW)", "num"),
    ("torque_nm", "最大扭矩(N·m)", "num"),
    ("hp", "电动机(Ps)", "num"),
    ("len_mm", "长度(mm)", "num"),
    ("width_mm", "宽度(mm)", "num"),
    ("height_mm", "高度(mm)", "num"),
    ("wheelbase_mm", "轴距(mm)", "num"),
    ("curb_kg", "整备质量(kg)", "num"),
    ("trunk_l", "后备厢容积(L)", "num"),
    ("screen_in", "中控屏幕尺寸", "str"),
    ("warranty", "整车质保", "str"),
]


def grab(sid, wait_ms=6000):
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page(user_agent=UA, viewport={"width": 1440, "height": 900})
        pg.goto("https://www.autohome.com.cn/config/series/%d.html" % sid,
                timeout=60000, wait_until="load")
        pg.wait_for_timeout(wait_ms)
        rows = pg.evaluate(JS_ROWS)
        b.close()
    kv = {}
    for r in rows:
        kv.setdefault(r["k"], r["v"])  # 同名取首个 = 最低配
    return kv, len(rows)


def to_num(s):
    if s is None:
        return None
    m = re.search(r"[-+]?\d+(?:\.\d+)?", s.replace(",", ""))
    return float(m.group()) if m else None


def _count_bag(v):
    """'主 /副' -> 2；'前 /后-' -> 1（后排气囊缺失）；'-' -> 0"""
    v = (v or "").strip()
    if not v or v == "-":
        return 0
    return sum(1 for p in v.split("/") if p.strip() and "-" not in p)


def airbags(kv):
    return (_count_bag(kv.get("主/副驾驶座安全气囊", ""))
            + _count_bag(kv.get("前/后排侧气囊", ""))
            + _count_bag(kv.get("前/后排头部气囊(气帘)", "")))


def parse_series(sid, wait_ms=6000):
    kv, nrows = grab(sid, wait_ms)
    spec = {"_raw": {}}
    for key, field, typ in FIELDS:
        raw = kv.get(field, "")
        spec[key] = to_num(raw) if typ == "num" else raw
        spec["_raw"][key] = raw
    spec["airbag"] = airbags(kv)
    spec["camera"] = to_num(kv.get("摄像头数量", "")) or 0
    spec["radar_ultra"] = to_num(kv.get("超声波雷达数量", "")) or 0
    spec["radar_mm"] = to_num(kv.get("毫米波雷达数量", "")) or 0
    spec["rows"] = nrows
    return spec


def g(x):
    return "%g" % x


def build(sa, sb, na, nb):
    """按语义归并优势项；返回 advantages 与明细 diffs"""
    adv = {"a": [], "b": []}
    diffs = []

    def who_by(a_val, b_val, bigger_better=True):
        if a_val is None or b_val is None or a_val == b_val:
            return None
        if bigger_better:
            return "a" if a_val > b_val else "b"
        return "a" if a_val < b_val else "b"

    def rec(field, a_val, b_val, unit, who, text):
        diffs.append({"field": field, "a": a_val, "b": b_val,
                      "win": (na if who == "a" else nb) if who else "", "unit": unit})
        if who:
            adv[who].append({"field": field, "text": text})

    # 价格（越低越好）
    pa, pb = sa["price"], sb["price"]
    if pa is not None and pb is not None and pa != pb:
        who = who_by(pa, pb, bigger_better=False)
        rec("price", pa, pb, "万元", who, "指导价便宜 %s 万元" % g(abs(pa - pb)))

    # 续航（越长越好）
    ra, rb = sa["range_km"], sb["range_km"]
    if ra is not None and rb is not None and ra != rb:
        who = who_by(ra, rb)
        rec("range_km", ra, rb, "km", who, "续航多 %s km" % g(abs(ra - rb)))

    # 快充（越短越好）
    fa, fb = sa["fast_charge_h"], sb["fast_charge_h"]
    if fa is not None and fb is not None and fa != fb:
        who = who_by(fa, fb, bigger_better=False)
        rec("fast_charge_h", fa, fb, "h", who, "充电快 %s h" % g(abs(fa - fb)))

    # 动力（功率 + 扭矩合并）
    pw = (sa["power_kw"] or 0) - (sb["power_kw"] or 0)
    tq = (sa["torque_nm"] or 0) - (sb["torque_nm"] or 0)
    if abs(pw) >= 3 and abs(tq) >= 5 and pw * tq > 0:
        who = "a" if pw > 0 else "b"
        rec("power", sa["power_kw"], sb["power_kw"], "kW", who,
            "动力更强（功率高 %s kW、扭矩大 %s N·m）" % (g(abs(pw)), g(abs(tq))))

    # 尺寸（长/宽/高/轴距综合）
    size_items = [("len_mm", "车长", "mm"), ("width_mm", "车宽", "mm"),
                  ("height_mm", "车高", "mm"), ("wheelbase_mm", "轴距", "mm")]
    wins = {"a": [], "b": []}
    for key, label, unit in size_items:
        va, vb = sa.get(key), sb.get(key)
        if va is None or vb is None or va == vb:
            continue
        w = "a" if va > vb else "b"
        wins[w].append("%s多 %s %s" % (label, g(abs(va - vb)), unit))
    if len(wins["a"]) >= 3 or len(wins["b"]) >= 3:
        who = "a" if len(wins["a"]) > len(wins["b"]) else "b"
        rec("size", None, None, "", who, "车身更大（%s）" % "、".join(wins[who]))

    # 气囊 / 摄像头 / 雷达
    for key, label, unit, tpl in [
            ("airbag", "气囊", "项", "气囊多 %s 项"),
            ("camera", "摄像头", "个", "摄像头多 %s 个"),
            ("radar_ultra", "雷达", "个", "雷达多 %s 个")]:
        va, vb = sa.get(key) or 0, sb.get(key) or 0
        if va != vb:
            who = "a" if va > vb else "b"
            rec(key, va, vb, unit, who, tpl % g(abs(va - vb)))

    return adv, diffs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", type=int, required=True)
    ap.add_argument("--b", type=int, required=True)
    ap.add_argument("--name-a", default="A")
    ap.add_argument("--name-b", default="B")
    ap.add_argument("--out", default="")
    ap.add_argument("--wait", type=int, default=6000)
    args = ap.parse_args()

    print("[1/2] 抓取 %s (id=%d) ..." % (args.name_a, args.a))
    sa = parse_series(args.a, args.wait)
    print("      行数=%d 指导价=%s 续航=%s 尺寸=%s*%s*%s 轴距=%s 气囊=%d"
          % (sa["rows"], sa["_raw"]["price"], sa["range_km"], sa["len_mm"],
             sa["width_mm"], sa["height_mm"], sa["wheelbase_mm"], sa["airbag"]))
    print("[2/2] 抓取 %s (id=%d) ..." % (args.name_b, args.b))
    sb = parse_series(args.b, args.wait)
    print("      行数=%d 指导价=%s 续航=%s 尺寸=%s*%s*%s 轴距=%s 气囊=%d"
          % (sb["rows"], sb["_raw"]["price"], sb["range_km"], sb["len_mm"],
             sb["width_mm"], sb["height_mm"], sb["wheelbase_mm"], sb["airbag"]))

    adv, diffs = build(sa, sb, args.name_a, args.name_b)

    print("\n========== 逐项明细 ==========")
    rows = [("price", "指导价(万)", False), ("range_km", "续航(km)", True),
            ("fast_charge_h", "快充(h)", False), ("power_kw", "功率(kW)", True),
            ("torque_nm", "扭矩(N·m)", True), ("hp", "马力(Ps)", True),
            ("len_mm", "车长(mm)", True), ("width_mm", "车宽(mm)", True),
            ("height_mm", "车高(mm)", True), ("wheelbase_mm", "轴距(mm)", True),
            ("curb_kg", "整备质量(kg)", None), ("airbag", "气囊(项)", True),
            ("camera", "摄像头(个)", True), ("radar_ultra", "超声波雷达(个)", True)]
    print("%-16s %-12s %-12s %s" % ("项目", args.name_a, args.name_b, "占优"))
    for key, label, bigger in rows:
        va, vb = sa.get(key), sb.get(key)
        win = ""
        if isinstance(va, (int, float)) and isinstance(vb, (int, float)) and va != vb:
            if bigger is None:
                win = ""
            elif bigger:
                win = args.name_a if va > vb else args.name_b
            else:
                win = args.name_a if va < vb else args.name_b
        print("%-16s %-12s %-12s %s" % (label, va, vb, win))

    print("\n【%s】优势项 %d 个" % (args.name_a, len(adv["a"])))
    for x in adv["a"]:
        print("   ·", x["text"])
    print("【%s】优势项 %d 个" % (args.name_b, len(adv["b"])))
    for x in adv["b"]:
        print("   ·", x["text"])

    result = {"a": {"name": args.name_a, "series_id": args.a, "spec": sa},
              "b": {"name": args.name_b, "series_id": args.b, "spec": sb},
              "diffs": diffs, "advantages": adv}
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=1)
        print("\n已保存:", args.out)


if __name__ == "__main__":
    main()
