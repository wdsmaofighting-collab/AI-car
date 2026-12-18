# -*- coding: utf-8 -*-
"""三支实验样片的画面。

统一节奏（为什么这么设计）：预检要求「封面与首帧一致」，而封面取第 6 秒帧。
    0.00~0.06  定格结论（= 终态，同时作为首帧）
    0.06~0.52  动画重演（画曲线 / 撑车位 / 长电池）
    0.52~1.00  停格看结论
第 6.0 秒（归一化 0.625）落在停格段，画面与首帧逐像素一致 → 封面差≈0。
H9 那支的故事是「2.4 米 → 2.6 米 → 回到 2.4 米」，所以它自带三角时间轴，
首帧和第 6 秒都停在 2.4 米（与口播一致）。
"""
from PIL import Image, ImageDraw

from core.motion import draw as D
from core.motion import theme as T

ANIM_START = 0.06
ANIM_END = 0.52


class BaseScene:
    kind = ""
    kicker = "AI 评车 · 实验"

    def __init__(self, data):
        self.d = data
        self.title = data.get("title") or ""
        self.subtitle = data.get("subtitle") or ""

    def frame(self, t):
        img = Image.new("RGB", (T.W, T.H), T.BG_TOP)
        D.bg(img)
        d = ImageDraw.Draw(img)
        y = D.header(d, self.kicker, self.title, self.subtitle)
        self._draw(img, d, max(y + 30, 470), self._progress(t))
        D.watermark(img)
        return img

    @staticmethod
    def _progress(t):
        if t < ANIM_START or t >= ANIM_END:
            return 1.0
        return max(0.0, min(1.0, (t - ANIM_START) / (ANIM_END - ANIM_START)))

    def _draw(self, img, d, top, g):  # pragma: no cover - 子类实现
        raise NotImplementedError


def _cm(m):
    return "%.1f" % (m * 100.0)


class SamePriceEVScene(BaseScene):
    """星愿：同样 7.18 万，要全景影像还是多 100 公里续航。"""

    kind = "same_price_ev"

    def _draw(self, img, d, top, g):
        a, b = self.d["a"], self.d["b"]

        # 价格牌（把价格收进面板，避免大字压到卡片上）
        D.panel(img, [64, top, T.W - 64, top + 214], radius=30,
                fill=(28, 38, 54, 255), outline=(70, 92, 120, 255))
        d0 = ImageDraw.Draw(img)
        D.text(d0, (T.W // 2, top + 30), "同价 %s 万" % self.d["price_wan"], 96,
               bold=True, anchor="ma")
        D.text(d0, (T.W // 2, top + 156), "两台车同一个指导价", 30,
               color=T.INK_DIM, anchor="ma")

        card_top = top + 250
        card_h = 520
        gap = 32
        cw = (T.W - 128 - gap) // 2
        for i, item in enumerate((a, b)):
            x = 64 + i * (cw + gap)
            accent = T.ACCENT_COOL if i == 0 else T.ACCENT
            D.panel(img, [x, card_top, x + cw, card_top + card_h], radius=30)
            dd = ImageDraw.Draw(img)
            D.text(dd, (x + 30, card_top + 34), item["trim"], 40, bold=True, max_w=cw - 60)
            D.text(dd, (x + 30, card_top + 96), "%d" % int(item["cltc"]), 104,
                   color=accent, bold=True)
            unit_w = D.text_size("%d" % int(item["cltc"]), 104, True)[0]
            D.text(dd, (x + 30 + unit_w + 10, card_top + 158), "km", 40, color=accent)
            D.text(dd, (x + 30, card_top + 214), "CLTC 标称续航", 26, color=T.INK_DIM)
            ratio = (float(item["cltc"]) / 500.0) * g
            D.bar(dd, x + 30, card_top + 258, cw - 60, 30, ratio, accent)
            D.text(dd, (x + 30, card_top + 322), "影像配置", 26, color=T.INK_DIM)
            D.text(dd, (x + 30, card_top + 362), item["image"], 42, bold=True,
                   max_w=cw - 60)
            # 差价零的提示牌
            if i == 0:
                D.text(dd, (x + cw - 30, card_top + 34), "同价", 26, color=T.OK,
                       anchor="ra")

        # 结论
        cy = card_top + card_h + 36
        D.panel(img, [64, cy, T.W - 64, cy + 200],
                fill=(44, 34, 22, 255), outline=(120, 90, 50, 255), radius=26)
        d3 = ImageDraw.Draw(img)
        D.text(d3, (96, cy + 26), "同样价钱，换来的是", 30, color=T.INK_DIM)
        D.text(d3, (96, cy + 74),
               "少 %d 公里续航，换一套全景影像" % int(abs(b["cltc"] - a["cltc"])),
               44, bold=True, max_w=T.W - 240)
        D.text(d3, (96, cy + 142), "续航为标称值；影像配置以厂家配置表为准", 25,
               color=T.INK_DIM, max_w=T.W - 240)
        D.text(d3, (96, cy + 240), "数据：车型配置总表（2026-12 快照）· 续航均为 CLTC 标称值",
               23, color=T.INK_DIM, max_w=T.W - 200)


class PaybackHEVScene(BaseScene):
    """星瑞：混动贵 6000 元，跑多少公里把油费省回来。"""

    kind = "payback_hev"

    X0, X1 = 170, 1000
    Y0, Y1 = 860, 1420

    def _px(self, km):
        return self.X0 + (self.X1 - self.X0) * (km / 60000.0)

    def _py(self, yuan):
        return self.Y1 - (self.Y1 - self.Y0) * (yuan / 30000.0)

    def _draw(self, img, d, top, g):
        a, b = self.d["a"], self.d["b"]
        oil = float(self.d["oil_price"])
        gas_rate = float(a["wltc"]) * oil / 100.0
        hev_rate = float(b["wltc"]) * oil / 100.0
        payback = float(self.d["payback_km"])

        # 指导价对照条
        strip_y = top
        half = (T.W - 128 - 24) // 2
        for i, (label, price, col) in enumerate((
                ("汽油 %s" % a["trim"].split()[-1], self.d["price_gas"], T.ACCENT),
                ("油混 %s" % b["trim"].split()[-1], self.d["price_hev"], T.ACCENT_COOL))):
            x = 64 + i * (half + 24)
            D.panel(img, [x, strip_y, x + half, strip_y + 118], radius=24)
            dd = ImageDraw.Draw(img)
            D.text(dd, (x + 26, strip_y + 18), label, 28, color=T.INK_DIM, max_w=half - 52)
            D.text(dd, (x + 26, strip_y + 54), "%s 万" % price, 46, bold=True, color=col)
        D.text(d, (T.W // 2, strip_y + 132), "指导价差 %d 元" % int(self.d["diff_yuan"]),
               30, color=T.OK, bold=True, anchor="ma")

        # 坐标轴
        d.line([(self.X0, self.Y1), (self.X1, self.Y1)], fill=(90, 108, 132), width=3)
        d.line([(self.X0, self.Y1), (self.X0, self.Y0)], fill=(90, 108, 132), width=3)
        for km in (0, 20000, 40000, 60000):
            x = self._px(km)
            d.line([(x, self.Y1), (x, self.Y1 + 12)], fill=(90, 108, 132), width=2)
            D.text(d, (x, self.Y1 + 20), "%d" % km, 25, color=T.INK_DIM, anchor="ma")
        D.text(d, (self.X1, self.Y1 + 62), "累计里程 km", 25, color=T.INK_DIM, anchor="ra")
        for yuan in (0, 10000, 20000, 30000):
            yy = self._py(yuan)
            d.line([(self.X0 - 12, yy), (self.X0, yy)], fill=(90, 108, 132), width=2)
            D.text(d, (self.X0 - 20, yy), "%d" % yuan, 25, color=T.INK_DIM, anchor="rm")
        D.text(d, (self.X0 - 34, self.Y0 - 74), "累计油费 元", 25, color=T.INK_DIM)

        # 曲线按进度画到 max_km
        max_km = 60000.0 * g
        km = 0.0
        while km <= max_km + 1e-6:
            x = self._px(km)
            yg = self._py(gas_rate * km)
            yh = self._py(hev_rate * km)
            d.ellipse([x - 2.5, yg - 2.5, x + 2.5, yg + 2.5], fill=T.ACCENT)
            d.ellipse([x - 2.5, yh - 2.5, x + 2.5, yh + 2.5], fill=T.ACCENT_COOL)
            km += 200.0

        # 交点：在回本里程处标出两车累计油费差恰好等于指导价差
        if payback <= max_km:
            xp = self._px(payback)
            yg = self._py(gas_rate * payback)
            yh = self._py(hev_rate * payback)
            d.line([(xp, yg), (xp, self.Y1)], fill=T.OK, width=3)
            d.line([(xp - 14, yg), (xp + 14, yg)], fill=T.OK, width=3)
            d.line([(xp - 14, yh), (xp + 14, yh)], fill=T.OK, width=3)
            D.text(d, (xp - 18, yg - 64), "回本点：省回 %d 元" % int(self.d["diff_yuan"]),
                   28, color=T.OK, bold=True, anchor="ra")
            D.text(d, (xp - 8, self.Y1 + 20), "%.1f 万" % (payback / 10000.0), 25,
                   color=T.OK, anchor="ra", bold=True)

        # 图例
        ly = self.Y1 + 104
        d.ellipse([self.X0, ly + 8, self.X0 + 18, ly + 26], fill=T.ACCENT)
        D.text(d, (self.X0 + 30, ly), "汽油 %s L/100km" % a["wltc"], 28)
        d.ellipse([self.X0 + 330, ly + 8, self.X0 + 348, ly + 26], fill=T.ACCENT_COOL)
        D.text(d, (self.X0 + 360, ly), "油混 %s L/100km" % b["wltc"], 28)

        # 数字条
        top2 = ly + 76
        D.panel(img, [64, top2, T.W - 64, top2 + 196], radius=26)
        d2 = ImageDraw.Draw(img)
        cells = [
            ("指导价差", "%d 元" % int(self.d["diff_yuan"]), T.INK),
            ("每百公里省", "%.2f 元" % float(self.d["saving"]), T.ACCENT),
            ("回本里程", "%.1f 万公里" % (payback / 10000.0), T.OK),
        ]
        for i, (k, v, col) in enumerate(cells):
            cx = 96 + i * 306
            D.text(d2, (cx, top2 + 30), k, 26, color=T.INK_DIM)
            D.text(d2, (cx, top2 + 72), v, 44, color=col, bold=True, max_w=280)
        D.text(d2, (96, top2 + 146), "油价按 %.2f 元/升假设；只比油费，未计保养与残值"
               % oil, 23, color=T.INK_DIM, max_w=T.W - 200)


class ParkingScene(BaseScene):
    """H9：2.4 米车位停进去，每边还剩多少；扩到 2.6 米又多多少。"""

    kind = "parking_fit"
    PX_PER_M = 150.0
    SLOT_TOP = 580
    SLOT_H = 760

    @staticmethod
    def _progress(t):
        """三角时间轴：2.4m（首帧）→ 2.6m（峰）→ 2.4m（第 6 秒）。"""
        if t < 0.06:
            return 0.0
        if t < 0.42:
            return (t - 0.06) / 0.36
        if t < 0.60:
            return max(0.0, (0.60 - t) / 0.18)
        return 0.0

    def _draw(self, img, d, top, g):
        width_m = float(self.d["car_width_mm"]) / 1000.0
        slot0 = float(self.d["slot_min_m"])
        slot1 = float(self.d["slot_max_m"])
        slot = slot0 + (slot1 - slot0) * g
        margin = (slot - width_m) / 2.0
        cx = T.W / 2.0
        half = slot * self.PX_PER_M / 2.0
        x1, x2 = cx - half, cx + half
        slot_top = self.SLOT_TOP
        slot_bot = slot_top + self.SLOT_H

        D.text(d, (64, top - 6), "俯视示意 · 等比例 %.0f 像素/米" % self.PX_PER_M,
               24, color=T.INK_DIM)
        D.text(d, (T.W - 64, top - 6), "车宽 %d mm · 车长 %d mm"
               % (int(self.d["car_width_mm"]), int(self.d["car_length_mm"])),
               24, color=T.INK_DIM, anchor="ra")

        # 车位：虚线边界 + 底边线
        for yy in range(slot_top, slot_bot, 30):
            d.line([(x1, yy), (x1, min(yy + 18, slot_bot))], fill=(150, 170, 194), width=5)
            d.line([(x2, yy), (x2, min(yy + 18, slot_bot))], fill=(150, 170, 194), width=5)
        d.line([(x1 - 46, slot_bot), (x2 + 46, slot_bot)], fill=T.INK_DIM, width=4)

        # 车身（宽长同比例，不做压扁）
        car_w = width_m * self.PX_PER_M
        car_h = min(float(self.d["car_length_mm"]) / 1000.0 * self.PX_PER_M, self.SLOT_H - 20)
        cy = slot_top + self.SLOT_H / 2.0
        box = [cx - car_w / 2, cy - car_h / 2, cx + car_w / 2, cy + car_h / 2]
        D.panel(img, box, fill=(58, 72, 92, 255), outline=(184, 202, 224, 255),
                radius=30, width=4)
        d3 = ImageDraw.Draw(img)
        d3.rounded_rectangle([box[0] + 22, box[1] + car_h * 0.14,
                              box[2] - 22, box[1] + car_h * 0.30],
                             radius=16, fill=(30, 40, 56))
        d3.rounded_rectangle([box[0] + 22, box[1] + car_h * 0.68,
                              box[2] - 22, box[1] + car_h * 0.84],
                             radius=16, fill=(30, 40, 56))
        D.text(d3, (cx, cy - 14), "哈弗H9", 44, bold=True, anchor="ma")
        D.text(d3, (cx, cy + 44), "探境版", 26, color=T.INK_DIM, anchor="ma")

        # 每侧余量：从间隙引到车位外侧标注，避免压到车身边线
        for xa, xb, sign in ((x1, box[0], -1), (box[2], x2, 1)):
            my = slot_top + 90
            d.line([(xa, my), (xb, my)], fill=T.ACCENT, width=3)
            d.line([(xa, my - 9), (xa, my + 9)], fill=T.ACCENT, width=3)
            d.line([(xb, my - 9), (xb, my + 9)], fill=T.ACCENT, width=3)
            tip_x = xa - 18 if sign < 0 else xb + 18
            anchor_x = tip_x - 30 if sign < 0 else tip_x + 30
            d.line([((xa + xb) / 2.0, my), (tip_x + (30 if sign < 0 else -30), my - 70)],
                   fill=T.ACCENT, width=2)
            D.text(d, (anchor_x, my - 96), "%s %s cm" % ("左" if sign < 0 else "右",
                                                        _cm(margin)),
                   30, color=T.ACCENT, bold=True,
                   anchor="ra" if sign < 0 else "la")

        # 车位宽度标注
        D.dim_arrow_h(d, x1, x2, slot_bot + 70, T.INK,
                      label="车位宽 %.2f 米" % slot, size=36, above=True)
        D.dim_arrow_h(d, box[0], box[2], slot_bot + 132, T.ACCENT_COOL,
                      label="车宽 %.2f 米" % width_m, size=28, above=True)

        # 结论
        top3 = slot_bot + 186
        D.panel(img, [64, top3, T.W - 64, top3 + 232],
                fill=(44, 34, 22, 255), outline=(120, 90, 50, 255), radius=26)
        d4 = ImageDraw.Draw(img)
        D.text(d4, (96, top3 + 24), "车位 %.1f 米时，每侧余量" % slot, 30,
               color=T.INK_DIM, max_w=T.W - 200)
        D.text(d4, (96, top3 + 66), "%s 厘米" % _cm(margin), 80, color=T.ACCENT,
               bold=True)
        D.text(d4, (96, top3 + 176),
               "未计后视镜与开门空间；车长 %d mm" % int(self.d["car_length_mm"]),
               24, color=T.INK_DIM, max_w=T.W - 200)


SCENES = {
    "same_price_ev": SamePriceEVScene,
    "payback_hev": PaybackHEVScene,
    "parking_fit": ParkingScene,
}


def build_scene(data):
    kind = data.get("kind")
    if kind not in SCENES:
        raise KeyError("未知样片类型：%r（可选 %s）" % (kind, "、".join(SCENES)))
    return SCENES[kind](data)
