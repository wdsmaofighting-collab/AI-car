# -*- coding: utf-8 -*-
"""单车速览信息卡渲染：四组 16 项要点（动力/能耗/空间底盘/座舱）。

信息只取总表实有字段，空值/「-」自动跳过；不上总表没有的配置列（铁律 58/60）。
"""
import os

import make_vs_modes as m
from core import config as C

ENERGY_SHORT = {"插电式混合动力": "插混", "纯电动": "纯电", "油电混动": "混动"}


def _g(r, k):
    return m._cell(r, k)


def _collect(r):
    """16 项要点分组；空值项在画卡时过滤。"""
    power = m.power_str(r)
    sys_pwr = ("%skW · %sN·m" % (_g(r, "最大功率(kW)"), _g(r, "最大扭矩(N·m)"))) if _g(r, "最大功率(kW)") else ""
    accel = (_g(r, "官方0-100km/h加速(s)") + "s") if _g(r, "官方0-100km/h加速(s)") else ""
    gear = _g(r, "变速箱")
    ev = m.ev_range(r)
    loss = _g(r, "最低荷电状态油耗(L/100km)WLTC") or _g(r, "最低荷电状态油耗(L/100km)CLTC") or _g(r, "最低荷电状态油耗(L/100km)NEDC")
    loss = (loss + "L/100km") if loss else ""
    kwh = (_g(r, "百公里耗电量(kWh/100km)") + "kWh/100km") if _g(r, "百公里耗电量(kWh/100km)") else ""
    bat = " ".join(x for x in (_g(r, "电池类型"), _g(r, "电池能量(kWh)") + "kWh" if _g(r, "电池能量(kWh)") else "") if x)
    dims = m.dims_str(r)
    wb = (_g(r, "轴距(mm)") + "mm") if _g(r, "轴距(mm)") else ""
    susp = m.susp_str(r)
    drv = m.drive_str(r)
    scr = m.screen(r)
    seat = m.seat_mat(r)
    spk = _g(r, "扬声器数量")
    body = _g(r, "车身结构")

    return [
        ("动力", [("动力总成", power), ("系统综合", sys_pwr), ("零百加速", accel), ("变速箱", gear)]),
        ("能耗", [("纯电续航", ev), ("亏电油耗", loss), ("百公里耗电", kwh), ("电池", bat)]),
        ("空间底盘", [("车身尺寸", dims), ("轴距", wb), ("悬架", susp), ("驱动", drv)]),
        ("座舱", [("中控屏", scr), ("座椅材质", seat), ("音响", spk), ("车身结构", body)]),
    ]


def render_card(rec, idx=0):
    """出一张单车速览卡，返回成图绝对路径。"""
    car = (rec.get("车A") or rec.get("车系") or "").strip()
    m.load()
    r = m.pick(car)

    W, H = 1080, 1920
    BG, INK, SUB, TEAL, WHITE = (244, 242, 237), (15, 23, 32), (92, 103, 117), (47, 107, 99), (255, 255, 255)
    im = m.Image.new("RGB", (W, H), BG)
    d = m.ImageDraw.Draw(im)

    es = ENERGY_SHORT.get(r.get("能源类型", ""), r.get("能源类型", ""))
    m.ctext(d, W / 2, 96, car, m.fit(d, car, 900, 50), INK)
    sub = "%s · %s · %s" % (r.get("级别", ""), es, r.get("price", ""))
    m.ctext(d, W / 2, 164, sub, m.fit(d, sub, 860, 24, bold=False), SUB)

    # 单车图：素材库匹配 file 外键，落到车图目录
    file_name = (r.get("file") or "").strip()
    imgp = os.path.join(m.IMGS, file_name) if file_name else ""
    if imgp and os.path.exists(imgp):
        car_img = m.Image.open(imgp).convert("RGBA")
        car_img.thumbnail((520, 300), m.Image.LANCZOS)
        im.paste(car_img, (int(W / 2 - car_img.width / 2), 210 + (300 - car_img.height) // 2), car_img)

    def draw_group(y, title, items):
        items = [(l, v) for l, v in items if v]
        if not items:
            return y
        rows = (len(items) + 1) // 2
        ch = 24 + 46 + rows * 58 + 20
        d.rounded_rectangle((60, y, 1020, y + ch), radius=26, fill=WHITE)
        d.rounded_rectangle((60, y, 260, y + 46), radius=26, fill=TEAL)
        m.ctext(d, 160, y + 10, title, m.font(26), WHITE)
        for i, (l, v) in enumerate(items):
            cx = 110 if i % 2 == 0 else 560
            cy = y + 70 + (i // 2) * 58
            d.text((cx, cy), l, font=m.font(20, False), fill=SUB)
            d.text((cx, cy + 26), v, font=m.fit(d, v, 420, 25, True), fill=INK)
        return y + ch + 26

    y = 540
    for title, items in _collect(r):
        y = draw_group(y, title, items)

    m.ctext(d, W / 2, 1480, "这台车适不适合你，看完卖点自己判断", m.font(28, False), SUB)
    m.ctext(d, W / 2, 1560, "想看哪台车的速览，评论区点名", m.font(26, False), SUB)

    lay = m.Image.new("RGBA", im.size, (0, 0, 0, 0))
    ld = m.ImageDraw.Draw(lay)
    lf = m.ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 28)
    tw = ld.textlength("AI评车", font=lf)
    ld.text((W - 44 - int(tw), 1554), "AI评车", font=lf, fill=(45, 45, 45, 128))
    im = m.Image.alpha_composite(im.convert("RGBA"), lay).convert("RGB")

    os.makedirs(C.IMGDIR, exist_ok=True)
    out = os.path.join(C.IMGDIR, rec.get("成图") or ("单车速览_%s.png" % car))
    im.save(out)
    return out
