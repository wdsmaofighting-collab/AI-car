# -*- coding: utf-8 -*-
"""新版式探索样例：双栏 VS 对比卡（对标图形式 + 自有配色）。

- 参数行沿用现有大多数车都有的项，缺值行不展示；不编数据。
- 配色：米白底，左墨青 / 右暖赭，占优项沿用深红加粗；不照搬对标图红蓝。
- 仅出静态样例，不接视频链路。
"""
import os
import sys
import importlib.util

from PIL import Image, ImageDraw, ImageFont

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

_spec = importlib.util.spec_from_file_location("m", os.path.join(_HERE, "make_vs_modes.py"))
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)
m.set_theme("light")
m.load()

BASE = m.BASE
OUTDIR = os.path.join(BASE, "03_对比方案", "新版式样例")
os.makedirs(OUTDIR, exist_ok=True)

# ---- 自有配色（不照搬对标图红蓝）----
BG = (244, 242, 237)
INK = (15, 23, 32)
SUB = (92, 103, 117)
LINE = (227, 223, 214)
CARD = (255, 255, 255)
LEFT = (47, 107, 99)      # 墨青
RIGHT = (154, 107, 63)    # 暖赭
GOLD = (138, 106, 53)
WIN = (176, 58, 46)
CHIP = (234, 230, 221)
CHIPTX = (71, 85, 105)
WHITE = (255, 255, 255)

W, H = m.W, m.H

# ---- 参数行：沿用现有大多数车都有的项 ----
def _car_len(r):
    return m.num((r.get("长*宽*高(mm)") or "").split("*")[0])

SPEC = [
    ("车身尺寸", m.dims_str, _car_len, "max"),
    ("轴距", lambda r: (r.get("轴距(mm)") or "") + "mm",
     lambda r: m.num(r.get("轴距(mm)")), "max"),
    ("动力", m.power_str, m.hp, "max"),
    ("悬架", m.susp_str, None, None),
    ("驱动", m.drive_str, None, None),
    ("整备质量", m.mass_str, None, None),
    ("能耗", m.energy_cmp, None, None),
    ("后备厢", m.boot, None, None),
    ("中控屏", m.screen, lambda r: m.num(r.get("中控屏幕尺寸")), "max"),
]

PAIRS = [
    ("现代索纳塔", "日产天籁", "13万 索纳塔和天籁怎么选"),
    ("智己LS9", "魏牌V9XPHEV", "33万级大型SUV怎么选"),
    ("别克GL8PHEV", "比亚迪M9", "23万级中大型MPV怎么选"),
    ("宝马X5", "奔驰GLE", "60万 宝马X5对奔驰GLE"),
]


def pair_trims(a, b):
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


def _item(car, raw):
    return {"name": car,
            "cfg": "%s %s" % (raw.get("year", ""), raw.get("trim", "")),
            "price": raw.get("price") or "",
            "file": raw.get("file"),
            "raw": raw}


def _fit(d, s, maxw, size, bold=True):
    return m.fit(d, s, maxw, size, bold=bold)


def draw_preview(a_name, b_name, title, out_path):
    ra, rb = pair_trims(a_name, b_name)
    a, b = _item(a_name, ra), _item(b_name, rb)

    items, wa, wb, tie = m.build_items(ra, rb, SPEC)
    # 缺值行不展示；两边值相同判平
    items = [it for it in items
             if str(it[1]).strip() not in ("", "-", "—", "暂无")
             and str(it[2]).strip() not in ("", "-", "—", "暂无")]
    items = [(lb, va, vb, 0 if str(va).strip() == str(vb).strip() else win)
             for lb, va, vb, win in items]
    wa = sum(1 for it in items if it[3] < 0)
    wb = sum(1 for it in items if it[3] > 0)
    tie = sum(1 for it in items if it[3] == 0)

    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)

    # 标题 + 副标题
    m.ctext(d, W / 2, 76, title, _fit(d, title, 950, 46), INK)
    sub = "%s · %s" % (ra.get("级别") or "", ra.get("能源类型") or "")
    m.ctext(d, W / 2, 142, sub, _fit(d, sub, 900, 24, bold=False), SUB)

    # 左右车名色条
    bar_y, bar_h = 208, 58
    for item, cx, col in ((a, 270, LEFT), (b, 810, RIGHT)):
        ft = _fit(d, item["name"], 380, 30)
        bb = d.textbbox((0, 0), item["name"], font=ft)
        tw = bb[2] - bb[0]
        d.rounded_rectangle((cx - tw / 2 - 26, bar_y, cx + tw / 2 + 26, bar_y + bar_h),
                            radius=29, fill=col)
        d.text((cx - tw / 2 - bb[0], bar_y + (bar_h - (bb[3] - bb[1])) / 2 - bb[1]),
               item["name"], font=ft, fill=WHITE)

    # 车图面板
    panel_top, panel_bot = 296, 566
    d.rounded_rectangle((24, panel_top, 516, panel_bot), radius=26, fill=CARD)
    d.rounded_rectangle((564, panel_top, 1056, panel_bot), radius=26, fill=CARD)
    for item, cx in ((a, 270), (b, 810)):
        p = os.path.join(m.IMGS, item.get("file") or "")
        if os.path.exists(p):
            car = Image.open(p).convert("RGBA")
            car.thumbnail((400, 220), Image.LANCZOS)
            x = int(cx - car.width / 2)
            y = int(panel_top + 18 + (220 - car.height) / 2)
            im.paste(car, (x, y), car)
        # 面板内底部：配置 + 价格
        m.ctext(d, cx, panel_bot - 58, item["cfg"], _fit(d, item["cfg"], 430, 18, False), SUB)
        m.ctext(d, cx, panel_bot - 32, item["price"], m.font(30), GOLD)

    # 中部 VS
    vx, vy = 540, 396
    d.ellipse((vx - 46, vy - 46, vx + 46, vy + 46), fill=BG, outline=LINE, width=2)
    m.ctext(d, vx, vy - 26, "VS", m.font(34), GOLD)

    # 参数表（三列）
    y = 624
    n = max(len(items), 1)
    rh = int(min(104, max(76, (1470 - y) / n)))
    for label, va, vb, win in items:
        vy = y + (rh - 40) / 2
        fa = _fit(d, va, 298, 29, bold=True)
        m.rtext(d, 428, vy, va, fa, WIN if win < 0 else INK)
        fb = _fit(d, vb, 304, 29, bold=True)
        d.text((652, vy - 2), vb, font=fb, fill=WIN if win > 0 else INK)

        cx = 540
        cy = y + (rh - 46) / 2
        d.rounded_rectangle((cx - 88, cy, cx + 88, cy + 46), radius=23, fill=CHIP)
        lf = _fit(d, label, 160, 21)
        bb = d.textbbox((0, 0), label, font=lf)
        d.text((cx - (bb[2] - bb[0]) / 2 - bb[0],
                cy + (46 - (bb[3] - bb[1])) / 2 - bb[1]), label, font=lf, fill=CHIPTX)

        y += rh
        d.line([(120, y - 16), (960, y - 16)], fill=LINE, width=1)

    # 胜场统计
    verdict = "%s 占优 %d · %s 占优 %d · 持平 %d" % (a_name, wa, b_name, wb, tie)
    m.ctext(d, W / 2, 1496, verdict, _fit(d, verdict, 860, 24), INK)

    # 脚注 + 互动句 + 水印
    m.ctext(d, W / 2, 1556, "参数以官方公布为准", m.font(18, False), SUB)
    m.ctext(d, W / 2, 1606, "评论区说说你的选择", m.font(26, False), SUB)

    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    wf = ImageFont.truetype(m.FR, 28)
    wt = "AI评车"
    tw = ld.textlength(wt, font=wf)
    ld.text((W - 44 - int(tw), 1580), wt, font=wf, fill=(45, 45, 45, 128))
    im = Image.alpha_composite(im.convert("RGBA"), lay).convert("RGB")

    im.save(out_path)
    return out_path, len(items)


def main():
    for i, (a, b, title) in enumerate(PAIRS, 1):
        out = os.path.join(OUTDIR, "样例%d_%s_vs_%s.png" % (i, a, b))
        path, n = draw_preview(a, b, title, out)
        print("[+] %s  参数行 %d" % (os.path.basename(path), n))


if __name__ == "__main__":
    main()
