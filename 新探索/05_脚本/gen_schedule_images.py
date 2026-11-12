r"""按排期台账批量出图，复用 make_vs_modes 的版式函数
支持 A（同价对位）/ C（越级挑战）/ G（纯电vs燃油）/ D（单项极限榜）
"""
import os
import csv
import re
import importlib.util

BASE = r"D:\work\副业\ai_-car\新探索"
SC = os.path.join(BASE, "05_脚本")
SCHED = os.path.join(BASE, "02_参数库", "排期台账_本周.csv")
OUTDIR = os.path.join(BASE, "03_对比方案", "本周_2026-11-13至11-15")

_spec = importlib.util.spec_from_file_location("m", os.path.join(SC, "make_vs_modes.py"))
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)

m.set_theme("light")
m.PANEL_FILL = "#FFFFFF"
m.SPLIT = None
m.load()

BANDS = [("10万内", 0, 10), ("10至15万", 10, 15), ("15至20万", 15, 20),
         ("20至30万", 20, 30), ("30万以上", 30, 99)]


def car_len(r):
    return m.num((r.get("长*宽*高(mm)") or "").split("*")[0])


def col_getter(col):
    if callable(col):
        return col
    return lambda r: m.num(r.get(col))


METRIC_COL = {
    "后备厢": ("后备厢容积(L)", "max", "L"),
    "纯电续航": ("CLTC纯电续航里程(km)", "max", "km"),
    "轴距": ("轴距(mm)", "max", "mm"),
    "马力": ("最大马力(Ps)", "max", "Ps"),
    "油耗最低": ("WLTC综合油耗(L/100km)", "min", "L"),
    "中控屏": ("中控屏幕尺寸", "max", "英寸"),
    "车长": (car_len, "max", "mm"),
    "质保最长": ("整车质保", "max", "年"),
}


def fmt_val(v, unit):
    if v >= 100:
        return "%d%s" % (int(round(v)), unit)
    return "%g%s" % (round(v, 1), unit)


def pair_trims(a, b):
    """复算清单生成时那一档：两车价差最小的组合"""
    best = None
    for x in m.trims(a):
        for y in m.trims(b):
            px, py = m.num(x.get("price")), m.num(y.get("price"))
            if px is None or py is None:
                continue
            g = abs(px - py)
            if best is None or g < best[0]:
                best = (g, x, y)
    if not best:
        raise SystemExit("配对失败：%s / %s" % (a, b))
    return best[1], best[2]


def item_of(car, raw):
    return {"name": car,
            "cfg": "%s %s" % (raw.get("year", ""), raw.get("trim", "")),
            "price": raw.get("price") or "",
            "file": raw.get("file"),
            "raw": raw}


def gap_txt(rec):
    g = rec.get("价差") or ""
    mm = re.search(r"(\d+\.?\d*)", g)
    if not mm:
        return "同价"
    yuan = int(round(float(mm.group(1)) * 10000))
    if yuan == 0:
        return "同价"
    if yuan < 10000:
        return "差 %d 块" % yuan
    return "差 %g 万" % round(float(mm.group(1)), 2)


A_SPEC = [
    ("车身尺寸", m.dims_str, car_len, "max"),
    ("轴距", lambda r: (r.get("轴距(mm)") or "") + "mm", lambda r: m.num(r.get("轴距(mm)")), "max"),
    ("座位", lambda r: (r.get("座位数(个)") or "") + "座", lambda r: m.num(r.get("座位数(个)")), "max"),
    ("动力", m.power_str, m.hp, "max"),
    ("油耗", m.fuel, lambda r: m.num(r.get("WLTC综合油耗(L/100km)")), "min"),
    ("后备厢", m.boot, None, None),
    ("中控屏", m.screen, lambda r: m.num(r.get("中控屏幕尺寸")), "max"),
    ("质保", m.warranty, lambda r: m.num(m.warranty(r)), "max"),
]

C_SPEC = [
    ("级别", lambda r: r.get("级别") or "", None, None),
    ("车身尺寸", m.dims_str, car_len, "max"),
    ("轴距", lambda r: (r.get("轴距(mm)") or "") + "mm", lambda r: m.num(r.get("轴距(mm)")), "max"),
    ("纯电续航", m.ev_range, lambda r: m.num(r.get("CLTC纯电续航里程(km)")), "max"),
    ("后备厢", m.boot, None, None),
    ("中控屏", m.screen, lambda r: m.num(r.get("中控屏幕尺寸")), "max"),
]

G_SPEC = [
    ("级别", lambda r: r.get("级别") or "", None, None),
    ("车身尺寸", m.dims_str, car_len, "max"),
    ("续航/油耗", lambda r: m.ev_range(r) or m.fuel(r), None, None),
    ("后备厢", m.boot, None, None),
    ("中控屏", m.screen, lambda r: m.num(r.get("中控屏幕尺寸")), "max"),
    ("座位", lambda r: (r.get("座位数(个)") or "") + "座", lambda r: m.num(r.get("座位数(个)")), "max"),
]


def draw_pair(rec, mode):
    ra, rb = pair_trims(rec["车A"], rec["车B"])
    a, b = item_of(rec["车A"], ra), item_of(rec["车B"], rb)
    title = rec["标题"]
    sub = "%s vs %s，%s" % (a["name"], b["name"], gap_txt(rec))
    cta = (rec.get("配音") or "").strip() or "同样的钱 你选哪台"

    if mode == "A":
        items, wa, wb, tie = m.build_items(ra, rb, A_SPEC)
    elif mode == "C":
        items, wa, wb, tie = m.build_items(ra, rb, C_SPEC)
        # 级别高低 build_items 比不了，按文字手工标
        for i, (label, va, vb, win) in enumerate(items):
            if label != "级别":
                continue
            order = ["微型车", "小型车", "紧凑型车", "中型车", "中大型车", "大型车",
                     "小型SUV", "紧凑型SUV", "中型SUV", "中大型SUV", "大型SUV", "MPV"]
            try:
                ia = max(j for j, k in enumerate(order) if k in (va or ""))
                ib = max(j for j, k in enumerate(order) if k in (vb or ""))
            except ValueError:
                break
            if ia != ib:
                w = 1 if ib > ia else -1
                items[i] = (label, va, vb, w)
                if w > 0:
                    wb += 1
                else:
                    wa += 1
                tie = max(0, tie - 1)
            break
        ev = m.ev_range(ra)
        if ev and not m.ev_range(rb):
            items.insert(2, ("纯电续航", ev, "燃油车", -1))
            wa += 1
    else:  # G
        items, wa, wb, tie = m.build_items(ra, rb, G_SPEC)
        ev_side, oil_side = (ra, rb) if m.ev_range(ra) else (rb, ra)
        fuel_l = m.num(oil_side.get("WLTC综合油耗(L/100km)")) or 7.0
        ev_kwh = 15.0
        oil_cost = int(20000 / 100 * fuel_l * 7.5)
        ev_cost = int(20000 / 100 * ev_kwh * 0.6)
        if m.ev_range(ra):
            items.append(("年用车成本", "%d 元" % ev_cost, "%d 元" % oil_cost, -1))
            wa += 1
        else:
            items.append(("年用车成本", "%d 元" % oil_cost, "%d 元" % ev_cost, 1))
            wb += 1

    # 任一侧缺参数的行直接不展示：显示成「-」再判胜负会被当成真赢
    items = [it for it in items
             if str(it[1]).strip() not in ("", "-", "—", "暂无")
             and str(it[2]).strip() not in ("", "-", "—", "暂无")]
    # 显示出来一模一样的两个值判平，否则观众看不出凭什么分胜负
    items = [(lb, va, vb, 0 if str(va).strip() == str(vb).strip() else win)
             for lb, va, vb, win in items]
    wa = sum(1 for it in items if it[3] < 0)
    wb = sum(1 for it in items if it[3] > 0)
    tie = sum(1 for it in items if it[3] == 0)

    im, d = m.new_canvas()
    y = m.head(d, "", title, sub)
    m.cta_top(d, y + 12, cta)
    if m.PANEL_FILL:
        m.round_panel(d, y + 86, y + 534, m.PANEL_FILL)
    m.cars(im, a, b, top=y + 88, bottom=y + 534)
    y2 = m.name_block(d, a, b, y + 402)
    y2 = m.table(d, items, y2)
    y2 = m.verdict(d, y2, a["name"], b["name"], wa, wb, tie)
    if mode == "G":
        lib_hint = "电耗按 15kWh/100km×0.6 元估算，油费按表内 WLTC 油耗×7.5 元/升，年行驶 2 万公里"
        m.ctext(d, m.W / 2, y2, lib_hint, m.fit(d, lib_hint, 880, 16, bold=False), m.SUB)
        y2 += 26
        m.boot_note(d, y2)
    else:
        m.boot_note(d, y2)
    m.ctext(d, m.W / 2, 1586, "评论区说说你的选择", m.font(26, False), m.SUB)

    name = "%s_%s_%s_%svs%s.png" % (rec["日期"][5:], rec["时点"].replace(":", ""),
                                    mode, rec["车A"], rec["车B"])
    path = os.path.join(OUTDIR, name)
    im.save(path)
    return path, len(items), wa, wb, tie


def draw_D(rec):
    lv = rec.get("级别") or ""
    mm = re.match(r"(.+?)→(.+)", lv)
    if not mm:
        raise SystemExit("D 级别格式异常：" + lv)
    band_name, metric = mm.group(1), mm.group(2)
    rng = next(((lo, hi) for n, lo, hi in BANDS if n == band_name), None)
    cspec = METRIC_COL.get(metric)
    if not rng or not cspec:
        raise SystemExit("D 指标未支持：%s / %s" % (band_name, metric))
    col, mode, unit = cspec
    get = col_getter(col)

    best = {}
    for car, rs in m.by_car.items():
        for r in rs:
            p, v = m.num(r.get("price")), get(r)
            if p is None or v is None or not (rng[0] <= p < rng[1]):
                continue
            cur = best.get(car)
            if cur is None or (mode == "max" and v > cur[0]) or (mode == "min" and v < cur[0]):
                best[car] = (v, r)
    if len(best) < 5:
        raise SystemExit("D 候选不足：%s %s 只有 %d 台" % (band_name, metric, len(best)))
    top = sorted(((v, car, r) for car, (v, r) in best.items()), reverse=(mode == "max"))[:5]

    im, d = m.new_canvas()
    title = "%s %s最狠的五台车" % (band_name, metric)
    sub = "这个价位所有车拉平，只比一个数字：%s" % metric
    yh = m.head(d, "", title, sub)
    cta = (rec.get("配音") or "").strip() or "你最看重哪一项"
    m.cta_top(d, yh + 12, cta)

    y, maxv = yh + 88, top[0][0]
    for i, (v, car, r) in enumerate(top):
        d.text((106, y + 4), "%02d" % (i + 1), font=m.font(26, False),
               fill=m.GOLD if i == 0 else m.SUB)
        d.text((164, y - 6), car, font=m.fit(d, car, 300, 36, bold=(i == 0)), fill=m.INK)

        lvl = r.get("级别") or ""
        cfg = "%s · %s · %s" % (lvl, r.get("year", ""), m.price(r))
        d.text((164, y + 44), cfg, font=m.fit(d, cfg, 320, 19, bold=False), fill=m.SUB)

        tw = int((v / maxv) * 400)
        d.rounded_rectangle((496, y + 10, 496 + max(tw, 8), y + 40), radius=7,
                            fill=m.WIN if i == 0 else m.BAR)
        val_txt = fmt_val(v, unit)
        bb = d.textbbox((0, 0), val_txt, font=m.font(30, i == 0))
        d.text((990 - (bb[2] - bb[0]), y + 6), val_txt, font=m.font(30, i == 0),
               fill=m.WIN if i == 0 else m.INK)

        y += 210
        d.line([(100, y - 38), (960, y - 38)], fill=m.LINE, width=1)

    gap = top[0][0] - top[1][0]
    box_y = y + 16
    d.rounded_rectangle((100, box_y, 960, box_y + 132), radius=18, fill=m.CARD)
    m.ctext(d, m.W / 2, box_y + 24, "冠军领先第二名 %s" % fmt_val(gap, unit), m.font(30), m.WIN)
    line2 = "%s，%s 的 %s 是这一档的天花板，第二名只有 %s" % (
        band_name, top[0][1], fmt_val(top[0][0], unit), fmt_val(top[1][0], unit))
    m.ctext(d, m.W / 2, box_y + 74, line2, m.fit(d, line2, 780, 20, bold=False), m.SUB)

    note = "口径：指导价 %s，取各车官方公布的最大值（含座椅放倒扩展）" % band_name \
        if metric == "后备厢" else "口径：指导价 %s，取各车官方公布最大值" % band_name
    m.ctext(d, m.W / 2, box_y + 168, note, m.fit(d, note, 830, 17, bold=False), m.SUB)

    name = "%s_%s_D_%s_%s.png" % (rec["日期"][5:], rec["时点"].replace(":", ""),
                                  band_name, metric)
    path = os.path.join(OUTDIR, name)
    im.save(path)
    return path, len(top), -1, -1, 0


MD = os.path.join(BASE, "06_文档", "排期_本周_2026-11-13至2026-11-15.md")
MARK = "## 本周成图清单"


def backfill(recs, done):
    """把成图路径回填台账，并在排期 md 末尾挂一张对照表（重复运行不叠加）"""
    paths = {(d, t): p for d, t, _m, p in done}
    for rec in recs:
        rec["成图"] = os.path.basename(paths.get((rec["日期"], rec["时点"]), ""))
    with open(SCHED, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(recs[0].keys()))
        w.writeheader()
        w.writerows(recs)

    if not os.path.exists(MD):
        return
    txt = open(MD, encoding="utf-8").read()
    if MARK in txt:
        txt = txt.split("\n" + MARK)[0].rstrip() + "\n"
    rows = ["", MARK, "",
            "> 1080×1920，象牙底 `#F4F2ED` + 白面板 `#FFFFFF`，与 `03_对比方案\八种样例_2026-11-12\` 版式一致",
            "> 目录：`03_对比方案\本周_2026-11-13至11-15\`", "",
            "| 日期 | 时点 | 方式 | 成图 |", "|---|---|---|---|"]
    for d, t, mo, p in sorted(done):
        rows.append("| %s | %s | %s | `%s` |" % (d[5:], t, mo, os.path.basename(p)))
    open(MD, "w", encoding="utf-8").write(txt + "\n".join(rows) + "\n")


def main():
    os.makedirs(OUTDIR, exist_ok=True)
    recs = list(csv.DictReader(open(SCHED, encoding="utf-8-sig")))
    print("台账 %d 条 → %s" % (len(recs), OUTDIR))
    fails = []
    done = []
    for rec in recs:
        mode = rec["对比方式"]
        try:
            if mode == "D":
                path, n, wa, wb, tie = draw_D(rec)
            elif mode in ("A", "C", "G"):
                path, n, wa, wb, tie = draw_pair(rec, mode)
            else:
                fails.append((rec["日期"], mode, "未支持的方式"))
                continue
            print("  OK %s %s %s | 行%d %d:%d:%d | %s" % (
                rec["日期"], rec["时点"], mode, n, wa, wb, tie, os.path.basename(path)))
            done.append((rec["日期"], rec["时点"], mode, path))
        except SystemExit as e:
            print("  FAIL %s %s %s | %s" % (rec["日期"], rec["时点"], mode, e))
            fails.append((rec["日期"], mode, str(e)))
        except Exception as e:
            print("  ERR %s %s %s | %r" % (rec["日期"], rec["时点"], mode, e))
            fails.append((rec["日期"], mode, repr(e)))
    print("完成 %d/%d，失败 %d" % (len(recs) - len(fails), len(recs), len(fails)))
    for f in fails:
        print("  失败：", f)
    if done:
        backfill(recs, done)
        print("已回填台账「成图」列与 md 成图清单")


if __name__ == "__main__":
    main()
