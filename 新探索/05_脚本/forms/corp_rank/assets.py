# -*- coding: utf-8 -*-
"""素材索引与匹配：品牌 logo / 代表车图 / 车系图。

路径全部由 `core.config` 的 BASE 推导，不写死盘符（铁律 47）。
索引按需构建并缓存；匹配采用归一化互相包含，缺素材时返回 None，由绘制层兜底。
"""
import collections
import os
import re

from PIL import Image

from core import config as C

CAR_IMG_DIR = os.path.join(C.BASE, "01_素材库", "车图")
LOGO_DIR = os.path.join(C.BASE, "01_素材库", "品牌logo")

# 集团 -> 优先取 logo 的主品牌主体（其余子品牌兜底）
GROUP_PREFERRED = {
    "比亚迪集团": "比亚迪", "吉利控股": "吉利汽车", "奇瑞控股": "奇瑞汽车",
    "长安汽车": "长安汽车", "长城汽车": "长城汽车", "东风集团": "东风乘用车",
    "北汽集团": "北京汽车", "广汽集团": "埃安", "一汽集团": "一汽红旗",
    "大众": "上汽大众", "大众(奥迪)": "一汽奥迪", "宝马": "华晨宝马",
    "奔驰": "北京奔驰", "沃尔沃": "沃尔沃亚太", "丰田": "一汽丰田",
    "日产": "东风日产", "本田": "东风本田", "马自达": "长安马自达",
    "通用": "上汽通用别克", "福特": "长安福特", "林肯(福特)": "长安林肯",
    "现代": "北京现代", "起亚": "起亚", "Stellantis(雪铁龙)": "东风雪铁龙",
    "Stellantis(标致)": "东风标致", "赛力斯": "AITO 问界",
}

_brand_index = collections.defaultdict(list)   # 归一化品牌段 -> 文件名
_series_index = []                             # (归一化车系, 文件名)
_logo_index = {}                               # 归一化主体品牌 -> 文件名
_built = False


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
            base = fn.replace("_45.png", "")
            parts = base.split("_")
            seg = _norm(parts[0])
            if seg:
                _brand_index[seg].append(fn)
            _series_index.append((_norm(base), fn))
    if os.path.isdir(LOGO_DIR):
        for fn in os.listdir(LOGO_DIR):
            if fn.lower().endswith(".png") and fn.startswith("logo_"):
                base = fn[len("logo_"):-4]
                _logo_index[_norm(base)] = fn


def _open_image(fn, box):
    try:
        im = Image.open(os.path.join(CAR_IMG_DIR, fn)).convert("RGBA")
        im.thumbnail(box, Image.LANCZOS)
        return im
    except Exception:
        return None


def brand_logo(brand, box=(76, 76)):
    """按主体品牌归一化匹配真实 logo；返回缩放到 box 的 RGBA 图，无则 None。"""
    _build()
    nb = _norm(brand)
    if not nb:
        return None
    for seg, fn in _logo_index.items():
        if nb in seg or seg in nb:
            try:
                im = Image.open(os.path.join(LOGO_DIR, fn)).convert("RGBA")
                im.thumbnail(box, Image.LANCZOS)
                return im
            except Exception:
                return None
    return None


def pick_logo(members, group):
    """集团行选标：主品牌优先，其余子品牌兜底；返回 logo 图或 None。"""
    pref = GROUP_PREFERRED.get(group)
    ordered = ([pref] if pref in members else []) + [b for b in members if b != pref]
    for b in ordered:
        lg = brand_logo(b, (76, 76))
        if lg:
            return lg
    return None


def brand_image(brand):
    """品牌代表车图：品牌段归一化互相包含；返回 (PIL 图, 文件名) 或 (None, None)。"""
    _build()
    nb = _norm(brand)
    for seg, fns in _brand_index.items():
        if nb and (nb in seg or seg in nb):
            im = _open_image(fns[0], (110, 76))
            if im:
                return im, fns[0]
    return None, None


def series_image(name, box=(200, 120)):
    ns = _norm(name)
    for base, fn in _series_index:
        if ns and (ns in base or base in ns):
            im = _open_image(fn, box)
            if im:
                return im, fn
    return None, None
