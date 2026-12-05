# -*- coding: utf-8 -*-
"""新形态样例：单车速览（一台车讲卖点，不做对垒）。探索样例，不接正式排期。

信息只取总表实有字段，空值/「-」自动跳过；不上总表没有的配置列（铁律 58/60）。
"""
import os
import sys

SC = r"D:\work\副业\ai_-car\新探索\05_脚本"
sys.path.insert(0, SC)
import make_vs_modes as m  # noqa: E402

m.load()
CAR = "吉利银河星耀7"
r = m.pick(CAR)


def g(k):
    return m._cell(r, k)


# ---- 取值（空值不入卡）----
power = m.power_str(r)
sys_pwr = ("%skW · %sN·m" % (g("最大功率(kW)"), g("最大扭矩(N·m)"))) if g("最大功率(kW)") else ""
accel = (g("官方0-100km/h加速(s)") + "s") if g("官方0-100km/h加速(s)") else ""
gear = g("变速箱")
ev = m.ev_range(r)
loss = g("最低荷电状态油耗(L/100km)WLTC") or g("最低荷电状态油耗(L/100km)CLTC") or g("最低荷电状态油耗(L/100km)NEDC")
loss = (loss + "L/100km") if loss else ""
kwh = (g("百公里耗电量(kWh/100km)") + "kWh/100km") if g("百公里耗电量(kWh/100km)") else ""
bat = " ".join(x for x in (g("电池类型"), g("电池能量(kWh)") + "kWh" if g("电池能量(kWh)") else "") if x)
dims = m.dims_str(r)
wb = (g("轴距(mm)") + "mm") if g("轴距(mm)") else ""
susp = m.susp_str(r)
drv = m.drive_str(r)
scr = m.screen(r)
seat = m.seat_mat(r)
spk = g("扬声器数量")
body = g("车身结构")

groups = [
    ("动力", [("动力总成", power), ("系统综合", sys_pwr), ("零百加速", accel), ("变速箱", gear)]),
    ("能耗", [("纯电续航", ev), ("亏电油耗", loss), ("百公里耗电", kwh), ("电池", bat)]),
    ("空间底盘", [("车身尺寸", dims), ("轴距", wb), ("悬架", susp), ("驱动", drv)]),
    ("座舱", [("中控屏", scr), ("座椅材质", seat), ("音响", spk), ("车身结构", body)]),
]

# ---- 画布 ----
W, H = 1080, 1920
BG = (244, 242, 237)
INK = (15, 23, 32)
SUB = (92, 103, 117)
TEAL = (47, 107, 99)
WHITE = (255, 255, 255)

im = m.Image.new("RGB", (W, H), BG)
d = m.ImageDraw.Draw(im)

ENERGY_SHORT = {"插电式混合动力": "插混", "纯电动": "纯电", "油电混动": "混动"}
es = ENERGY_SHORT.get(r.get("能源类型", ""), r.get("能源类型", ""))
m.ctext(d, W / 2, 96, CAR, m.fit(d, CAR, 900, 50), INK)
m.ctext(d, W / 2, 164, "%s · %s · %s" % (r.get("级别", ""), es, r.get("price", "")),
        m.fit(d, "中型车 · 插混 · 10.88万", 860, 24, bold=False), SUB)

# 单车图
imgp = os.path.join(m.IMGS, "吉利银河星耀7_2026款_45.png")
if os.path.exists(imgp):
    car = m.Image.open(imgp).convert("RGBA")
    car.thumbnail((520, 300), m.Image.LANCZOS)
    im.paste(car, (int(W / 2 - car.width / 2), 210 + (300 - car.height) // 2), car)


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
for title, items in groups:
    y = draw_group(y, title, items)

# 结论 + CTA
m.ctext(d, W / 2, 1480, "这台车适不适合你，看完卖点自己判断", m.font(28, False), SUB)
m.ctext(d, W / 2, 1560, "想看哪台车的速览，评论区点名", m.font(26, False), SUB)

# 水印
lay = m.Image.new("RGBA", im.size, (0, 0, 0, 0))
ld = m.ImageDraw.Draw(lay)
lf = m.ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 28)
tw = ld.textlength("AI评车", font=lf)
ld.text((W - 44 - int(tw), 1554), "AI评车", font=lf, fill=(45, 45, 45, 128))
im = m.Image.alpha_composite(im.convert("RGBA"), lay).convert("RGB")

OUT = r"D:\work\副业\ai_-car\新探索\03_对比方案\新形态样例"
os.makedirs(OUT, exist_ok=True)
out = os.path.join(OUT, "单车速览_吉利银河星耀7.png")
im.save(out)
print("saved:", out)
for t, its in groups:
    print(t, [(l, v) for l, v in its if v])
