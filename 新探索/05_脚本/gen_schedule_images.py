r"""按排期台账批量出图，复用 make_vs_modes 的版式函数
支持 A（同价对位）/ C（越级挑战）/ G（纯电vs燃油）/ D（单项极限榜）
"""
import os
import sys
import csv
import re
import json
import importlib.util

from PIL import Image, ImageDraw, ImageFont

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import week_config as C  # noqa: E402  统一配置：路径与周目录都从这里来

BASE = C.BASE
SC = os.path.join(BASE, "05_脚本")
SCHED = C.SCHED
OUTDIR = C.IMGDIR
os.makedirs(OUTDIR, exist_ok=True)

_spec = importlib.util.spec_from_file_location("m", os.path.join(SC, "make_vs_modes.py"))
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)

m.set_theme("light")
m.PANEL_FILL = "#FFFFFF"
m.SPLIT = None
m.load()

# ---- 视觉变体轮换（铁律 64）：主题/色条/指标行按条目序号错开，避免一周画面雷同 ----
THEME_SETS = ["light", "light2"]


def apply_variant(idx):
    """每条出图前按序号套一套变体：暖象牙底 ↔ 冷灰白底，色条三组错开。"""
    m.set_theme(THEME_SETS[idx % len(THEME_SETS)])
    m.PANEL_FILL = "#FFFFFF"
    m.SPLIT = None
    m.set_bars(idx)

BANDS = [("10万内", 0, 10), ("10至15万", 10, 15), ("15至20万", 15, 20),
         ("20至30万", 20, 30), ("30万以上", 30, 99)]

EN_SHORT = {"纯电动": "纯电", "插电式混合动力": "插混", "油电混动": "混动", "增程式": "增程"}


def _es_short(raw):
    e = (raw.get("能源类型") or "").strip()
    return EN_SHORT.get(e, "燃油")


def _ecat(raw):
    """能源归四类，跨类的动力/续航行不互比打分。"""
    e = (raw.get("能源类型") or "")
    if "纯电" in e and "插" not in e and "增程" not in e:
        return "BEV"
    if "插" in e:
        return "PHEV"
    if "增程" in e:
        return "REEV"
    return "ICE"

# ---- 水印：每张成品图右下角固定「AI评车」，位置压在视频号底部 UI 遮挡线(1640)之上 ----
WM_FONT = r"C:\Windows\Fonts\msyh.ttc"
WM_TXT = "AI评车"
WM_Y = 1580


def stamp(im, size=28, alpha=128, dx=44, color=(45, 45, 45)):
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    f = ImageFont.truetype(WM_FONT, size)
    tw = d.textlength(WM_TXT, font=f)
    d.text((im.size[0] - dx - int(tw), WM_Y), WM_TXT, font=f, fill=color + (alpha,))
    return Image.alpha_composite(im.convert("RGBA"), lay).convert("RGB")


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
    ("动力", m.power_str, m.hp, "max"),
    ("悬架", m.susp_str, None, None),
    ("驱动", m.drive_str, None, None),
    ("整备质量", m.mass_str, None, None),
    ("能耗", m.energy_cmp, None, None),
    ("后备厢", m.boot, None, None),
    ("中控屏", m.screen, lambda r: m.num(r.get("中控屏幕尺寸")), "max"),
]

C_SPEC = [
    ("级别", lambda r: r.get("级别") or "", None, None),
    ("车身尺寸", m.dims_str, car_len, "max"),
    ("轴距", lambda r: (r.get("轴距(mm)") or "") + "mm", lambda r: m.num(r.get("轴距(mm)")), "max"),
    ("驱动", m.drive_str, None, None),
    ("纯电续航", m.ev_range, lambda r: m.num(r.get("CLTC纯电续航里程(km)")), "max"),
    ("后备厢", m.boot, None, None),
    ("中控屏", m.screen, lambda r: m.num(r.get("中控屏幕尺寸")), "max"),
    ("座位", lambda r: (r.get("座位数(个)") or "") + "座", lambda r: m.num(r.get("座位数(个)")), "max"),
]

G_SPEC = [
    ("级别", lambda r: r.get("级别") or "", None, None),
    ("车身尺寸", m.dims_str, car_len, "max"),
    ("轴距", lambda r: (r.get("轴距(mm)") or "") + "mm", lambda r: m.num(r.get("轴距(mm)")), "max"),
    ("驱动", m.drive_str, None, None),
    ("续航/油耗", m.range_str, None, None),
    ("后备厢", m.boot, None, None),
    ("中控屏", m.screen, lambda r: m.num(r.get("中控屏幕尺寸")), "max"),
    ("座位", lambda r: (r.get("座位数(个)") or "") + "座", lambda r: m.num(r.get("座位数(个)")), "max"),
]

# ---- 指标备用集：与核心集换一批行/调顺序，按序号轮换，避免每条参数表一模一样 ----
_SEAT = (lambda r: (r.get("座位数(个)") or "") + "座", lambda r: m.num(r.get("座位数(个)")), "max")
_WAR = (lambda r: m.warranty(r), lambda r: m.num(m.warranty(r)), "max")

A_SPEC_ALT = [
    ("轴距", lambda r: (r.get("轴距(mm)") or "") + "mm", lambda r: m.num(r.get("轴距(mm)")), "max"),
    ("动力", m.power_str, m.hp, "max"),
    ("座位",) + _SEAT,
    ("能耗", m.energy_cmp, None, None),
    ("中控屏", m.screen, lambda r: m.num(r.get("中控屏幕尺寸")), "max"),
    ("后备厢", m.boot, None, None),
    ("质保",) + _WAR,
]
C_SPEC_ALT = [
    ("级别", lambda r: r.get("级别") or "", None, None),
    ("轴距", lambda r: (r.get("轴距(mm)") or "") + "mm", lambda r: m.num(r.get("轴距(mm)")), "max"),
    ("动力", m.power_str, m.hp, "max"),
    ("纯电续航", m.ev_range, lambda r: m.num(r.get("CLTC纯电续航里程(km)")), "max"),
    ("中控屏", m.screen, lambda r: m.num(r.get("中控屏幕尺寸")), "max"),
    ("座位",) + _SEAT,
]
G_SPEC_ALT = [
    ("级别", lambda r: r.get("级别") or "", None, None),
    ("动力", m.power_str, m.hp, "max"),
    ("续航/油耗", m.range_str, None, None),
    ("座位",) + _SEAT,
    ("中控屏", m.screen, lambda r: m.num(r.get("中控屏幕尺寸")), "max"),
    ("后备厢", m.boot, None, None),
]


def draw_pair(rec, mode, idx):
    apply_variant(idx)
    ra, rb = pair_trims(rec["车A"], rec["车B"])
    a, b = item_of(rec["车A"], ra), item_of(rec["车B"], rb)
    title = rec["标题"]
    _EN = {"纯电动": "纯电", "增程式": "增程", "插电式混合动力": "插混"}
    la, lb = ra.get("级别") or "", rb.get("级别") or ""
    ea, eb = ra.get("能源类型") or "", rb.get("能源类型") or ""
    lv_txt = la if la == lb else "%s / %s" % (la, lb)
    en_txt = _EN.get(ea, ea) if ea == eb else "%s / %s" % (_EN.get(ea, ea), _EN.get(eb, eb))
    sub = "%s · %s" % (lv_txt, en_txt)
    cta = (rec.get("配音") or "").strip() or "同样的钱 你选哪台"

    _spec_sets = {"A": (A_SPEC, A_SPEC_ALT), "C": (C_SPEC, C_SPEC_ALT), "G": (G_SPEC, G_SPEC_ALT)}
    _core, _alt = _spec_sets[mode]
    spec = _alt if idx % 2 else _core

    if mode == "A":
        items, wa, wb, tie = m.build_items(ra, rb, spec)
    elif mode == "C":
        items, wa, wb, tie = m.build_items(ra, rb, spec)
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
        items, wa, wb, tie = m.build_items(ra, rb, spec)
        ev_cost = int(20000 / 100 * 15.0 * 0.6)          # 纯电：15kWh/100km × 0.6 元

        def _cost(x):
            # 纯电按电费；插混/油车按亏电油耗。插混也有纯电续航，不能用 ev_range 判能源类型
            if m.is_bev(x):
                return ev_cost
            fl = m.num(x.get("WLTC综合油耗(L/100km)") or x.get("NEDC综合油耗(L/100km)")) or 7.0
            return int(20000 / 100 * fl * 7.5)

        ca, cb = _cost(ra), _cost(rb)
        if ca == cb:
            items.append(("年用车成本", "%d 元" % ca, "%d 元" % cb, 0))
        elif ca < cb:
            items.append(("年用车成本", "%d 元" % ca, "%d 元" % cb, -1))
            wa += 1
        else:
            items.append(("年用车成本", "%d 元" % ca, "%d 元" % cb, 1))
            wb += 1

    # 任一侧缺参数的行直接不展示：显示成「-」再判胜负会被当成真赢
    items = [it for it in items
             if str(it[1]).strip() not in ("", "-", "—", "暂无")
             and str(it[2]).strip() not in ("", "-", "—", "暂无")]
    # 能源敏感行：两车不同类时只并列展示，动力/能耗/续航不跨类打分标红（与三车同口径）
    same_energy = _ecat(ra) == _ecat(rb)
    SENS_PAIR = {"动力", "能耗", "续航/油耗", "纯电续航"}
    # 显示出来一模一样的两个值判平，否则观众看不出凭什么分胜负
    items = [(lb, va, vb,
              0 if (str(va).strip() == str(vb).strip()
                    or (not same_energy and lb in SENS_PAIR)) else win)
             for lb, va, vb, win in items]
    wa = sum(1 for it in items if it[3] < 0)
    wb = sum(1 for it in items if it[3] > 0)
    tie = sum(1 for it in items if it[3] == 0)

    deep = mode in ("A", "C", "G")
    if deep:
        theme = m.DEEP_THEMES[idx % 3]
        im = m.make_deep_bg(theme)
        d = m.ImageDraw.Draw(im)
        y2 = m.draw_pair_deep(im, d, a, b, items, wa, wb, tie, title, sub, theme)
    else:
        im, d = m.new_canvas()
        y2 = m.draw_pair_v2(im, d, a, b, items, wa, wb, tie, title, sub)
    has_boot = any(it[0] == "后备厢" for it in items)
    if mode == "G":
        lib_hint = "纯电按 15kWh/100km×0.6 元；插混与油车按表内 WLTC 亏电油耗×7.5 元/升；年行驶 2 万公里"
        m.ctext(d, m.W / 2, y2, lib_hint, m.fit(d, lib_hint, 880, 16, bold=False), m.SUB)
        y2 += 24
        if has_boot:
            m.boot_note(d, y2)
    elif has_boot:
        m.boot_note(d, y2)
    if not deep:
        m.ctext(d, m.W / 2, 1586, "评论区说说你的选择", m.font(26, False), m.SUB)

    name = "%s_%s_%s_%svs%s.png" % (rec["日期"][5:], rec["时点"].replace(":", ""),
                                    mode, rec["车A"], rec["车B"])
    path = os.path.join(OUTDIR, name)
    wm_color = (220, 230, 235) if deep else (45, 45, 45)
    stamp(im, color=wm_color).save(path)

    # 落盘参数行带坐标，供视频「逐行弹出」动画对齐（仅深色两车面板）
    if deep:
        panel_top, panel_bot = 700, 1490
        n = max(len(items), 1)
        rh = int((panel_bot - panel_top - 40) / n)
        ry = panel_top + 20
        rows = [[ry + i * rh, ry + (i + 1) * rh] for i in range(len(items))]
        meta = os.path.splitext(path)[0] + ".rows.json"
        with open(meta, "w", encoding="utf-8") as f:
            json.dump({"rows": rows}, f, ensure_ascii=False)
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
    stamp(im).save(path)
    return path, len(top), -1, -1, 0


def e_power(r):
    """三车表用：燃油车拼排量+马力，纯电车读「电动机(Ps)」——原 power_str 对电车返回空"""
    h = (r.get("最大马力(Ps)") or r.get("系统综合马力(Ps)") or "").strip()
    if h and h != "-":
        return m.power_str(r)
    ev = (r.get("电动机(Ps)") or "").strip()
    if ev and ev != "-":
        return "%s马力" % ev
    return ""


def e_power_score(r):
    return m.hp(r) or m.num(r.get("电动机(Ps)"))


E_SPEC = [
    ("车身尺寸", m.dims_str, car_len, "max"),
    ("轴距", lambda r: (r.get("轴距(mm)") or "") + "mm", lambda r: m.num(r.get("轴距(mm)")), "max"),
    ("动力", e_power, e_power_score, "max"),
    ("续航/油耗", m.range_str, None, None),
    ("后备厢", m.boot, lambda r: m.num(r.get("后备厢容积(L)")), "max"),
    ("中控屏", m.screen, lambda r: m.num(r.get("中控屏幕尺寸")), "max"),
]

E_SPEC_ALT = [
    ("轴距", lambda r: (r.get("轴距(mm)") or "") + "mm", lambda r: m.num(r.get("轴距(mm)")), "max"),
    ("动力", e_power, e_power_score, "max"),
    ("座位",) + _SEAT,
    ("后备厢", m.boot, lambda r: m.num(r.get("后备厢容积(L)")), "max"),
    ("中控屏", m.screen, lambda r: m.num(r.get("中控屏幕尺寸")), "max"),
]


def trio_pick(cars):
    """三台车各取最靠近「起价中位数」的那一档，保证图上价格真的在同一档"""
    lows = []
    for c in cars:
        ps = [m.num(x.get("price")) for x in m.trims(c)]
        ps = [p for p in ps if p]
        if not ps:
            raise SystemExit("无可用档位：%s" % c)
        lows.append(min(ps))
    anchor = sorted(lows)[1]
    out = []
    for c in cars:
        best, bg = None, 1e9
        for x in m.trims(c):
            p = m.num(x.get("price"))
            if not p:
                continue
            g = abs(p - anchor)
            if g < bg:
                best, bg = x, g
        out.append(best)
    return out, anchor


def draw_E(rec, idx):
    apply_variant(idx)
    cars = [rec["车A"], rec["车B"], rec["车C"]]
    trims, anchor = trio_pick(cars)
    trio = [item_of(c, t) for c, t in zip(cars, trims)]
    e_spec = E_SPEC_ALT if idx % 2 else E_SPEC

    theme = m.DEEP_THEMES[idx % 3]
    INK = (255, 255, 255)
    im = m.make_deep_bg(theme)
    d = ImageDraw.Draw(im)
    ps = [m.num(t["raw"].get("price")) for t in trio if m.num(t["raw"].get("price"))]
    if ps and max(ps) - min(ps) <= 0.5:
        sub_e = "三台同价 %g 万档，摆一起只比参数" % round(min(ps), 2)
    elif ps:
        sub_e = "%g~%g 万，价位挨着，摆一起比参数" % (round(min(ps), 2), round(max(ps), 2))
    else:
        sub_e = "三台同价位，摆一起只比参数"
    m.ctext(d, m.W / 2, 108, rec["标题"], m.fit(d, rec["标题"], 950, 46), INK)
    m.ctext(d, m.W / 2, 182, sub_e, m.fit(d, sub_e, 900, 22, bold=False), theme["sub"])
    cta = (rec.get("配音") or "").strip() or "三选一 你买哪台"
    m.ctext(d, m.W / 2, 232, cta, m.font(24, False), theme["label"])

    xs = [270, 540, 810]
    # 三车通栏面板
    d.rounded_rectangle((24, 278, 1056, 650), radius=26, fill=theme["panel"])
    for item, x in zip(trio, xs):
        p = os.path.join(m.IMGS, item.get("file") or "")
        if os.path.exists(p):
            car = Image.open(p).convert("RGBA")
            car.thumbnail((238, 176), Image.LANCZOS)
            im.paste(car, (int(x - car.width / 2), int(300 + (176 - car.height) // 2)), car)
        m.ctext(d, x, 516, item["name"], m.fit(d, item["name"], 236, 26), INK)
        cfg_es = "%s · %s" % (item["cfg"], _es_short(item["raw"])) if item["cfg"] else _es_short(item["raw"])
        m.ctext2(d, x, 556, cfg_es, 238, 14)
        m.ctext(d, x, 604, item["price"], m.font(28), theme["gold"])

    ecats = [_ecat(item["raw"]) for item in trio]
    same_energy = len(set(ecats)) == 1
    d.line([(100, 670), (960, 670)], fill=theme["beam"], width=2)
    legend = "不同能源仅并列展示，动力续航不跨类打分" if not same_energy else "红色对号 = 该项占优"
    m.ctext(d, m.W / 2, 686, legend, m.font(19, False), theme["sub"])

    rows = []
    for label, fn, score, mode in e_spec:
        rows.append((label, [fn(t["raw"]) for t in trio],
                     [score(t["raw"]) if score else None for t in trio], mode))
    rows = [r for r in rows
            if sum(1 for v in r[1] if str(v).strip() not in ("", "-", "—", "暂无")) >= 2]

    # 能源敏感行（动力/续航油耗）：三车能源不同类时只并列展示，不跨类打分标红
    SENS = {"动力", "续航/油耗"}

    wins = [0, 0, 0]
    row_rects = []
    y, rh = 730, 100
    for label, vals, sc, mode in rows:
        row_rects.append([y, y + rh])
        comparable = label not in SENS or same_energy
        best = None
        if comparable and mode and all(s is not None for s in sc):
            if len({round(s, 2) for s in sc}) > 1:
                best = max(sc) if mode == "max" else min(sc)
        m.rtext(d, 150, y + 8, label, m.fit(d, label, 118, 20, bold=False), theme["sub"])
        for i, (x, v, s) in enumerate(zip(xs, vals, sc)):
            miss = str(v).strip() in ("", "-", "—", "暂无")
            disp = "未公布" if miss else v
            win = (not miss) and best is not None and s is not None and abs(s - best) < 1e-9
            if win:
                wins[i] += 1
            ft = m.fit(d, disp, 226, 24, bold=win, floor=14)
            m.ctext(d, x, y + 4, disp, ft,
                    m.ADV_RED if win else (theme["sub"] if miss else INK))
            if win:
                bb = d.textbbox((0, 0), disp, font=ft)
                m.check_mark(d, x - (bb[2] - bb[0]) / 2 - 18, y + 16, m.ADV_RED)
        y += rh
        d.line([(100, y - 18), (960, y - 18)], fill=theme["beam"], width=1)

    y += 8
    box_h = 3 * 58 + 20
    d.rounded_rectangle((100, y, 960, y + box_h), radius=18, fill=theme["panel"])
    yy = y + 10
    for i, item in enumerate(trio):
        line = "胜 %d 项 · %s" % (wins[i], item["cfg"])
        d.text((124, yy), item["name"], font=m.fit(d, item["name"], 180, 20), fill=INK)
        d.text((330, yy + 2), line, font=m.fit(d, line, 600, 18, bold=False), fill=theme["sub"])
        yy += 58

    m.ctext(d, m.W / 2, y + box_h + 24, "评论区打 1 / 2 / 3 说说你的理由",
            m.font(24, False), theme["sub"])

    name = "%s_%s_E_%svs%svs%s.png" % (rec["日期"][5:], rec["时点"].replace(":", ""),
                                      rec["车A"], rec["车B"], rec["车C"])
    path = os.path.join(OUTDIR, name)
    stamp(im, color=(220, 230, 235)).save(path)
    # 落参数行坐标 sidecar，供视频「逐行弹出」动画对齐
    meta = os.path.splitext(path)[0] + ".rows.json"
    with open(meta, "w", encoding="utf-8") as f:
        json.dump({"rows": row_rects}, f, ensure_ascii=False)
    return path, len(rows), wins[0], wins[1], wins[2]


MD = os.path.join(BASE, "06_文档", "排期_%s_%s.md" % (C.PERIOD, C.WEEK))
MARK = "## %s成图清单" % C.PERIOD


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
            r"> 1080×1920，象牙底 `#F4F2ED` + 白面板 `#FFFFFF`，与 `03_对比方案\八种样例_2026-11-12\` 版式一致",
            "> 目录：`%s`" % OUTDIR.replace("\\", "\\"), "",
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
    for idx, rec in enumerate(recs):
        mode = rec["对比方式"]
        try:
            if mode == "D":
                path, n, wa, wb, tie = draw_D(rec)
            elif mode == "E":
                path, n, w1, w2, w3 = draw_E(rec, idx)
                print("  OK %s %s E | 行%d %d:%d:%d | %s" % (
                    rec["日期"], rec["时点"], n, w1, w2, w3, os.path.basename(path)))
                done.append((rec["日期"], rec["时点"], mode, path))
                continue
            elif mode in ("A", "C", "G"):
                path, n, wa, wb, tie = draw_pair(rec, mode, idx)
            elif mode in ("rank", "single"):
                from forms import get_form
                path = get_form(mode).render(rec, idx)
                print("  OK %s %s %s | %s" % (rec["日期"], rec["时点"], mode, os.path.basename(path)))
                done.append((rec["日期"], rec["时点"], mode, path))
                continue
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
