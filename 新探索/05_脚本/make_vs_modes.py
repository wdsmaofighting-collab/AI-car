r"""8 种对比方式出图（1080×1920，默认深色版）

版式安全区：视频号竖版图全屏时顶部约 96px、底部约 280px 会被导航/评论区盖住，
所以正文一律收在 SAFE_TOP ~ SAFE_BOT 之间，CTA 做成带底的互动条贴着安全线放。

用法：
  python make_vs_modes.py              # 深色（视频号主色）
  python make_vs_modes.py --theme light # 白底版，另存到 03_对比方案\白底版\
"""
import argparse
import csv
import os
import re

from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE = r"D:\work\副业\ai_-car\新探索"
MASTER = os.path.join(BASE, "02_参数库", "车型配置总表.csv")
OUT = os.path.join(BASE, "03_对比方案")
IMGS = os.path.join(BASE, "01_素材库", "车图")

W, H = 1080, 1920
SAFE_TOP = 96
SAFE_BOT = 1640

THEMES = {
    "dark": dict(bg="#0B0D10", ink="#F2EFE7", sub="#8A8578", line="#262A30",
                 chip="#1E232A", chiptx="#B5AFA2", gold="#D3AC66", win="#F0664C",
                 bar="#282C33", card="#14171B", boxcard="#16191E", halo=(78, 72, 60)),
    "light": dict(bg="#F4F2ED", ink="#0F1720", sub="#5C6775", line="#E3DFD6",
                  chip="#EAE6DD", chiptx="#475569", gold="#8A6A35", win="#B03A2E",
                  bar="#E2E8F0", card="#FFFFFF", boxcard="#FFFFFF", halo=None),
    # 变体 2：冷灰白底 + 冷蓝强调，和暖象牙底错开，避免一周 21 条同一套配色
    "light2": dict(bg="#EDF1F6", ink="#101828", sub="#55606E", line="#DCE3EC",
                   chip="#E7EDF4", chiptx="#3F5568", gold="#2F6F8F", win="#C0392B",
                   bar="#D9E2EC", card="#FFFFFF", boxcard="#FFFFFF", halo=None),
}
# 深色科技风五套配色（两车 A/C/G 按序号轮换；三车 E 暂不启用深色）
DEEP_THEMES = [
    dict(top=(13, 42, 85), mid=(8, 26, 54), bot=(5, 18, 38), beam=(46, 102, 168),
         gold=(245, 197, 66), panel=(18, 44, 82, 178), win=(62, 213, 152),
         label=(191, 208, 230), sub=(150, 175, 205)),
    dict(top=(30, 22, 56), mid=(17, 12, 33), bot=(11, 8, 25), beam=(104, 78, 150),
         gold=(201, 167, 240), panel=(42, 32, 72, 178), win=(110, 231, 216),
         label=(210, 196, 235), sub=(168, 152, 200)),
    dict(top=(14, 46, 42), mid=(9, 30, 27), bot=(6, 23, 20), beam=(52, 116, 104),
         gold=(232, 201, 122), panel=(21, 58, 52, 178), win=(123, 224, 163),
         label=(196, 224, 210), sub=(150, 190, 176)),
    dict(top=(51, 20, 24), mid=(30, 12, 14), bot=(22, 7, 9), beam=(150, 66, 66),
         gold=(242, 166, 90), panel=(62, 30, 34, 178), win=(255, 122, 107),
         label=(235, 196, 190), sub=(200, 150, 148)),
    dict(top=(26, 21, 16), mid=(16, 13, 10), bot=(10, 8, 5), beam=(120, 96, 56),
         gold=(240, 200, 96), panel=(42, 33, 21, 178), win=(255, 226, 150),
         label=(228, 214, 180), sub=(190, 172, 138)),
]

THEME = "dark"

BG = (255, 255, 255)
INK = (17, 24, 39)
SUB = (148, 163, 184)
LINE = (235, 238, 242)
CHIP = (244, 246, 248)
CHIPTX = (100, 116, 139)
GOLD = (155, 122, 74)
WIN = (176, 58, 46)
ADV_RED = (232, 84, 72)   # 深色卡里占优项统一标红 + 对号
BAR = (226, 232, 240)
CARD = (249, 250, 252)
BOXCARD = (250, 251, 252)
HALO = None


def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def set_theme(name):
    global THEME, BG, INK, SUB, LINE, CHIP, CHIPTX, GOLD, WIN, BAR, CARD, BOXCARD, HALO
    th = THEMES[name]
    THEME = name
    BG, INK, SUB, LINE = _rgb(th["bg"]), _rgb(th["ink"]), _rgb(th["sub"]), _rgb(th["line"])
    CHIP, CHIPTX = _rgb(th["chip"]), _rgb(th["chiptx"])
    GOLD, WIN, BAR = _rgb(th["gold"]), _rgb(th["win"]), _rgb(th["bar"])
    CARD, BOXCARD = _rgb(th["card"]), _rgb(th["boxcard"])
    HALO = th["halo"]

FB = r"C:\Windows\Fonts\msyhbd.ttc"
FR = r"C:\Windows\Fonts\msyh.ttc"

rows = []
by_car = {}


def font(size, bold=True):
    try:
        return ImageFont.truetype(FB if bold else FR, size)
    except Exception:
        return ImageFont.load_default()


def load():
    global rows, by_car
    rows = list(csv.DictReader(open(MASTER, encoding="utf-8-sig", newline="")))
    for r in rows:
        by_car.setdefault(r["car"], []).append(r)


def trims(car):
    return by_car.get(car, [])


def pick(car, year=None, key=None):
    """按年款/档位关键字取一条；找不到取第一条"""
    rs = trims(car)
    if year:
        rs = [r for r in rs if r.get("year") == year] or rs
    if key:
        hit = [r for r in rs if key in (r.get("trim") or "")]
        if hit:
            return hit[0]
    return rs[0] if rs else None


def price(r):
    return "%s" % (r.get("price") or "").replace("万", "万")


def num(v):
    """从任意字段值里抽一个可比较的数：'14.6英寸'→14.6, '162-628'→628, '5年/15万km'→5"""
    if v is None:
        return None
    s = str(v).strip()
    if not s or s in ("-", "—", "无"):
        return None
    s = s.split("/")[0]
    s = s.split("-")[-1]
    s = re.sub(r"[^\d.]", "", s)
    try:
        return float(s)
    except Exception:
        return None


def dims_str(r):
    v = r.get("长*宽*高(mm)") or ""
    if not v:
        return ""
    return v.replace("*", "×").replace(" ", "")


def hp(r):
    # 列序必须与排期侧 _hp 完全一致（铁律：文案占优结论与卡片标红同源同列）
    return (num(r.get("最大马力(Ps)")) or num(r.get("系统综合马力(Ps)"))
            or num(r.get("电动机总马力(Ps)")))


def power_str(r):
    disp = (r.get("排量(L)") or "").strip()
    air = (r.get("进气形式") or "").strip()
    # 纯电车「最大马力(Ps)」常是 "-"，要按电动机马力回退，否则图上出现「纯电 · -马力」
    h = ""
    for k in ("最大马力(Ps)", "系统综合马力(Ps)", "电动机总马力(Ps)", "电动机(Ps)"):
        v = str(r.get(k) or "").strip()
        if v and v != "-":
            h = v
            break
    parts = []
    if disp and disp not in ("", "-"):
        if disp.endswith("T") or disp.endswith("L"):
            parts.append(disp)                                  # 数据本身已带后缀，原样用
        else:
            # 后缀必须看进气形式：涡轮/机械增压才是 T，自然吸气是 L
            mark = "T" if ("涡轮" in air or "机械" in air) else "L"
            parts.append(disp + mark)
    else:
        # 没有排量 = 纯电/电驱，前缀按能源类型写，别只剩一个「503马力」
        energy = (r.get("能源类型") or "").strip()
        if energy:
            parts.append("纯电" if "纯电" in energy else energy)
    if h:
        parts.append(h + "马力")
    return " · ".join(parts)


def fuel(r):
    v = r.get("WLTC综合油耗(L/100km)") or r.get("NEDC综合油耗(L/100km)") or ""
    try:
        return "%.1fL/100km" % float(v)
    except Exception:
        return ""


def boot(r):
    v = (r.get("后备厢容积(L)") or "").strip()
    if not v or v == "-":
        return ""
    v = v.replace("-", "–")
    return v if v.endswith("L") else v + "L"


def screen(r):
    v = r.get("中控屏幕尺寸") or ""
    return v


def _cell(r, *keys):
    """按序取第一个有效值；「-」「暂无」「—」都算空，不能直接 or"""
    for k in keys:
        v = (r.get(k) or "").strip()
        if v and v not in ("-", "—", "暂无", "未公布"):
            return v
    return ""


def ev_range(r):
    v = _cell(r, "CLTC纯电续航里程(km)", "WLTC纯电续航里程(km)", "CLTC综合续航(km)")
    return v + "km" if v else ""


def is_bev(r):
    """真纯电：能源类型含「纯电」且不含插混/增程（插混也有纯电续航，不能混判）"""
    e = (r.get("能源类型") or "")
    return ("纯电" in e) and ("插" not in e) and ("增程" not in e)


def range_str(r):
    """续航/油耗统一带口径标签，避免同一列混三种单位，观众没法比"""
    if is_bev(r):
        tot = _cell(r, "CLTC综合续航(km)", "CLTC纯电续航里程(km)")
        if tot:
            return "CLTC " + tot + "km"
    ev = _cell(r, "CLTC纯电续航里程(km)", "WLTC纯电续航里程(km)")
    if ev:
        return "纯电 " + ev + "km"
    return ("WLTC " + fuel(r)) if fuel(r) else ""


def energy_cmp(r):
    """对比行的能耗统一口径：插混/增程用亏电油耗（与油车同为 L/100km），纯电才用续航
    否则「纯电 281km」和「WLTC 5.9L」并排，观众根本没法比"""
    if is_bev(r):
        return range_str(r)
    et = _cell(r, "能源类型")
    if "插" in et or "增程" in et:
        ev = _cell(r, "CLTC纯电续航里程(km)", "WLTC纯电续航里程(km)")
        cd = _cell(r, "最低荷电状态油耗(L/100km)WLTC",
                   "最低荷电状态油耗(L/100km)CLTC",
                   "最低荷电状态油耗(L/100km)NEDC")
        parts = []
        if ev:
            parts.append("纯电" + ev + "km")
        if cd:
            parts.append("亏电" + cd.replace("L/100km", "").replace("/100km", "") + "L")
        if parts:
            return "·".join(parts)
    f = fuel(r)
    return ("WLTC " + f) if f else range_str(r)


def susp_str(r):
    """前/后悬架：去掉「式/独立悬架」这类冗余，只留结构名，两车并排才放得下"""
    def one(key):
        v = _cell(r, key)
        if not v:
            return ""
        for x in ("式非独立悬架", "式独立悬架", "非独立悬架", "独立悬架", "悬架"):
            v = v.replace(x, "")
        return v.replace("式", "").strip()
    a, b = one("前悬架类型"), one("后悬架类型")
    if not a and not b:
        return ""
    return "%s / %s" % (a or "—", b or "—")


def drive_str(r):
    """驱动方式：把「前置前驱」压成观众一眼懂的词"""
    v = _cell(r, "驱动方式")
    if not v:
        return ""
    for k, s in (("前置前驱", "前驱"), ("前置四驱", "四驱"), ("前置后驱", "后驱"),
                 ("中置后驱", "后驱"), ("后置后驱", "后驱"), ("后置四驱", "四驱"),
                 ("双电机四驱", "双电机四驱")):
        v = v.replace(k, s)
    return v


def mass_str(r):
    """整备质量：99.6% 的车都有，是同级比「谁扎实」的硬指标"""
    v = _cell(r, "整备质量(kg)")
    return (v + "kg") if v else ""


def seat_mat(r):
    v = _cell(r, "座椅材质")
    return v.replace("皮/织物混搭", "皮织混搭") if v else ""


def warranty(r):
    v = r.get("整车质保") or ""
    v = v.replace("或", "/").replace("万公里", "万km").replace("公里", "km")
    for cn, n in (("四", "4"), ("三", "3"), ("五", "5"), ("六", "6")):
        v = v.replace(cn + "年", n + "年")
    return v


# ---------- 通用绘制 ----------
def fit(d, s, maxw, size, bold=True, floor=12):
    while size > floor:
        ft = font(size, bold)
        bb = d.textbbox((0, 0), s, font=ft)
        if bb[2] - bb[0] <= maxw:
            return ft
        size -= 1
    return font(floor, bold)


def check_mark(d, cx, cy, color, size=11, width=4):
    """手绘对号折线，绕开中文字体缺 ✓ 字形导致的方框问题。
    cx, cy 为对号中心点。"""
    d.line([(cx - size, cy - 1), (cx - size * 0.2, cy + size * 0.8),
            (cx + size, cy - size * 0.9)],
           fill=color, width=width, joint="curve")


def ctext(d, cx, y, s, ft, fill):
    bb = d.textbbox((0, 0), s, font=ft)
    d.text((cx - (bb[2] - bb[0]) / 2 - bb[0], y), s, font=ft, fill=fill)


def rtext(d, rx, y, s, ft, fill):
    bb = d.textbbox((0, 0), s, font=ft)
    d.text((rx - (bb[2] - bb[0]) - bb[0], y), s, font=ft, fill=fill)


def ctext2(d, cx, y, s, maxw, size, fill=None):
    """配置名按需拆两行，避免三车同框时互相压字"""
    ft = font(size, False)
    bb = d.textbbox((0, 0), s, font=ft)
    if bb[2] - bb[0] <= maxw:
        ctext(d, cx, y, s, ft, fill or SUB)
        return y + 24
    words = s.split(" ")
    half = max(1, len(words) // 2)
    ctext(d, cx, y, " ".join(words[:half]), font(size - 1, False), fill or SUB)
    ctext(d, cx, y + 20, " ".join(words[half:]), font(size - 1, False), fill or SUB)
    return y + 44


SPLITS = {
    # 左（A 车）/ 右（B 车）/ 中线   —— 深色主题
    "1": ("#0B0F14", "#141009", "#22262E"),
    "2": ("#0A1422", "#1A0C09", "#242832"),
    "3": ("#08182B", "#25070A", "#2A3040"),
}
SPLITS_LIGHT = {
    # 浅色主题：冷白 vs 暖白，靠色温差分开两边
    "1": ("#FAFBFD", "#FDF9F2", "#EDEFF2"),
    "2": ("#F1F5FA", "#FBF2E6", "#DFE3E8"),
    "3": ("#E9F0F8", "#FAEDDC", "#D5DAE0"),
}
SPLIT = None

# 车图区两块浅色面板（试验用，默认关闭）
PANEL_FILL = None


def round_panel(d, y0, y1, fill):
    c = _rgb(fill)
    d.rounded_rectangle((24, y0, 516, y1), radius=26, fill=c)
    d.rounded_rectangle((564, y0, 1056, y1), radius=26, fill=c)


def new_canvas():
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    if SPLIT:
        lc, rc, lk = (_rgb(c) for c in SPLIT)
        d.rectangle((0, 0, W // 2, H), fill=lc)
        d.rectangle((W // 2, 0, W, H), fill=rc)
        # 顶部压回统一底色，否则标题跨中线会被劈成两种色
        grad = Image.new("L", (1, 250))
        for yy in range(250):
            grad.putpixel((0, yy), int(126 * (1 - yy / 250)))
        grad = grad.resize((W, 250), Image.BILINEAR)
        im.paste(Image.new("RGB", (W, 250), BG), (0, 0), grad)
        d.line([(W // 2, 250), (W // 2, H)], fill=lk, width=2)
    return im, d


def head(d, kicker, title, sub, y0=SAFE_TOP):
    if kicker:
        ctext(d, W / 2, y0, kicker, font(24, False), SUB)
        ty = y0 + 42
    else:
        ty = y0 + 6
    ctext(d, W / 2, ty, title, fit(d, title, 950, 50), INK)
    ctext(d, W / 2, ty + 74, sub, fit(d, sub, 940, 28, bold=False), SUB)
    return ty + 134


def cars(im, a, b, top=280, size=470, gap=300, bottom=None):
    # 先垫两块浅色面板，车图再贴上去，形成"两车各坐一张卡"的块面
    if PANEL_FILL and bottom:
        round_panel(ImageDraw.Draw(im), top - 2, bottom, PANEL_FILL)
    for item, cx in ((a, 270), (b, 810)):
        p = os.path.join(IMGS, item.get("file") or "")
        if not os.path.exists(p):
            continue
        car = Image.open(p).convert("RGBA")
        car.thumbnail((size, 300), Image.LANCZOS)
        x = int(cx - car.width / 2)
        y = int(top + (300 - car.height) / 2)
        if HALO:
            # 深色底：深灰车身会糊进背景，先垫一圈压到 60% 的外发光
            ring = car.getchannel("A").filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(10))
            ring = ring.point(lambda v: int(v * 0.6))
            layer = Image.new("RGBA", car.size, HALO + (255,))
            im.paste(layer, (x, y), ring)
        im.paste(car, (x, y), car)


def name_block(d, a, b, y, badges=None):
    ctext(d, 270, y, a["name"], fit(d, a["name"], 490, 33), INK)
    ctext(d, 810, y, b["name"], fit(d, b["name"], 490, 33), INK)
    ctext(d, 270, y + 44, a["cfg"], fit(d, a["cfg"], 436, 18, bold=False), SUB)
    ctext(d, 810, y + 44, b["cfg"], fit(d, b["cfg"], 436, 18, bold=False), SUB)

    if badges:
        for txt, cx in ((badges[0], 270), (badges[1], 810)):
            ft = fit(d, txt, 300, 19, bold=False)
            bb = d.textbbox((0, 0), txt, font=ft)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            d.rounded_rectangle((cx - tw / 2 - 14, y + 74, cx + tw / 2 + 14, y + 108),
                                radius=17, fill=CHIP)
            d.text((cx - tw / 2 - bb[0], y + 80), txt, font=ft, fill=CHIPTX)
        y += 46

    ctext(d, 270, y + 66, a["price"], font(33), GOLD)
    ctext(d, 810, y + 66, b["price"], font(33), GOLD)
    return y + 112


def table(d, items, y, rh=None, chip_w=168, legend=True):
    """items: [(label, va, vb, win)]  win: -1 a胜 / 1 b胜 / 0 平"""
    if legend:
        ctext(d, W / 2, y + 10, "红色加粗 = 该项占优", font(19, False), SUB)
        y += 48

    n = max(len(items), 1)
    if rh is None:
        # 给 verdict + 互动条留 150px，剩余高度均分，夹在 80~112 之间
        rh = int(min(112, max(80, (SAFE_BOT - 150 - y) / n)))

    for label, va, vb, win in items:
        vy = y + (rh - 40) / 2
        fa = fit(d, va, 298, 30, bold=True)
        rtext(d, 428, vy, va, fa, WIN if win < 0 else INK)
        if win < 0:
            bb = d.textbbox((0, 0), va, font=fa)
            check_mark(d, 428 - (bb[2] - bb[0]) - 20, vy + 16, WIN)
        fb = fit(d, vb, 304, 30, bold=True)
        d.text((652, vy - 2), vb, font=fb, fill=WIN if win > 0 else INK)
        if win > 0:
            bb = d.textbbox((0, 0), vb, font=fb)
            check_mark(d, 652 + (bb[2] - bb[0]) + 20, vy + 16, WIN)

        cx = 540
        cy = y + (rh - 46) / 2
        d.rounded_rectangle((cx - chip_w / 2, cy, cx + chip_w / 2, cy + 46),
                            radius=23, fill=CHIP)
        lf = fit(d, label, chip_w - 16, 21, bold=True)
        bb = d.textbbox((0, 0), label, font=lf)
        d.text((cx - (bb[2] - bb[0]) / 2 - bb[0],
                cy + (46 - (bb[3] - bb[1])) / 2 - bb[1]), label, font=lf, fill=CHIPTX)

        y += rh
        d.line([(120, y - 16), (960, y - 16)], fill=LINE, width=1)
    return y


def verdict(d, y, left, right, wa, wb, tie):
    txt = "%s 胜 %d · %s 胜 %d · 持平 %d" % (left, wa, right, wb, tie)
    ctext(d, W / 2, y + 6, txt, fit(d, txt, 800, 25), INK)
    return y + 44


# ---------- 新版式 V2：双栏 VS（车名色条可轮换）----------
# 色条配色组：(左车条, 右车条)。一周内按条目序号轮换，避免所有车名条同一对颜色
BAR_SETS = [
    ((47, 107, 99), (154, 107, 63)),    # 墨青 / 暖赭（定稿原配）
    ((38, 78, 120), (150, 70, 58)),     # 深蓝 / 砖红
    ((58, 102, 74), (160, 100, 50)),    # 黛绿 / 橙棕
]
LEFTBAR, RIGHTBAR = BAR_SETS[0]


def set_bars(i):
    """按序号选一组左右车名色条"""
    global LEFTBAR, RIGHTBAR
    LEFTBAR, RIGHTBAR = BAR_SETS[i % len(BAR_SETS)]

_V2_PANEL_TOP, _V2_PANEL_BOT = 296, 566
_V2_ROW_TOP, _V2_ROW_BOT = 624, 1470


def draw_pair_v2(im, d, a, b, items, wa, wb, tie, title, sub):
    """双栏 VS 对比卡绘制层。返回胜场统计后的 y 坐标，供口径注释接续。

    items: [(label, va, vb, win)]，win: -1 a 胜 / 1 b 胜 / 0 平。
    数据取数、缺值过滤、胜负重算由调用方完成，本函数只负责排版上色。
    """
    # 标题 + 副标题
    ctext(d, W / 2, 76, title, fit(d, title, 950, 46), INK)
    if sub:
        ctext(d, W / 2, 142, sub, fit(d, sub, 900, 24, bold=False), SUB)

    # 左右车名色条
    bar_y, bar_h = 208, 58
    for item, cx, col in ((a, 270, LEFTBAR), (b, 810, RIGHTBAR)):
        ft = fit(d, item["name"], 380, 30)
        bb = d.textbbox((0, 0), item["name"], font=ft)
        tw = bb[2] - bb[0]
        d.rounded_rectangle((cx - tw / 2 - 26, bar_y, cx + tw / 2 + 26, bar_y + bar_h),
                            radius=29, fill=col)
        d.text((cx - tw / 2 - bb[0], bar_y + (bar_h - (bb[3] - bb[1])) / 2 - bb[1]),
               item["name"], font=ft, fill=(255, 255, 255))

    # 车图白面板
    d.rounded_rectangle((24, _V2_PANEL_TOP, 516, _V2_PANEL_BOT), radius=26, fill=CARD)
    d.rounded_rectangle((564, _V2_PANEL_TOP, 1056, _V2_PANEL_BOT), radius=26, fill=CARD)
    for item, cx in ((a, 270), (b, 810)):
        p = os.path.join(IMGS, item.get("file") or "")
        if os.path.exists(p):
            car = Image.open(p).convert("RGBA")
            car.thumbnail((400, 220), Image.LANCZOS)
            x = int(cx - car.width / 2)
            y = int(_V2_PANEL_TOP + 18 + (220 - car.height) / 2)
            im.paste(car, (x, y), car)
        ctext(d, cx, _V2_PANEL_BOT - 58, item["cfg"],
              fit(d, item["cfg"], 430, 18, bold=False), SUB)
        ctext(d, cx, _V2_PANEL_BOT - 32, item["price"], font(30), GOLD)

    # 中部 VS 圆标
    vx, vy, vr = 540, 396, 46
    d.ellipse((vx - vr, vy - vr, vx + vr, vy + vr), fill=BG, outline=LINE, width=2)
    ctext(d, vx, vy - 26, "VS", font(34), GOLD)

    # 三列参数表
    y = _V2_ROW_TOP
    n = max(len(items), 1)
    rh = int((_V2_ROW_BOT - y) / n)          # 行高按条数铺满，避免下半截空一大块
    for label, va, vb, win in items:
        vy = y + (rh - 40) / 2
        fa = fit(d, va, 298, 29, bold=True)
        rtext(d, 428, vy, va, fa, WIN if win < 0 else INK)
        if win < 0:
            bb = d.textbbox((0, 0), va, font=fa)
            check_mark(d, 428 - (bb[2] - bb[0]) - 20, vy + 16, WIN)
        fb = fit(d, vb, 304, 29, bold=True)
        d.text((652, vy - 2), vb, font=fb, fill=WIN if win > 0 else INK)
        if win > 0:
            bb = d.textbbox((0, 0), vb, font=fb)
            check_mark(d, 652 + (bb[2] - bb[0]) + 20, vy + 16, WIN)

        cx = 540
        cy = y + (rh - 46) / 2
        d.rounded_rectangle((cx - 88, cy, cx + 88, cy + 46), radius=23, fill=CHIP)
        lf = fit(d, label, 160, 21)
        bb = d.textbbox((0, 0), label, font=lf)
        d.text((cx - (bb[2] - bb[0]) / 2 - bb[0],
                cy + (46 - (bb[3] - bb[1])) / 2 - bb[1]), label, font=lf, fill=CHIPTX)

        y += rh
        d.line([(120, y - 16), (960, y - 16)], fill=LINE, width=1)

    # 胜场统计
    verdict(d, 1480, a["name"], b["name"], wa, wb, tie)
    return 1524



def make_deep_bg(t):
    """深色科技风背景：三段纵向渐变 + 斜向光束 + 顶部光晕。"""
    im = Image.new("RGB", (W, H), t["bot"])
    d = ImageDraw.Draw(im)
    for y in range(H):
        k = y / H
        if k < 0.5:
            p = k / 0.5
            c = tuple(int(t["top"][i] + (t["mid"][i] - t["top"][i]) * p) for i in range(3))
        else:
            p = (k - 0.5) / 0.5
            c = tuple(int(t["mid"][i] + (t["bot"][i] - t["mid"][i]) * p) for i in range(3))
        d.line([(0, y), (W, y)], fill=c)
    beam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(beam)
    for x0 in (-200, 180, 520, 860):
        bd.polygon([(x0, 0), (x0 + 130, 0), (x0 - 260, H), (x0 - 390, H)],
                   fill=t["beam"] + (26,))
    im = Image.alpha_composite(im.convert("RGBA"), beam).convert("RGB")
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((W / 2 - 420, -260, W / 2 + 420, 360),
                                 fill=t["beam"] + (40,))
    glow = glow.filter(ImageFilter.GaussianBlur(60))
    return Image.alpha_composite(im.convert("RGBA"), glow).convert("RGB")


def draw_pair_deep(im, d, a, b, items, wa, wb, tie, title, sub, theme):
    """深色科技风双栏对比卡绘制层（与 draw_pair_v2 平级，只换画面排版）。

    数据取数、缺值过滤、胜负重算由调用方完成；本函数只负责深色版式上色。
    theme: DEEP_THEMES 中的一套配色。
    """
    INK = (255, 255, 255)
    # 标题 + 副标题
    ctext(d, W / 2, 108, title, fit(d, title, 950, 48), INK)
    if sub:
        ctext(d, W / 2, 182, sub, fit(d, sub, 900, 24, bold=False), theme["sub"])

    # 车名 + 下划线
    ctext(d, 270, 250, a["name"], fit(d, a["name"], 420, 36), theme["gold"])
    ctext(d, 810, 250, b["name"], fit(d, b["name"], 420, 36), theme["gold"])
    d.line([(96, 312), (444, 312)], fill=theme["beam"] + (255,), width=4)
    d.line([(636, 312), (984, 312)], fill=theme["beam"] + (255,), width=4)

    # 中部描边 VS
    vs = font(52)
    bb = d.textbbox((0, 0), "VS", font=vs)
    vw, vh = bb[2] - bb[0], bb[3] - bb[1]
    d.text((W / 2 - vw / 2 - bb[0], 268 - vh / 2 - bb[1]), "VS", font=vs,
           fill=INK, stroke_width=2, stroke_fill=theme["beam"])

    # 悬浮车图
    for item, cx in ((a, 270), (b, 810)):
        p = os.path.join(IMGS, item.get("file") or "")
        if os.path.exists(p):
            car = Image.open(p).convert("RGBA")
            car.thumbnail((430, 250), Image.LANCZOS)
            im.paste(car, (int(cx - car.width / 2), 360 + (250 - car.height) // 2), car)
        ctext(d, cx, 330, item["cfg"], fit(d, item["cfg"], 430, 20, bold=False), theme["sub"])
        ctext(d, cx, 628, item["price"], font(26), theme["gold"])

    # 半透明参数面板
    panel_top, panel_bot = 700, 1490
    d.rounded_rectangle((24, panel_top, 516, panel_bot), radius=26, fill=theme["panel"])
    d.rounded_rectangle((564, panel_top, 1056, panel_bot), radius=26, fill=theme["panel"])

    n = len(items)
    rh = int((panel_bot - panel_top - 40) / max(n, 1))
    y = panel_top + 20
    for label, va, vb, win in items:
        vy = y + (rh - 40) / 2
        fa = fit(d, va, 300, 27, True)
        rtext(d, 428, vy, va, fa, ADV_RED if win < 0 else INK)
        if win < 0:
            bb = d.textbbox((0, 0), va, font=fa)
            check_mark(d, 428 - (bb[2] - bb[0]) - 20, vy + 15, ADV_RED)
        fb = fit(d, vb, 300, 27, True)
        d.text((652, vy - 2), vb, font=fb, fill=ADV_RED if win > 0 else INK)
        if win > 0:
            bb = d.textbbox((0, 0), vb, font=fb)
            check_mark(d, 652 + (bb[2] - bb[0]) + 20, vy + 15, ADV_RED)
        lf = fit(d, label, 170, 21, True)
        lb = d.textbbox((0, 0), label, font=lf)
        lw = lb[2] - lb[0]
        d.rounded_rectangle((W / 2 - lw / 2 - 16, vy - 2, W / 2 + lw / 2 + 16, vy + 44),
                            radius=22, fill=(10, 30, 58, 220), outline=theme["beam"], width=1)
        d.text((W / 2 - lw / 2 - lb[0], vy + (44 - (lb[3] - lb[1])) / 2 - lb[1]),
               label, font=lf, fill=theme["label"])
        y += rh
        if y < panel_bot:
            d.line([(120, y - 14), (960, y - 14)], fill=theme["beam"], width=1)

    ctext(d, W / 2, 1530, "%s胜 %d · %s胜 %d · 持平 %d" % (
        a["name"], wa, b["name"], wb, tie), font(26), INK)
    ctext(d, W / 2, 1600, "评论区说说你选哪台", font(26, False), theme["sub"])
    return 1524


def boot_note(d, y):
    """后备厢两侧口径不同时必须讲清楚，否则会被当成直接比大小"""
    t = "后备厢为各车官方公布口径，扩展容积与常规容积不可直接比大小"
    ctext(d, W / 2, y, t, fit(d, t, 920, 17, bold=False), SUB)


def cta(d, y, txt):
    """互动引导：做成带底的胶囊条，比裸文字更容易被看见（也避开底部遮挡）"""
    ft = fit(d, txt, 780, 25, bold=False)
    bb = d.textbbox((0, 0), txt, font=ft)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    x0 = W / 2 - tw / 2
    d.rounded_rectangle((x0 - 44, y, x0 + tw + 44, y + 68), radius=34, fill=CHIP)
    d.text((x0, y + (68 - th) / 2 - bb[1]), txt, font=ft, fill=GOLD)


def load_car(car, year=None, key=None):
    r = pick(car, year, key)
    if not r:
        raise SystemExit("找不到车型：" + car)
    return {
        "name": car,
        "cfg": "%s %s" % (r.get("year", ""), r.get("trim", "")),
        "price": price(r),
        "file": r.get("file"),
        "raw": r,
    }


def cmpv(a, b, mode):
    if mode is None or a is None or b is None:
        return 0
    if abs(a - b) < 1e-9:
        return 0
    if mode == "max":
        return -1 if a > b else 1
    return -1 if a < b else 1


def build_items(ra, rb, spec):
    """spec: [(label, fn_value, fn_score, mode)]"""
    out, wa, wb, tie = [], 0, 0, 0
    for label, fn, score, mode in spec:
        va, vb = fn(ra), fn(rb)
        if not va or not vb:
            continue
        sa, sb = (score(ra), score(rb)) if score else (None, None)
        w = cmpv(sa, sb, mode)
        if w < 0:
            wa += 1
        elif w > 0:
            wb += 1
        else:
            tie += 1
        out.append((label, va, vb, w))
    return out, wa, wb, tie


# ---------- 方式 A：同价对位 ----------
def cta_mid(d, y0=318, txt="买大的还是买强的", box_h=258):
    """竖排胶囊，塞在两台车图正中间的空档（x 504~576）"""
    if THEME != "dark":
        bg, fg = "#F2EEE4", "#8A6A35"
    else:
        bg, fg = CHIP, GOLD
    x0, x1 = 504, 576
    y1 = y0 + box_h
    d.rounded_rectangle((x0, y0, x1, y1), radius=34, fill=_rgb(bg))
    f = font(22, True)
    step = box_h // (len(txt) + 1)
    for i, ch in enumerate(txt):
        cy = y0 + step * (i + 1)
        bb = d.textbbox((0, 0), ch, font=f)
        d.text((540 - (bb[2] - bb[0]) / 2, cy - (bb[3] - bb[1]) / 2 - 1), ch, font=f, fill=_rgb(fg))


def cta_top(d, y, txt="同样的钱 你买大的还是买强的", h=62):
    """横排胶囊，放在标题下方、车图上方，跨中线"""
    if THEME != "dark":
        bg, fg = "#F2EEE4", "#8A6A35"
    else:
        bg, fg = CHIP, GOLD
    f = fit(d, txt, 900, 30, bold=True)
    bb = d.textbbox((0, 0), txt, font=f)
    tw = bb[2] - bb[0]
    x0 = 540 - tw / 2 - 36
    x1 = 540 + tw / 2 + 36
    d.rounded_rectangle((x0, y, x1, y + h), radius=h // 2, fill=_rgb(bg))
    d.text((540, y + h / 2), txt, font=f, fill=_rgb(fg), anchor="mm")


def mode_A():
    a = load_car("吉利豪越L", "2026款", "美满 6座")
    b = load_car("奇瑞瑞虎8PRO", "2026款", "虎款 鲲鹏1.6T 自动尊贵型")
    spec = [
        ("车身尺寸", dims_str, lambda r: num((r.get("长*宽*高(mm)") or "").split("*")[0]), "max"),
        ("轴距", lambda r: (r.get("轴距(mm)") or "") + "mm", lambda r: num(r.get("轴距(mm)")), "max"),
        ("座位", lambda r: (r.get("座位数(个)") or "") + "座", lambda r: num(r.get("座位数(个)")), "max"),
        ("动力", power_str, hp, "max"),
        ("油耗", fuel, lambda r: num(r.get("WLTC综合油耗(L/100km)")), "min"),
        ("后备厢", boot, None, None),
        ("中控屏", screen, lambda r: num(r.get("中控屏幕尺寸")), "max"),
        ("质保", warranty, lambda r: num(warranty(r)), "max"),
    ]
    items, wa, wb, tie = build_items(a["raw"], b["raw"], spec)
    im, d = new_canvas()
    y = head(d, "", "同价 11.99 万，差在哪一项？", "两个都是 11.99 万，一台 6 座中型、一台 5 座大空间")
    cta_top(d, y + 12)
    if PANEL_FILL:
        round_panel(d, y + 86, y + 534, PANEL_FILL)
    cars(im, a, b, top=y + 88, bottom=y + 534)
    y2 = name_block(d, a, b, y + 402)
    y2 = table(d, items, y2)
    y2 = verdict(d, y2, a["name"], b["name"], wa, wb, tie)
    boot_note(d, y2)
    ctext(d, W / 2, 1586, "评论区说说你的选择", font(26, False), SUB)
    im.save(os.path.join(OUT, "对比方式A_同价对位_豪越L_vs_瑞虎8PRO.png"))
    return "A", len(items), wa, wb, tie


# ---------- 方式 B：同级销量冠亚 ----------
def mode_B():
    a = load_car("吉利星越L", "2026款", "长风越山版")
    b = load_car("吉利博越L", "2027款", "2.0TD DCT 热爱")
    spec = [
        ("车身尺寸", dims_str, lambda r: num((r.get("长*宽*高(mm)") or "").split("*")[0]), "max"),
        ("轴距", lambda r: (r.get("轴距(mm)") or "") + "mm", lambda r: num(r.get("轴距(mm)")), "max"),
        ("动力", power_str, hp, "max"),
        ("油耗", fuel, lambda r: num(r.get("WLTC综合油耗(L/100km)")), "min"),
        ("中控屏", screen, lambda r: num(r.get("中控屏幕尺寸")), "max"),
        ("后备厢", boot, lambda r: num(r.get("后备厢容积(L)")), "max"),
        ("质保", warranty, lambda r: num(warranty(r)), "max"),
    ]
    items, wa, wb, tie = build_items(a["raw"], b["raw"], spec)
    im, d = new_canvas()
    y = head(d, "", "同级卖最好的两台 都在吉利家", "紧凑型 SUV 销量榜：星越L 第 1、博越L 第 2，差 3348 台")
    cta_top(d, y + 12, "同门内战 多花一万买星越L值吗")
    cars(im, a, b, top=y + 88, bottom=y + 534)
    y2 = name_block(d, a, b, y + 402)
    y2 = table(d, items, y2)
    y2 = verdict(d, y2, a["name"], b["name"], wa, wb, tie)
    ctext(d, W / 2, 1586, "评论区说说你选哪台", font(26, False), SUB)
    im.save(os.path.join(OUT, "对比方式B_同级销量冠亚_星越L_vs_博越L.png"))
    return "B", len(items), wa, wb, tie


# ---------- 方式 C：越级挑战 ----------
def mode_C():
    a = load_car("奇瑞风云T7", "2026款", "600km 悦享版")
    b = load_car("吉利豪越L", "2026款", "欢乐 5座")
    spec = [
        ("级别", lambda r: r.get("级别") or "", None, None),
        ("车身尺寸", dims_str, lambda r: num((r.get("长*宽*高(mm)") or "").split("*")[0]), "max"),
        ("轴距", lambda r: (r.get("轴距(mm)") or "") + "mm", lambda r: num(r.get("轴距(mm)")), "max"),
        ("纯电续航", ev_range, lambda r: num(r.get("CLTC纯电续航里程(km)")), "max"),
        ("后备厢", boot, None, None),
        ("中控屏", screen, lambda r: num(r.get("中控屏幕尺寸")), "max"),
    ]
    items, wa, wb, tie = build_items(a["raw"], b["raw"], spec)
    # 级别：紧凑型 vs 中型，后者高一级，手工标胜负（build_items 无法比大小）
    for i, (label, va, vb, win) in enumerate(items):
        if label == "级别":
            if "紧凑" in va and "中型" in vb:
                items[i] = (label, va, vb, 1)
                wb += 1
                tie = max(0, tie - 1)
            elif "中型" in va and "紧凑" in vb:
                items[i] = (label, va, vb, -1)
                wa += 1
                tie = max(0, tie - 1)
            break
    # 纯电侧独有的续航，build_items 会因两侧不同口径过滤掉，这里手工补一行
    ev = ev_range(a["raw"])
    if ev:
        items.insert(2, ("纯电续航", ev, "燃油车", -1))
        wa += 1
    im, d = new_canvas()
    y = head(d, "", "差 2000 块 一台纯电紧凑 一台燃油中型",
             "9.79 万 vs 9.99 万，级别不同但价格几乎一样")
    cta_top(d, y + 12, "同样的钱 你要续航还是要大一圈")
    cars(im, a, b, top=y + 88, bottom=y + 534)
    y2 = name_block(d, a, b, y + 402)
    y2 = table(d, items, y2)
    y2 = verdict(d, y2, a["name"], b["name"], wa, wb, tie)
    boot_note(d, y2)

    ctext(d, W / 2, 1586, "同价位 你会为了大一级放弃纯电吗", font(26, False), SUB)
    im.save(os.path.join(OUT, "对比方式C_越级挑战_风云T7_vs_豪越L.png"))
    return "C", len(items), wa, wb, tie


# ---------- 方式 D：单项极限（榜单） ----------
def mode_D():
    band = []
    for car in by_car:
        best = None
        for r in by_car[car]:
            p = num(r.get("price"))
            b = num(r.get("后备厢容积(L)"))
            if p is None or b is None or p > 10.0:
                continue
            if best is None or b > best[0]:
                best = (b, r)
        if best:
            band.append((best[0], car, best[1]))
    band.sort(reverse=True)
    band = band[:5]

    im, d = new_canvas()
    yh = head(d, "", "10 万以内 谁的后备厢最能装",
              "这个价位所有车拉平，只比一个数字：最大行李厢容积")
    cta_top(d, yh + 12, "装得多就等于实用吗")
    y, maxv = yh + 88, band[0][0]
    for i, (v, car, r) in enumerate(band):
        d.text((106, y + 4), "%02d" % (i + 1), font=font(26, False),
               fill=GOLD if i == 0 else SUB)
        d.text((164, y - 6), car, font=fit(d, car, 400, 36, bold=(i == 0)), fill=INK)

        lvl = r.get("级别") or ""
        cfg = "%s · %s · %s" % (lvl, r.get("year", ""), price(r))
        d.text((164, y + 44), cfg, font=fit(d, cfg, 420, 19, bold=False), fill=SUB)

        tw = int((v / maxv) * 400)
        d.rounded_rectangle((470, y + 10, 470 + max(tw, 8), y + 40), radius=7,
                            fill=WIN if i == 0 else BAR)
        val_txt = "%dL" % v
        bb = d.textbbox((0, 0), val_txt, font=font(30, i == 0))
        d.text((990 - (bb[2] - bb[0]), y + 6), val_txt, font=font(30, i == 0),
               fill=WIN if i == 0 else INK)

        y += 210
        d.line([(100, y - 38), (960, y - 38)], fill=LINE, width=1)

    # 冠军差距框
    gap = band[0][0] - band[1][0]
    box_y = y + 16
    d.rounded_rectangle((100, box_y, 960, box_y + 132), radius=18, fill=CARD)
    ctext(d, W / 2, box_y + 24, "冠军领先第二名 %dL" % gap, font(30), WIN)
    ctext(d, W / 2, box_y + 74,
          "10 万以内，2360L 是把座椅全放倒后的极限，第二名只有 %dL" % band[1][0],
          fit(d, "10 万以内，2360L 是把座椅全放倒后的极限，第二名只有 %dL" % band[1][0],
              780, 20, bold=False), SUB)

    ctext(d, W / 2, box_y + 168, "口径：汽车之家指导价 10 万以内，取各车最大行李厢容积（含座椅放倒扩展）",
          fit(d, "口径：汽车之家指导价 10 万以内，取各车最大行李厢容积（含座椅放倒扩展）", 830, 17,
              bold=False), SUB)

    im.save(os.path.join(OUT, "对比方式D_单项极限_10万内后备厢.png"))
    return "D", len(band), -1, -1, 0


# ---------- 方式 E：三车同框 ----------
def mode_E():
    a = load_car("吉利博越L", "2027款", "1.5TD Pro DCT 扬帆")
    b = load_car("奇瑞瑞虎8PRO", "2026款", "虎款 鲲鹏1.6T 自动舒适型")
    c = load_car("哈弗H6", "2026款", "1.5T 两驱经典版")
    trio = [a, b, c]
    spec = [
        ("尺寸", dims_str, lambda r: num((r.get("长*宽*高(mm)") or "").split("*")[0]), "max"),
        ("轴距", lambda r: (r.get("轴距(mm)") or "") + "mm", lambda r: num(r.get("轴距(mm)")), "max"),
        ("动力", power_str, hp, "max"),
        ("油耗", fuel, lambda r: num(r.get("WLTC综合油耗(L/100km)")), "min"),
        ("中控屏", screen, lambda r: num(r.get("中控屏幕尺寸")), "max"),
    ]
    im, d = new_canvas()
    yh = head(d, "", "都是 9.99 万 三选一你买谁",
              "同价位三台热门 SUV：紧凑型 / 中型 / 老牌神车")
    cta_top(d, yh + 12, "三选一 你买哪台")

    xs = [350, 588, 836]
    if PANEL_FILL:
        # 三车挤在一起，不做三块独立面板，只垫一条通栏底带
        d.rounded_rectangle((24, 318, 1056, 660), radius=26, fill=_rgb(PANEL_FILL))
    for item, x in zip(trio, xs):
        p = os.path.join(IMGS, item.get("file") or "")
        if os.path.exists(p):
            car = Image.open(p).convert("RGBA")
            car.thumbnail((238, 182), Image.LANCZOS)
            im.paste(car, (int(x - car.width / 2), int(344 + (182 - car.height) / 2)), car)
        ctext(d, x, 534, item["name"], fit(d, item["name"], 236, 26), INK)
        ctext2(d, x, 574, item["cfg"], 238, 14)
        ctext(d, x, 622, item["price"], font(28), GOLD)

    d.line([(100, 672), (960, 672)], fill=LINE, width=2)
    ctext(d, W / 2, 686, "红色加粗 = 该项占优", font(19, False), SUB)

    y, rh = 730, 96
    for label, fn, score, mode in spec:
        vals = [fn(it["raw"]) for it in trio]
        scores = [score(it["raw"]) if score else None for it in trio]
        best = None
        if mode and all(s is not None for s in scores):
            uniq = {round(s, 2) for s in scores}
            if len(uniq) > 1:
                best = max(scores) if mode == "max" else min(scores)

        rtext(d, 228, y + 4, label, fit(d, label, 118, 19, bold=False), CHIPTX)
        for x, v, s in zip(xs, vals, scores):
            win = best is not None and s is not None and abs(s - best) < 1e-9
            ctext(d, x, y + 2, v, fit(d, v, 226, 22, bold=win), WIN if win else INK)
        y += rh
        d.line([(100, y - 18), (960, y - 18)], fill=LINE, width=1)

    # 一句话定性
    y += 16
    picks = [
        ("吉利博越L", "三台里马力最大 201、油耗最低 6.7，只看动力和用车成本"),
        ("奇瑞瑞虎8PRO", "车身最长、轴距最大 2825，中型级别，空间最占优"),
        ("哈弗H6", "9.99 万只能买一台两驱经典版，配置最素但口碑最稳"),
    ]
    for name, txt in picks:
        d.text((100, y), name, font=font(22), fill=INK)
        d.text((306, y + 3), txt, font=fit(d, txt, 630, 19, bold=False), fill=SUB)
        y += 62

    y += 10
    ctext(d, W / 2, y, "评论区打 1 / 2 / 3 说说你的理由", font(24, False), SUB)

    im.save(os.path.join(OUT, "对比方式E_三车同框_99900元三选一.png"))
    return "E", len(spec), -1, -1, 0


# ---------- 方式 F：新旧款纵向 ----------
def mode_F():
    a = load_car("吉利博越L", "2025款", "1.5TD DCT 扬帆")
    b = load_car("吉利博越L", "2027款", "1.5TD Pro DCT 扬帆")
    spec = [
        ("动力", power_str, hp, "max"),
        ("油耗", fuel, lambda r: num(r.get("WLTC综合油耗(L/100km)")), "min"),
        ("变速箱", lambda r: r.get("变速箱") or "", None, None),
        ("中控屏", screen, lambda r: num(r.get("中控屏幕尺寸")), "max"),
        ("质保", warranty, lambda r: num(warranty(r)), "max"),
        ("车身尺寸", dims_str, lambda r: num((r.get("长*宽*高(mm)") or "").split("*")[0]), "max"),
        ("轴距", lambda r: (r.get("轴距(mm)") or "") + "mm", lambda r: num(r.get("轴距(mm)")), "max"),
    ]
    items, wa, wb, tie = build_items(a["raw"], b["raw"], spec)
    im, d = new_canvas()
    yh = head(d, "", "同一个价 2027 款比 2025 款多了什么",
              "博越L 同配置名「扬帆」，两代都卖 9.99 万")
    cta_top(d, yh + 12, "加量不加价 等新款还是抄老款")
    cars(im, a, b, top=yh + 144, bottom=yh + 572)
    # 年份标记
    for txt, x in (("2025 款", 270), ("2027 款", 810)):
        bb = d.textbbox((0, 0), txt, font=font(20))
        w_ = bb[2] - bb[0]
        d.rounded_rectangle((x - w_ / 2 - 16, yh + 86, x + w_ / 2 + 16, yh + 126),
                            radius=20, fill="#FFFFFF", outline=LINE, width=1)
        ctext(d, x, yh + 94, txt, font(20, True), INK)

    y2 = name_block(d, a, b, yh + 460)
    y2 = table(d, items, y2)
    y2 = verdict(d, y2, "2025 款", "2027 款", wa, wb, tie)
    ctext(d, W / 2, 1586, "评论区说说你买新款还是老款", font(26, False), SUB)
    im.save(os.path.join(OUT, "对比方式F_新旧款_博越L_2025_vs_2027.png"))
    return "F", len(items), wa, wb, tie


# ---------- 方式 G：纯电 vs 燃油 ----------
def mode_G():
    a = load_car("五菱缤果Pro", "2026款", "330km 尊享款")
    b = load_car("奇瑞艾瑞泽5", "2025款", "1.5L 手动风尚型")
    # 年用车成本：2 万公里。电 12kWh/100km × 0.6 元；油 6.4L/100km × 7.5 元
    ev_cost = int(20000 / 100 * 12 * 0.6)
    fuel_cost = int(20000 / 100 * 6.4 * 7.5)
    spec = [
        ("级别", lambda r: r.get("级别") or "", None, None),
        ("车身尺寸", dims_str, lambda r: num((r.get("长*宽*高(mm)") or "").split("*")[0]), "max"),
        ("续航/油耗", range_str, None, None),
        ("后备厢", boot, None, None),
        ("中控屏", screen, lambda r: num(r.get("中控屏幕尺寸")), "max"),
        ("座位", lambda r: (r.get("座位数(个)") or "") + "座", lambda r: num(r.get("座位数(个)")), "max"),
    ]
    items, wa, wb, tie = build_items(a["raw"], b["raw"], spec)
    # 手动加一行用车成本（电车胜）
    items.append(("年用车成本", "%d 元" % ev_cost, "%d 元" % fuel_cost, -1))
    wa += 1

    im, d = new_canvas()
    yh = head(d, "", "6 万块 买电的还是买油的",
              "5.68 万纯电小车 vs 5.99 万燃油家轿，只看钱")
    cta_top(d, yh + 12, "一年省八千 但续航只有三百三")
    cars(im, a, b, top=yh + 88, bottom=yh + 534)
    y2 = name_block(d, a, b, yh + 402)
    y2 = table(d, items, y2)

    note = "年用车成本按 2 万公里估算：电 12kWh/100km×0.6 元、油 6.4L/100km×7.5 元"
    ctext(d, W / 2, y2 + 2, note, fit(d, note, 830, 16, bold=False), SUB)
    # 后备厢口径并进同一块小字，避免多一行把 verdict 顶到 CTA 上
    boot_line = "后备厢为各车官方公布口径，扩展容积与常规容积不可直接比大小"
    ctext(d, W / 2, y2 + 26, boot_line, fit(d, boot_line, 890, 16, bold=False), SUB)
    y2 += 62
    y2 = verdict(d, y2, a["name"], b["name"], wa, wb, tie)
    ctext(d, W / 2, max(1586, y2 + 40), "评论区说说你选电还是选油", font(26, False), SUB)
    im.save(os.path.join(OUT, "对比方式G_纯电vs燃油_缤果Pro_vs_艾瑞泽5.png"))
    return "G", len(items), wa, wb, tie


# ---------- 方式 H：二选一投票 ----------
def mode_H():
    a = load_car("吉利星越L", "2026款", "长风越山版")
    b = load_car("奇瑞瑞虎9", "2026款", "9X 2.0T 自动两驱豪华型")

    spec = [
        ("尺寸", dims_str, lambda r: num((r.get("长*宽*高(mm)") or "").split("*")[0]), "max"),
        ("轴距", lambda r: (r.get("轴距(mm)") or "") + "mm", lambda r: num(r.get("轴距(mm)")), "max"),
        ("动力", power_str, hp, "max"),
        ("油耗", fuel, lambda r: num(r.get("WLTC综合油耗(L/100km)")), "min"),
        ("后备厢", boot, None, None),
    ]
    items, wa, wb, tie = build_items(a["raw"], b["raw"], spec)

    im, d = new_canvas()
    yh = head(d, "", "14 万 星越L 还是瑞虎9",
              "吉利 vs 奇瑞，紧凑型 vs 中型，价格只差 8 千")
    cta_top(d, yh + 12, "你站哪边 评论区打 A 或 B")

    for item, x0, tag in ((a, 20, "A"), (b, 580, "B")):
        d.rounded_rectangle((x0, yh + 88, x0 + 480, yh + 496), radius=20, fill=CARD)
        d.text((x0 + 24, yh + 106), tag, font=font(26), fill=GOLD)
        p = os.path.join(IMGS, item.get("file") or "")
        if os.path.exists(p):
            car = Image.open(p).convert("RGBA")
            car.thumbnail((400, 232), Image.LANCZOS)
            im.paste(car, (int(x0 + 240 - car.width / 2), int(yh + 126 + (232 - car.height) / 2)), car)
        ctext(d, x0 + 240, yh + 384, item["name"], fit(d, item["name"], 430, 31), INK)
        ctext(d, x0 + 240, yh + 428, item["price"], font(28), GOLD)

    d.ellipse((540 - 31, yh + 260, 540 + 31, yh + 322), fill=CHIP)
    ctext(d, 540, yh + 276, "VS", font(22, False), CHIPTX)

    y = table(d, items, yh + 532, rh=96, legend=False)
    y = verdict(d, y, a["name"], b["name"], wa, wb, tie)

    y += 26
    for txt, x0 in (("A   吉利星越L", 20), ("B   奇瑞瑞虎9", 580)):
        d.rounded_rectangle((x0, y, x0 + 480, y + 92), radius=16, fill=BOXCARD,
                            outline=LINE, width=1)
        ctext(d, x0 + 240, y + 28, txt, fit(d, txt, 420, 25), INK)
    ctext(d, W / 2, y + 112, "后备厢为官方公布口径 扩展与常规不可直接比大小",
          fit(d, "后备厢为官方公布口径 扩展与常规不可直接比大小", 860, 18, bold=False), SUB)

    im.save(os.path.join(OUT, "对比方式H_二选一投票_星越L_vs_瑞虎9.png"))
    return "H", len(items), wa, wb, tie


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--theme", default="dark", choices=("dark", "light"))
    ap.add_argument("--split", default="3", choices=("0", "1", "2", "3"),
                    help="左右分色（默认 3 强；0 关闭）")
    ap.add_argument("--only", default=None, help="只跑某一个方式，如 A")
    args = ap.parse_args()
    global OUT, SPLIT, PANEL_FILL
    set_theme(args.theme)
    palette = SPLITS_LIGHT if args.theme == "light" else SPLITS
    split_val = None if args.split == "0" else palette[args.split]
    if args.theme == "light":
        # 浅色版定稿：象牙底 + 车图区白面板，不再整屏半色
        split_val = None
        PANEL_FILL = "#FFFFFF"
        OUT = os.path.join(BASE, "03_对比方案", "_单图输出")
    elif split_val is None:
        OUT = os.path.join(BASE, "03_对比方案", "纯色版")
    os.makedirs(OUT, exist_ok=True)
    load()
    # D 纵向榜、E 三车没有左右阵营，不套分色；F 是左右两代车，要分色
    all_modes = {"A": mode_A, "B": mode_B, "C": mode_C, "D": mode_D,
                 "E": mode_E, "F": mode_F, "G": mode_G, "H": mode_H}
    SPLIT_SKIP = ("D", "E")
    if args.only:
        keys = [args.only.strip().upper()]
    else:
        keys = list(all_modes)
    res = []
    for k in keys:
        SPLIT = split_val if (split_val and k not in SPLIT_SKIP) else None
        res.append(all_modes[k]())
    print("\n=== 生成结果 ===")
    for t in res:
        print("  方式%s  行数=%d  A胜=%d B胜=%d 平=%d" % t)


if __name__ == "__main__":
    main()
