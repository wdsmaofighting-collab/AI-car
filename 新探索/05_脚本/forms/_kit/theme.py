# -*- coding: utf-8 -*-
"""_kit.theme —— 画布 / 配色 / 字体 / 标题页脚 / 素材降级。

所有形态共用同一套视觉规范，新增形态只传参不重写。
1080×1920 竖屏，深墨绿渐变，微软雅黑。
"""
import collections
import os
import re

from PIL import Image, ImageDraw, ImageFont

# _kit 位于 05_脚本/forms/_kit/，上溯三级（从 _kit 起）= 新探索根
_HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(os.path.dirname(os.path.dirname(_HERE)))
CAR_IMG_DIR = os.path.join(BASE, "01_素材库", "车图")
LOGO_DIR = os.path.join(BASE, "01_素材库", "品牌logo")
FLAG_DIR = os.path.join(BASE, "01_素材库", "国旗")
OUT = os.path.join(BASE, "07_原型_新形态", "_样图汇总", "out")

W, H = 1080, 1920
BG_TOP = (20, 58, 50)
BG_BOT = (8, 28, 25)
INK = (255, 255, 255)
SUB = (168, 196, 186)
GOLD = (245, 197, 66)
PANEL = (30, 72, 64, 205)
PANEL_SOLID = (30, 72, 64)
LINE = (64, 110, 100)
LOGO_BG = (58, 88, 80)
RANK_COLORS = {1: GOLD, 2: (176, 184, 196), 3: (232, 140, 66)}
RANK_OTHER = (96, 120, 160)
WARN = (232, 120, 110)
UP = (232, 120, 110)      # 涨用暖红
DOWN = (110, 200, 160)    # 跌用青绿

FB = r"C:\Windows\Fonts\msyhbd.ttc"
FR = r"C:\Windows\Fonts\msyh.ttc"

_brand_index = collections.defaultdict(list)
_model_index = {}
_logo_index = {}
_flag_index = {}
_built = False

# 品牌 → logo 文件名的别名（避免"丰田"错配到"广汽丰田"）
LOGO_ALIAS = {
    "奔驰": "北京奔驰", "宝马": "华晨宝马", "奥迪": "一汽奥迪",
    "吉利": "吉利汽车", "吉利银河": "吉利汽车", "吉利汽车": "吉利汽车",
    "奇瑞": "奇瑞汽车", "奇瑞控股": "奇瑞控股", "长城": "长城汽车",
    "长安": "长安汽车", "上汽": "上汽集团", "广汽": "广汽集团",
    "北汽": "北汽集团", "北汽蓝谷": "北汽新能源", "赛力斯": "赛力斯",
    "问界": "AITO问界", "ZEEKR": "极氪", "极氪": "极氪",
    "乐道": "蔚来", "萤火虫": "蔚来", "星愿": "吉利汽车",
    "钛3": "方程豹", "铂智3X": "丰田", "海狮05EV": "比亚迪",
    "五菱": "五菱", "上汽通用五菱": "五菱", "上汽乘用车": "上汽集团",
    "上汽集团": "上汽集团", "赛力斯": "问界", "Model 3": "特斯拉", "Model Y": "特斯拉",
}


def _norm(s):
    return re.sub(r"[\s.\-·()（）_]", "", str(s or "")).lower()


def _build():
    global _built
    if _built:
        return
    _built = True
    if os.path.isdir(CAR_IMG_DIR):
        for fn in os.listdir(CAR_IMG_DIR):
            if not fn.lower().endswith(".png"):
                continue
            parts = fn.replace("_45.png", "").split("_")
            seg = _norm(parts[0])
            if seg:
                _brand_index[seg].append(fn)
            if len(parts) >= 2:
                _model_index[(_norm(parts[0]), _norm(parts[1]))] = fn
    if os.path.isdir(LOGO_DIR):
        for fn in os.listdir(LOGO_DIR):
            if fn.lower().endswith(".png") and fn.startswith("logo_"):
                _logo_index[_norm(fn[len("logo_"):-4])] = fn
    if os.path.isdir(FLAG_DIR):
        for fn in os.listdir(FLAG_DIR):
            if fn.lower().endswith(".png"):
                _flag_index[_norm(os.path.splitext(fn)[0])] = fn


def font(size, bold=True):
    # 字号可能来自 CSV 回读（是字符串 "16"），不转 int 会让 truetype 抛异常
    # 掉进 load_default，中文整串渲染成方块（召回榜的缺陷原因就是这么糊掉的）
    try:
        size = int(float(size))
    except (TypeError, ValueError):
        size = 24
    try:
        return ImageFont.truetype(FB if bold else FR, size)
    except Exception:
        return ImageFont.load_default()


def truncate(d, text, fnt, max_w):
    text = text or ""
    if d.textlength(text, font=fnt) <= max_w:
        return text
    out = text
    while out and d.textlength(out + "…", font=fnt) > max_w:
        out = out[:-1]
    return out + "…"


def new_card():
    im = Image.new("RGB", (W, H), BG_BOT)
    d = ImageDraw.Draw(im)
    for y in range(H):
        k = y / H
        d.line([(0, y), (W, y)],
               fill=tuple(int(BG_TOP[i] + (BG_BOT[i] - BG_TOP[i]) * k) for i in range(3)))
    return im, d


def header(d, im, title, sub=None, tag=None):
    k1, k2 = "AI评车", "看懂车，不踩坑"
    kf1, kf2 = font(24, True), font(20, False)
    w1 = d.textlength(k1, font=kf1)
    w2 = d.textlength(k2, font=kf2)
    kx = W / 2 - (w1 + 18 + w2) / 2
    d.text((kx, 132), k1, font=kf1, fill=GOLD)
    d.text((kx + w1 + 18, 136), k2, font=kf2, fill=SUB)
    if tag:
        tw = d.textlength(tag, font=font(18, True))
        d.rounded_rectangle((W / 2 - tw / 2 - 22, 178, W / 2 + tw / 2 + 22, 214),
                            radius=16, fill=(70, 110, 98, 220))
        d.text((W / 2, 196), tag, font=font(18, True), fill=GOLD, anchor="mm")
    d.text((W / 2, 236), title, font=font(44, True), fill=INK, anchor="mm")
    if sub:
        d.text((W / 2, 296), sub, font=font(22, False), fill=SUB, anchor="mm")


def footer(im):
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    lf = font(28, False)
    tw = ld.textlength("AI评车", font=lf)
    ld.text((W - 44 - int(tw), 1854), "AI评车", font=lf, fill=(220, 235, 230, 128))
    return Image.alpha_composite(im.convert("RGBA"), lay).convert("RGB")


def note_lines(d, lines, y=1732, gap=34):
    """口径 / 来源 / 标注，逐行居中。lines = [(文本, 颜色)]。"""
    for i, item in enumerate(lines):
        txt, col = item if isinstance(item, (tuple, list)) else (item, SUB)
        d.text((W / 2, y + i * gap), txt, font=font(17, i == 0), fill=col, anchor="mm")


def pick_logo(brand, box=(76, 76)):
    """精确 → 别名 → 包含。精确优先，避免"丰田"命中"广汽丰田"。"""
    _build()
    nb = _norm(brand)
    if not nb:
        return None
    cand = _logo_index.get(nb)
    if cand is None:
        alias = LOGO_ALIAS.get(str(brand or "").strip())
        if alias:
            cand = _logo_index.get(_norm(alias))
    if cand is None:
        hits = [seg for seg in _logo_index if nb in seg or seg in nb]
        if hits:
            cand = _logo_index[min(hits, key=len)]
    if cand is None:
        return None
    try:
        im = Image.open(os.path.join(LOGO_DIR, cand)).convert("RGBA")
        im.thumbnail(box, Image.LANCZOS)
        return im
    except Exception:
        return None


def pick_flag(country, box=(96, 64)):
    _build()
    fn = _flag_index.get(_norm(country))
    if not fn:
        return None
    try:
        im = Image.open(os.path.join(FLAG_DIR, fn)).convert("RGBA")
        im.thumbnail(box, Image.LANCZOS)
        return im
    except Exception:
        return None


def pick_car(brand, box=(110, 70), model=None):
    """车图：精确 → 同品牌内"包含车型名且长度最接近" → 该品牌任意一张。

    车图库有两套命名（`大众_与众09_45.png` 与 `比亚迪汉EV_2027款_45.png`），
    后者的"品牌+车型"是连写的，所以不能只靠精确表，还要按长度取最贴近的那张，
    否则「汉EV」会被「大汉EV」这种更长的名字抢走，图上就变成另一台车。
    """
    _build()
    nb = _norm(brand)
    nm = _norm(model) if model else ""
    fn = _model_index.get((nb, nm)) if (nb and nm) else None
    if fn is None and nb and nm:
        best = None
        for seg, fns in _brand_index.items():
            if not (nb in seg or seg in nb):
                continue
            for f in fns:
                stem = _norm(f.replace("_45.png", "").split("_")[0])
                if nm not in stem:
                    continue
                d = abs(len(stem) - len(nb + nm))
                if best is None or d < best[0]:
                    best = (d, f)
        if best:
            fn = best[1]
    if fn is None and nb:
        for seg, fns in _brand_index.items():
            if nb in seg or seg in nb:
                fn = fns[0]
                break
    if not fn:
        return None
    try:
        im = Image.open(os.path.join(CAR_IMG_DIR, fn)).convert("RGBA")
        im.thumbnail(box, Image.LANCZOS)
        return im
    except Exception:
        return None


def badge(name, box=(80, 46)):
    """文字徽章：logo 与车图都取不到时的第 3 级，保证不出现空洞。"""
    x1, y1 = min(int(box[0]), 210), min(int(box[1]), 120)
    im = Image.new("RGBA", (x1, y1), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, x1 - 1, y1 - 1), radius=max(6, y1 // 5),
                        fill=LOGO_BG, outline=LINE, width=1)
    txt = (str(name or "?").strip() or "?")[:4]
    f = font(max(14, int(y1 * 0.42)), True)
    while len(txt) > 1 and d.textlength(txt, font=f) > x1 - 8:
        txt = txt[:-1]
    d.text((x1 / 2, y1 / 2), txt, font=f, fill=(226, 238, 232), anchor="mm")
    return im


def _is_dark(im_a):
    """深色 logo 贴在深色底上会看不清：按平均亮度判断。"""
    try:
        px = list(im_a.convert("RGBA").getdata())
        vals = [0.299 * r + 0.587 * g + 0.114 * b for r, g, b, a in px if a > 40]
        return bool(vals) and (sum(vals) / len(vals)) < 96
    except Exception:
        return False


def _plate(im_a, pad=4, radius=8):
    """给深色 logo 垫一块浅色圆角底板，保证在任何底色上都看得见。"""
    w, h = im_a.width + pad * 2, im_a.height + pad * 2
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d2 = ImageDraw.Draw(layer)
    d2.rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, fill=(236, 242, 239, 238))
    layer.paste(im_a, (pad, pad), im_a)
    return layer


def paste_asset(d, im, box, brand, name, logo_first=True, kind=None, model=None):
    """四级降级：logo → 车图 → 文字徽章。深色 logo 自动垫浅色板。

    kind: None 自适应 / "logo" 只取 logo / "car" 车图（缺失回落 logo） / "flag" 国旗
    """
    x0, y0, x1, y1 = int(box[0]), int(box[1]), int(box[2]), int(box[3])
    bw, bh = x1 - x0, y1 - y0
    from_logo = False
    if kind == "flag":
        im_a = pick_flag(brand, (bw, bh))
    elif kind == "car":
        im_a = pick_car(brand, (bw, bh), model)
        if im_a is None:
            im_a = pick_logo(brand, (bw - 10, bh - 10))
            from_logo = im_a is not None
    elif kind == "logo":
        im_a = pick_logo(brand, (bw - 10, bh - 10))
        from_logo = im_a is not None
    else:
        im_a = pick_logo(brand, (bw - 10, bh - 10)) if logo_first else None
        from_logo = im_a is not None
        if im_a is None:
            im_a = pick_car(brand, (bw, bh), model)
    if im_a is None:
        im_a = badge(brand or name, (bw, bh))
    elif from_logo and _is_dark(im_a):
        im_a = _plate(im_a)
    im.paste(im_a, (x0 + (bw - im_a.width) // 2, y0 + (bh - im_a.height) // 2), im_a)


def check_mark(d, x, y, color, size=18):
    """折线对勾（微软雅黑无 ✓ 字形，直接画两段线）。"""
    d.line([(x - size, y + 2), (x - size // 4, y + size // 2)], fill=color, width=4)
    d.line([(x - size // 4, y + size // 2), (x + size, y - size // 2)], fill=color, width=4)


def save(im, name):
    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, name)
    im.save(out)
    return out