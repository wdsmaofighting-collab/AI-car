# -*- coding: utf-8 -*-
"""新形态样例：单车速览（一台车讲卖点，不做对垒）。探索样例，不接正式排期。临时探针，跑完删除。"""
import os
import sys

SC = r"D:\work\副业\ai_-car\新探索\05_脚本"
sys.path.insert(0, SC)
import make_vs_modes as m  # noqa: E402

m.load()
r = m.pick("吉利银河星耀7")
print("trim:", r.get("trim"), "| price:", r.get("price"), "| 级别:", r.get("级别"), "| 能源:", r.get("能源类型"))
print("power:", m.power_str(r), "| hp:", m.hp(r))
print("energy:", m.energy_cmp(r))
print("dims:", m.dims_str(r), "| 轴距:", r.get("轴距(mm)"))
print("screen:", m.screen(r))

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
# 标题 + 副标
m.ctext(d, W / 2, 110, "吉利银河星耀7", m.fit(d, "吉利银河星耀7", 900, 50), INK)
m.ctext(d, W / 2, 180, "%s · %s · %s" % (r.get("级别", ""), es, r.get("price", "")),
        m.fit(d, "中型车 · 插混 · 10.88万", 860, 24, bold=False), SUB)

# 单车图
imgp = os.path.join(m.IMGS, "吉利银河星耀7_2026款_45.png")
if os.path.exists(imgp):
    car = m.Image.open(imgp).convert("RGBA")
    car.thumbnail((560, 340), m.Image.LANCZOS)
    im.paste(car, (int(W / 2 - car.width / 2), 250 + (340 - car.height) // 2), car)

# 三张卖点卡
cards = [
    ("动力系统", m.power_str(r)),
    ("能耗口径", m.energy_cmp(r)),
    ("车身空间", "%s · 轴距%smm" % (m.dims_str(r), r.get("轴距(mm)", ""))),
]
y = 640
CH = 160
for label, val in cards:
    d.rounded_rectangle((60, y, 1020, y + CH), radius=26, fill=WHITE)
    d.rounded_rectangle((60, y, 280, y + CH), radius=26, fill=TEAL)
    m.ctext(d, 170, y + CH / 2 - 20, label, m.font(30), WHITE)
    d.text((320, y + CH / 2 - 16), val, font=m.fit(d, val, 620, 28, True), fill=INK)
    y += CH + 40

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
