# -*- coding: utf-8 -*-
"""单车速览信息卡渲染：深蓝科技风，六组要点；三套深色皮肤按序号轮换。

信息只取总表实有字段，空值/「-」自动跳过；不上总表没有的配置列（铁律 58/60）。
头部写清年款档位与上市时间，近 60 天上市打「新车」徽标。
"""
import datetime
import json
import math
import os
import re

import make_vs_modes as m
from core import config as C
from core.paths import image_dir, open_image_target

ENERGY_SHORT = {"插电式混合动力": "插混", "纯电动": "纯电", "油电混动": "混动"}

# 三套深色皮肤轮换（DEEP_THEMES 前 3 套：深蓝 / 深紫 / 深绿）
SKINS = m.DEEP_THEMES[:3]
INK = (255, 255, 255)
FRESH_DAYS = 60


def _g(r, k):
    return m._cell(r, k)


def _clean(v):
    """去掉选装包/括号备注，规范斜杠两侧空格与短横。"""
    if not v:
        return ""
    v = re.split(r"[（(]", str(v))[0].strip()
    v = re.sub(r"\s*/-\s*", "/", v)
    v = re.sub(r"-\s*/\s*", "/", v)
    v = re.sub(r"\s*/\s*", "/", v)
    return v


def _first(v):
    """多档配置被空格/顿号拼成一串时取首段；斜杠组合（前/后）保留；巡航优先自适应段。"""
    v = _clean(v)
    parts = [p.strip() for p in re.split(r"[\s、]", v) if p.strip()]
    if not parts:
        return ""
    adp = [p for p in parts if "自适应" in p]
    return adp[0] if adp else parts[0]


def _is_new(s):
    """上市时间距今 ≤ FRESH_DAYS 天视为新车。"""
    try:
        d = datetime.date.fromisoformat((s or "").strip())
        return (datetime.date.today() - d).days <= FRESH_DAYS
    except Exception:
        return False


def _collect(r):
    """五组要点；空值项在画卡时过滤。燃油车给油耗/油箱/标号，新能源给续航/耗电/电池。"""
    power = m.power_str(r)
    sys_pwr = ("%skW · %sN·m" % (_g(r, "最大功率(kW)"), _g(r, "最大扭矩(N·m)"))) if _g(r, "最大功率(kW)") else ""
    accel = (_g(r, "官方0-100km/h加速(s)") + "s") if _g(r, "官方0-100km/h加速(s)") else ""
    top = (_g(r, "最高车速(km/h)") + "km/h") if _g(r, "最高车速(km/h)") else ""
    gear = _g(r, "变速箱")

    ev = m.ev_range(r)
    loss = (_g(r, "最低荷电状态油耗(L/100km)WLTC") or _g(r, "最低荷电状态油耗(L/100km)CLTC")
            or _g(r, "最低荷电状态油耗(L/100km)NEDC"))
    loss = (loss + "L/100km") if loss else ""
    kwh = (_g(r, "百公里耗电量(kWh/100km)") + "kWh/100km") if _g(r, "百公里耗电量(kWh/100km)") else ""
    bat = " ".join(x for x in (_g(r, "电池类型"),
                               _g(r, "电池能量(kWh)") + "kWh" if _g(r, "电池能量(kWh)") else "") if x)
    fuel_use = m.fuel(r)
    tank = (_g(r, "油箱容积(L)") + "L") if _g(r, "油箱容积(L)") else ""
    fuel_no = _clean(_g(r, "燃油标号"))

    dims = m.dims_str(r)
    wb = (_g(r, "轴距(mm)") + "mm") if _g(r, "轴距(mm)") else ""
    susp = m.susp_str(r)
    trunk = (_clean(_g(r, "后备厢容积(L)")) + "L") if _g(r, "后备厢容积(L)") else ""
    mass = m.mass_str(r)
    drive = m.drive_str(r)

    scr = m.screen(r)
    seat = m.seat_mat(r)
    spk = _first(_g(r, "扬声器数量"))
    sunroof = _clean(_g(r, "天窗类型"))

    cruise = _first(_g(r, "巡航系统"))
    camera = _first(_g(r, "驾驶辅助影像"))
    radar = _clean(_g(r, "前/后驻车雷达"))
    tire = _clean(_g(r, "前轮胎规格"))
    airbag = _clean(_g(r, "主/副驾驶座安全气囊"))
    airbag = ("%s驾" % airbag) if airbag else ""
    tpms = _clean(_g(r, "胎压监测功能"))
    war = m.warranty(r)

    et = r.get("能源类型", "")
    # 能耗组按能源分支，避免燃油车整组空掉
    if m.is_bev(r):
        energy = [("纯电续航", ev), ("百公里耗电", kwh), ("电池", bat)]
    elif "插" in et or "增程" in et:
        energy = [("纯电续航", ev), ("亏电油耗", loss), ("电池", bat)]
    else:
        energy = [("综合油耗", fuel_use), ("油箱容积", tank), ("燃油标号", fuel_no)]

    power_items = [("动力总成", power), ("系统综合", sys_pwr), ("变速箱", gear)]
    if accel:
        power_items.append(("零百加速", accel))
    elif top:
        power_items.append(("最高车速", top))

    space_items = [("车身尺寸", dims), ("轴距", wb), ("悬架", susp)]
    space_items.append(("整备质量", mass) if mass else ("后备厢", trunk))

    comfort = [("巡航", cruise), ("驾驶影像", camera),
               ("轮胎", tire), ("安全气囊", airbag), ("整车质保", war)]
    if tpms:
        comfort.insert(3, ("胎压监测", tpms))

    return [
        ("动力", power_items),
        ("能耗", energy),
        ("空间底盘", space_items),
        ("座舱", [("中控屏", scr), ("座椅材质", seat), ("音响", spk), ("天窗", sunroof)]),
        ("舒适安全", comfort),
    ]


def render_card(rec, idx=0):
    """出一张单车速览卡，返回成图绝对路径。"""
    car = (rec.get("车A") or rec.get("车系") or "").strip()
    m.load()
    # 台账带了年款+档位就按它回查同一行；只给车系名时才退回首条
    r = m.pick(car, year=(rec.get("year") or "").strip() or None,
               key=(rec.get("trim") or "").strip() or None) or m.pick(car)
    theme = SKINS[idx % len(SKINS)]

    W, H = 1080, 1920
    im = m.make_deep_bg(theme)
    d = m.ImageDraw.Draw(im)

    es = ENERGY_SHORT.get(r.get("能源类型", ""), r.get("能源类型", ""))
    lv = r.get("级别", "")
    price = r.get("price", "")
    year = (r.get("year") or "").strip()
    trim = (r.get("trim") or "").strip()
    list_date = (rec.get("上市时间") or r.get("上市时间") or "").strip()
    spec_txt = " ".join(x for x in (year, trim) if x)
    new_car = _is_new(list_date)

    # kicker
    k1, k2 = "AI评车", "单车速览"
    kf1, kf2 = m.font(24, True), m.font(20, False)
    w1 = d.textlength(k1, font=kf1)
    w2 = d.textlength(k2, font=kf2)
    gap = 18
    kx = W / 2 - (w1 + gap + w2) / 2
    d.text((kx, 92), k1, font=kf1, fill=theme["gold"])
    d.text((kx + w1 + gap, 96), k2, font=kf2, fill=theme["sub"])

    # 车名
    m.ctext(d, W / 2, 142, car, m.fit(d, car, 900, 44), INK)
    # 年款档位（具体款型）
    if spec_txt:
        m.ctext(d, W / 2, 198, spec_txt, m.fit(d, spec_txt, 880, 22, False), theme["label"])
    # 上市时间
    if list_date:
        m.ctext(d, W / 2, 230, "%s 上市" % list_date[:7], m.font(18, False), theme["sub"])

    # 级别·能源 胶囊
    tag = " · ".join(x for x in (lv, es) if x)
    if tag:
        tf = m.font(22, False)
        tw = d.textlength(tag, font=tf)
        bx = W / 2 - tw / 2 - 22
        d.rounded_rectangle((bx, 272, bx + tw + 44, 314), radius=21,
                            fill=theme["panel"], outline=theme["beam"], width=1)
        d.text((W / 2 - tw / 2, 280), tag, font=tf, fill=theme["label"])

    # 右上角大卖场式红色爆炸星贴：中间「新车」
    if new_car:
        cx, cy, ro, ri, n = W - 118, 120, 92, 40, 12

        def _star():
            pts = []
            for i in range(n * 2):
                ang = math.pi * i / n - math.pi / 2
                rr = ro if i % 2 == 0 else ri
                pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
            return pts

        d.polygon(_star(), fill=(221, 104, 92),
                  outline=(255, 246, 242), width=3)
        d.text((cx, cy - 12), "新车", font=m.font(27, True),
               fill=(255, 255, 255), anchor="mm")
        d.text((cx, cy + 20), "NEW", font=m.font(13, True),
               fill=(255, 238, 232), anchor="mm")

    # 价格金色大字
    if price:
        m.ctext(d, W / 2, 352, price, m.font(30, True), theme["gold"])

    # 单车图
    file_name = (r.get("file") or "").strip()
    imgp = os.path.join(m.IMGS, file_name) if file_name else ""
    if imgp and os.path.exists(imgp):
        car_img = m.Image.open(imgp).convert("RGBA")
        car_img.thumbnail((520, 220), m.Image.LANCZOS)
        im.paste(car_img, (int(W / 2 - car_img.width / 2), 390 + (220 - car_img.height) // 2), car_img)

    RH = 58
    groups = [(t, [(l, v) for l, v in items if v])
              for t, items in _collect(r)]
    groups = [(t, it) for t, it in groups if it]

    def draw_group(y, title, items, card_h):
        rows = (len(items) + 1) // 2
        d.rounded_rectangle((60, y, 1020, y + card_h), radius=26, fill=theme["panel"])
        d.rounded_rectangle((60, y, 260, y + 40), radius=26, fill=theme["beam"])
        m.ctext(d, 160, y + 8, title, m.font(26), INK)
        body_h = rows * RH
        top = y + 40 + max(12, (card_h - 40 - 16 - body_h) // 2)
        for i, (l, v) in enumerate(items):
            cx = 110 if i % 2 == 0 else 560
            cy = top + (i // 2) * RH
            d.text((cx, cy), l, font=m.font(20, False), fill=theme["sub"])
            d.text((cx, cy + 28), v, font=m.fit(d, v, 420, 25, True), fill=INK)

    TOP, BOTTOM, GAP = 624, 1700, 16
    base = [16 + 40 + ((len(it) + 1) // 2) * RH + 16 for _, it in groups]
    total_base = sum(base) + GAP * max(0, len(groups) - 1)
    # 多余空间均摊到组间间距，卡片本身按内容紧凑，不再被拉高撑白
    gap = GAP + (max(0, (BOTTOM - TOP) - total_base) // max(1, len(groups) - 1)) if len(groups) > 1 else GAP
    y = TOP
    group_rects = []
    for i, (title, items) in enumerate(groups):
        ch = base[i]
        group_rects.append([y, y + ch])
        draw_group(y, title, items, ch)
        y += ch + gap

    m.ctext(d, W / 2, 1760, "这台车适不适合你，看完卖点自己判断", m.font(28, False), theme["sub"])
    m.ctext(d, W / 2, 1828, "想看哪台车的速览，评论区点名", m.font(26, False), theme["sub"])

    lay = m.Image.new("RGBA", im.size, (0, 0, 0, 0))
    ld = m.ImageDraw.Draw(lay)
    lf = m.ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 28)
    tw = ld.textlength("AI评车", font=lf)
    ld.text((W - 44 - int(tw), 1822), "AI评车", font=lf, fill=(220, 230, 235, 128))
    im = m.Image.alpha_composite(im.convert("RGBA"), lay).convert("RGB")

    with open_image_target(image_dir(), rec.get("成图") or ("单车速览_%s.png" % car)) as (out, fp):
        im.save(fp, format="PNG")
    # 落分组卡片坐标 sidecar，供视频「逐行弹出」动画对齐
    meta = os.path.splitext(out)[0] + ".rows.json"
    with open(meta, "w", encoding="utf-8") as f:
        json.dump({"rows": group_rects}, f, ensure_ascii=False)
    return out
