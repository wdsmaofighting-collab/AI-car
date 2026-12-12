# -*- coding: utf-8 -*-
"""_kit.draw —— 参数化版式库，一处实现、多形态复用。

rank_rows     通用行卡：素材位 + 名称 + 内嵌占比条 + 1~3 个数值列
rank_rows2    大行卡：行内铺车系名 pill（B2 细分格局）
vs_pair       双栏对拍（文字型，B5 旧版）
energy_pair   车图 + 三栏指标对拍（A2 能耗）
credit_panels 双栏积分面板（B5，带人话说明）
group_pair    两集团对拍（品牌 logo 阵列，B4 类一）
group_tree    单集团品牌树（品牌 → 车系数 → 车系名，B4 类二）
bar_h         横条榜（可选 logo + 多列数值，D1 营收 / 车系数）
series_bar    序列柱（D2）
brief         资讯卡（可选 logo，C1）

铁律在代码里的落点：
1. 中段不许空 → rank_rows 的 meter / 名称列强制撑满，数值列右对齐成列；
2. 单调不可 → 每行必有素材位（logo→车图→国旗→文字徽章四级降级）；
3. 不挤 → 单行最多 3 个数值列，副标最多 2 行，超出的信息换版式承载。
"""
from .theme import (H, INK, GOLD, LINE, PANEL, RANK_COLORS, RANK_OTHER, SUB, W, WARN,
                    font, paste_asset, truncate)

X0, X1 = 44, W - 44          # 卡片左右边界
TOP, BOT = 414, 1606         # 内容区上下边界
PAD = 26                     # 数值列右内边距


def _card(d, box, radius=18, fill=PANEL):
    d.rounded_rectangle(box, radius=radius, fill=fill, outline=LINE, width=1)


def row_slots(n, y0=TOP, y1=BOT, gap=12):
    """n 行在 [y0, y1] 内均分，返回 [(top, bot), ...]。不外扩、不留白。"""
    if n <= 0:
        return []
    h = (y1 - y0 - gap * (n - 1)) / n
    return [(y0 + i * (h + gap), y0 + i * (h + gap) + h) for i in range(n)]


def _rights(cols):
    """从右往左给每个数值列算右边界；返回 (rights, 数值区左边界)。"""
    acc, out = 0, []
    for c in reversed(cols or []):
        out.insert(0, X1 - PAD - acc)
        acc += c.get("w", 120)
    return out, X1 - PAD - acc


def col_head(d, cols, y=366, name="", name_x=220, size=20):
    rights, _ = _rights(cols)
    f = font(size, True)
    if name:
        d.text((name_x, y), name, font=f, fill=SUB)
    for c, rx in zip(cols or [], rights):
        d.text((rx, y), c["label"], font=f, fill=c.get("head_color", SUB),
               anchor="ra")


# ---------------------------------------------------------------- 行卡
def rank_rows(im, d, rows, cols, asset="logo", y0=TOP, y1=BOT, gap=12,
              badge=True, meter=None, sub_size=19, name_size=None,
              asset_kind=None, asset_w=74, meter_w=None, meter_h=16,
              name_x=None):
    """通用行卡。

    rows: [{rank, title, sub, asset_brand, vals[], vcolors{}, asset_model}]
    cols: [{w, label, size, color, fmt}]  从右往左依次占位
    meter: 内嵌占比条的归一化列号（int）；None 不画。用 vals[meter] 归一化
    asset_kind: None 自适应 / "logo" / "car" / "flag"
    """
    slots = row_slots(len(rows), y0, y1, gap)
    # meter 从 CSV 回读时是字符串（"0"/""/"None"），这里统一成 int 或 None，
    # 否则下面的 meter < len(v) 会拿 str 和 int 比较直接 TypeError
    if isinstance(meter, str):
        s = meter.strip()
        meter = int(s) if s.isdigit() else None
    elif isinstance(meter, float):
        meter = int(meter)
    rights, val_left = _rights(cols)
    base_x = X0 + 82 + asset_w + 20
    tx0 = base_x if name_x is None else name_x
    mw = 0
    name_fix = None
    if meter is not None:
        # 名称按"最长那行"定宽，剩下的横向空间全部交给占比条，条才撑得满
        nf0 = font(name_size or 30, True)
        tw = max([d.textlength(r.get("title", ""), font=nf0) for r in rows] or [0])
        name_fix = int(min(tw + 26, max(120, (val_left - tx0) * 0.55)))
        mw = meter_w if meter_w else max(40, int(val_left - 18 - (tx0 + name_fix)))
    vals_col = [r.get("vals", []) for r in rows]
    col = []
    for r in rows:
        mv = r.get("meter_v")
        if mv is None:
            v = r.get("vals", [])
            mv = v[meter] if meter is not None and meter < len(v) and isinstance(v[meter], (int, float)) else 0
        col.append(float(mv or 0))
    mmax = max(col + [float(r.get("meter_prev_v") or 0) for r in rows]) or 1
    for i, (r, (ty, by)) in enumerate(zip(rows, slots)):
        cy = (ty + by) / 2
        hh = by - ty
        _card(d, (X0, ty, X1, by))
        cx = X0 + 46
        if badge:
            rk = r.get("rank", i + 1)
            bcol = RANK_COLORS.get(rk, RANK_OTHER)
            rad = 25 if hh > 80 else 21
            d.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=bcol)
            d.text((cx, cy), str(rk), font=font(int(rad * 1.04), True),
                   fill=(20, 40, 36) if rk <= 3 else INK, anchor="mm")
        ax = X0 + 82
        if asset != "none":
            aw = asset_w if hh > 90 else int(asset_w * 0.84)
            ah = int(aw * 0.62) if asset_kind == "flag" else aw
            paste_asset(d, im, (ax, int(cy - ah / 2), ax + aw, int(cy + ah / 2)),
                        r.get("asset_brand", ""), r.get("title", ""),
                        logo_first=(asset == "logo"), kind=asset_kind,
                        model=r.get("asset_model"))
            tx = ax + aw + 20
        else:
            tx = ax
        name_w = name_fix if name_fix else max(120, val_left - tx - 8)
        fn = font(name_size or (30 if hh > 96 else 27), True)
        subs = r.get("sub")
        subs = subs if isinstance(subs, list) else ([subs] if subs else [])
        subs = [s for s in subs if s][:2]
        ny = cy - 14 * len(subs)
        d.text((tx, ny), truncate(d, r.get("title", ""), fn, name_w),
               font=fn, fill=INK, anchor="lm")
        for si, s in enumerate(subs):
            d.text((tx, cy + 22 + si * 26), truncate(d, s, font(sub_size, False), name_w),
                   font=font(sub_size, False), fill=SUB, anchor="lm")
        # 内嵌占比条：本月条 + 上月条同轨对比，把中段空白变成两组数据
        if meter is not None and mw > 0:
            mx1 = val_left - 18
            mx0 = mx1 - mw
            mh = meter_h
            d.rounded_rectangle((mx0, ny - mh / 2, mx1, ny + mh / 2),
                                radius=mh // 2, fill=(46, 84, 78))
            pv = r.get("meter_prev_v")
            if pv:
                pw = max(4, int(mw * float(pv) / mmax))
                d.rounded_rectangle((mx0, ny - mh / 2, mx0 + pw, ny + mh / 2),
                                    radius=mh // 2, fill=(92, 140, 128))
            bw = max(6, int(mw * col[i] / mmax))
            d.rounded_rectangle((mx0, ny - mh / 2 + 4, mx0 + bw, ny + mh / 2 - 4),
                                radius=max(4, (mh - 8) // 2),
                                fill=GOLD if i == 0 else (110, 200, 160))
        # 数值列
        v = r.get("vals", [])
        for ci, (c, rx) in enumerate(zip(cols, rights)):
            val = v[ci] if ci < len(v) else ""
            txt = c.get("fmt", "{:}").format(val) if val not in (None, "") else "—"
            fsz = c.get("size", 30)
            txt = truncate(d, str(txt), font(fsz, True), c.get("w", 120) - 4)
            d.text((rx, cy), txt, font=font(fsz, True),
                   fill=(r.get("vcolors") or {}).get(ci) or c.get("color", INK),
                   anchor="rm")


# ---------------------------------------------------------------- 大行卡（车系名 pill）
def _layout_pills(d, items, x0, y0, max_w, h=42, fs=19, gap=9, max_lines=9):
    """先排版再绘制：返回 (布局, 占用高度)，便于整体垂直居中。"""
    out, cx, cy, n = [], x0, y0, 0
    for it in items:
        txt = truncate(d, it, font(fs, False), max_w - 40)
        w = d.textlength(txt, font=font(fs, False)) + 28
        if cx + w > x0 + max_w and cx > x0:
            cx = x0
            cy += h + gap
            n += 1
            if n >= max_lines:
                break
        out.append((cx, cy, w, txt))
        cx += w + gap
    used = (cy + h - y0) if out else 0
    return out, used


def _draw_pills(d, lay, off=0, h=42, fs=19):
    for px, py, w, txt in lay:
        d.rounded_rectangle((px, py + off, px + w, py + off + h), radius=h // 2,
                            fill=(46, 96, 86), outline=LINE, width=1)
        d.text((px + w / 2, py + off + h / 2), txt, font=font(fs, False),
               fill=(228, 240, 234), anchor="mm")


def _pills(d, items, x0, y0, max_w, h=42, fs=19, gap=9, max_lines=9):
    lay, used = _layout_pills(d, items, x0, y0, max_w, h, fs, gap, max_lines)
    _draw_pills(d, lay, 0, h, fs)
    return y0 + used


def rank_rows2(im, d, rows, y0=TOP, y1=BOT, gap=14, name_size=34, tag_fs=19):
    """大行卡：一行一个格子，内部铺在售车系名，pill 区垂直居中不留空洞。

    rows: [{rank, title, sub, tags:[名字...], vals:[主数值]}]
    """
    slots = row_slots(len(rows), y0, y1, gap)
    for i, (r, (ty, by)) in enumerate(zip(rows, slots)):
        hh = by - ty
        _card(d, (X0, ty, X1, by))
        rk = r.get("rank", i + 1)
        bcol = RANK_COLORS.get(rk, RANK_OTHER)
        bx = X0 + 22
        d.rounded_rectangle((bx, ty + 18, bx + 54, ty + 72), radius=12, fill=bcol)
        d.text((bx + 27, ty + 45), str(rk), font=font(26, True),
               fill=(20, 40, 36) if rk <= 3 else INK, anchor="mm")
        title_x = bx + 74
        d.text((title_x, ty + 40), r.get("title", ""), font=font(name_size, True),
               fill=INK, anchor="lm")
        if r.get("sub"):
            d.text((title_x, ty + 76), r["sub"], font=font(19, False),
                   fill=SUB, anchor="lm")
        for vi, val in enumerate(r.get("vals") or []):
            d.text((X1 - PAD, ty + 40 + vi * 34), str(val),
                   font=font(26 if vi == 0 else 20, True),
                   fill=GOLD if vi == 0 else SUB, anchor="rm")
        area_top, area_bot = ty + 94, by - 14
        area_h = area_bot - area_top
        tags = list(r.get("tags") or [])
        h, fs, gp = 54, 22, 12
        maxl = max(1, int((area_h + gp) // (h + gp)))
        lay, used = _layout_pills(d, tags, X0 + 22, 0, X1 - X0 - 44,
                                  h=h, fs=fs, gap=gp, max_lines=maxl)
        if len(lay) < len(tags):
            # 排不下时用一句"等 N 款"收口，绝不越过卡片边界
            more = "等 %d 款" % len(tags)
            lay2, _ = _layout_pills(d, [more], X0 + 22, 0, X1 - X0 - 44,
                                    h=h, fs=fs, gap=gp, max_lines=maxl)
            while len(lay) >= 1 and len(lay2) > 0 and lay2[0][1] >= lay[-1][1]:
                lay.pop()
            lay = lay + lay2[:1]
            used = (lay[-1][1] + h) if lay else 0
        off = area_top + max(0.0, (area_h - used) / 2)
        _draw_pills(d, lay, off, h, fs)


def vs_pair(im, d, left, right, y0=TOP, y1=BOT, split=0.5, title_size=26,
            head_logo=True):
    """双栏对拍。left/right = {head, sub, rows:[(k, v, win)], foot, brand}"""
    mid = X0 + int((X1 - X0) * split)
    for box, blk in (((X0, y0, mid - 10, y1), left), ((mid + 10, y0, X1, y1), right)):
        _card(d, box)
        bx0, by0, bx1, by1 = box
        head_top = by0 + 30
        if head_logo and blk.get("brand"):
            paste_asset(d, im, (int((bx0 + bx1) / 2 - 34), head_top,
                                int((bx0 + bx1) / 2 + 34), head_top + 68),
                        blk["brand"], blk.get("head", ""), kind="logo")
            head_top += 82
        d.text(((bx0 + bx1) / 2, head_top + 14),
               truncate(d, blk.get("head", ""), font(title_size, True), bx1 - bx0 - 32),
               font=font(title_size, True), fill=GOLD, anchor="mm")
        head_top += 46
        if blk.get("sub"):
            d.text(((bx0 + bx1) / 2, head_top), truncate(d, blk["sub"], font(17, False),
                                                         bx1 - bx0 - 32),
                   font=font(17, False), fill=SUB, anchor="mm")
            head_top += 24
        rows = blk.get("rows", [])
        ry0 = head_top + 16
        ry1 = by1 - (58 if blk.get("foot") else 24)
        slots = row_slots(len(rows), ry0, ry1, gap=6)
        for (k, v, win), (ty, byy) in zip(rows, slots):
            cy = (ty + byy) / 2
            d.text((bx0 + 24, cy), truncate(d, k, font(18, False), (bx1 - bx0) * 0.6),
                   font=font(18, False), fill=SUB, anchor="lm")
            col = WARN if win == "bad" else (GOLD if win else INK)
            d.text((bx1 - 24, cy), str(v), font=font(24, True), fill=col, anchor="rm")
            d.line([(bx0 + 24, byy), (bx1 - 24, byy)], fill=(48, 92, 84), width=1)
        if blk.get("foot"):
            d.text((bx0 + 24, by1 - 30), blk["foot"], font=font(16, False),
                   fill=SUB, anchor="lm")


def energy_pair(im, d, left, right, y0=TOP, y1=BOT, img_h=300):
    """上：两辆真车图；下：三栏指标对照（指标名居中）。

    left/right = {car, brand, model, rows:[(k, v, win)]}
    """
    mid = (X0 + X1) / 2
    # 车图区
    for side, blk, (ax0, ax1) in ((0, left, (X0, mid - 12)), (1, right, (mid + 12, X1))):
        paste_asset(d, im, (int(ax0), y0, int(ax1), y0 + img_h),
                    blk.get("brand", ""), blk.get("car", ""),
                    kind="car", model=blk.get("model"))
        d.text(((ax0 + ax1) / 2, y0 + img_h + 26), blk.get("car", ""),
               font=font(28, True), fill=INK, anchor="mm")
        d.text(((ax0 + ax1) / 2, y0 + img_h + 62), blk.get("tag", ""),
               font=font(18, False), fill=GOLD, anchor="mm")
    ry = y0 + img_h + 96
    _card(d, (X0, ry, X1, y1))
    rows = left.get("rows", [])
    slots = row_slots(len(rows), ry + 22, y1 - 46, gap=4)
    for i, ((k, lv, wl), (ty, by)) in enumerate(zip(rows, slots)):
        cy = (ty + by) / 2
        rv = right.get("rows", [])[i][1] if i < len(right.get("rows", [])) else "—"
        if i:
            d.line([(X0 + 24, ty - 2), (X1 - 24, ty - 2)], fill=(48, 92, 84), width=1)
        lcol = WARN if wl == "bad" else (GOLD if wl else INK)
        d.text((X0 + 26, cy), str(lv), font=font(26, True), fill=lcol, anchor="lm")
        d.text(((X0 + X1) / 2, cy), k, font=font(19, False), fill=SUB, anchor="mm")
        d.text((X1 - 26, cy), str(rv), font=font(26, True),
               fill=WARN if wl is True else INK, anchor="rm")


def credit_panels(im, d, left, right, tip=None, footer=None, y0=TOP, y1=BOT):
    """双栏积分面板：logo + 企业名 + 一个大数字 + 带分隔线的明细 + 跨栏结论。

    left/right = {brand, corp, head, big, big_label, rows:[(k,v,win)]}
    """
    top = y0
    bot = y1 - (86 if footer else 0)
    if tip:
        _card(d, (X0, y0, X1, y0 + 66), radius=14, fill=(40, 86, 78, 225))
        d.text((W / 2, y0 + 33), tip, font=font(20, False), fill=(240, 226, 176), anchor="mm")
        top = y0 + 78
    mid = (X0 + X1) / 2
    for box, blk in (((X0, top, mid - 10, bot), left), ((mid + 10, top, X1, bot), right)):
        _card(d, box)
        bx0, by0, bx1, by1 = box
        cxm = (bx0 + bx1) / 2
        paste_asset(d, im, (int(cxm - 52), by0 + 22, int(cxm + 52), by0 + 126),
                    blk.get("brand", ""), blk.get("corp", ""))
        d.text((cxm, by0 + 152), truncate(d, blk.get("corp", ""), font(21, True), bx1 - bx0 - 30),
               font=font(21, True), fill=INK, anchor="mm")
        d.text((cxm, by0 + 186), blk.get("head", ""), font=font(18, False),
               fill=GOLD, anchor="mm")
        d.text((cxm, by0 + 244), blk.get("big", ""), font=font(46, True),
               fill=blk.get("big_color", GOLD), anchor="mm")
        d.text((cxm, by0 + 280), blk.get("big_label", ""), font=font(17, False),
               fill=SUB, anchor="mm")
        rows = blk.get("rows", [])
        ry0 = by0 + 306
        slots = row_slots(len(rows), ry0, by1 - 26, gap=2)
        for (k, v, win), (ty, byy) in zip(rows, slots):
            cy = (ty + byy) / 2
            d.text((bx0 + 22, cy), k, font=font(18, False), fill=SUB, anchor="lm")
            d.text((bx1 - 22, cy), str(v), font=font(23, True),
                   fill=WARN if win == "bad" else (GOLD if win else INK), anchor="rm")
            d.line([(bx0 + 22, byy), (bx1 - 22, byy)], fill=(48, 92, 84), width=1)
    if footer:
        _card(d, (X0, y1 - 70, X1, y1), radius=14, fill=(40, 86, 78, 225))
        d.text((W / 2, y1 - 35), footer, font=font(20, True), fill=(240, 226, 176), anchor="mm")


def group_pair(im, d, left, right, y0=TOP, y1=BOT):
    """上下两个集团对拍：集团 logo + 统计 + 品牌 2x2 格（格内含代表车系名）。

    left/right = {group, total, nbrand, brands:[(品牌, 车系数, [车系名])]}
    """
    slots = row_slots(2, y0, y1, gap=14)
    for blk, (ty, by) in zip((left, right), slots):
        _card(d, (X0, ty, X1, by))
        paste_asset(d, im, (X0 + 20, ty + 18, X0 + 100, ty + 94),
                    blk.get("group", ""), blk.get("group", ""), kind="logo")
        d.text((X0 + 116, ty + 42), blk.get("group", ""), font=font(34, True),
               fill=INK, anchor="lm")
        d.text((X0 + 116, ty + 80),
               "%d 款在售车系 · %d 个品牌" % (blk.get("total", 0), blk.get("nbrand", 0)),
               font=font(19, False), fill=GOLD, anchor="lm")
        brands = blk.get("brands", [])[:4]
        gy0 = ty + 108
        gaph = 10
        col_w = (X1 - X0 - 52) / 2
        cell_h = (by - gy0 - 16 - gaph) / 2
        for i, item in enumerate(brands):
            nm, n = item[0], item[1]
            cars = item[2] if len(item) > 2 else []
            r_, c_ = divmod(i, 2)
            gx = X0 + 20 + c_ * (col_w + 12)
            gy = gy0 + r_ * (cell_h + gaph)
            d.rounded_rectangle((gx, gy, gx + col_w, gy + cell_h), radius=14,
                                fill=(34, 78, 70), outline=(58, 104, 94), width=1)
            lg = min(72, cell_h * 0.40)
            ly = gy + (cell_h - lg) / 2 - 16
            paste_asset(d, im, (int(gx + 14), int(ly), int(gx + 14 + lg), int(ly + lg)),
                        nm, nm, kind="logo")
            tx2 = gx + 14 + lg + 16
            d.text((tx2, gy + cell_h * 0.34), truncate(d, nm, font(23, True), col_w - lg - 46),
                   font=font(23, True), fill=INK, anchor="lm")
            d.text((tx2, gy + cell_h * 0.34 + 34), "%d 款在售" % n,
                   font=font(26, True), fill=GOLD, anchor="lm")
            _pills(d, cars[:5], int(gx + 14), int(gy + cell_h - 44),
                   int(col_w - 28), h=30, fs=15, gap=7, max_lines=1)


def _alloc(ws, avail, floor):
    """按权重分配高度，低于下限的固定为下限，其余重分。"""
    n = len(ws)
    if n == 0:
        return []
    if avail <= floor * n:
        return [avail / n] * n
    hs = [0.0] * n
    rest, idx = avail, list(range(n))
    while idx:
        tot = sum(ws[i] for i in idx) or 1
        small = [i for i in idx if rest * ws[i] / tot < floor]
        if not small:
            for i in idx:
                hs[i] = rest * ws[i] / tot
            break
        for i in small:
            hs[i] = floor
            rest -= floor
            idx.remove(i)
    return hs


def group_tree(im, d, group, brands, y0=TOP, y1=BOT, gap=10, floor=196):
    """单集团品牌树：品牌 logo 与名字同行，车系名 pill 区垂直居中，行高按车系数加权。

    brands: [(品牌名, 车系数, [车系名...])]
    """
    paste_asset(d, im, (X0, y0, X0 + 92, y0 + 92), group, group, kind="logo")
    d.text((X0 + 108, y0 + 28), group, font=font(38, True), fill=INK, anchor="lm")
    d.text((X0 + 108, y0 + 70),
           "%d 个品牌 · %d 款在售车系" % (len(brands), sum(b[1] for b in brands)),
           font=font(19, False), fill=GOLD, anchor="lm")
    top = y0 + 112
    avail = (y1 - top) - gap * (len(brands) - 1)
    hs = _alloc([max(b[1], 1) ** 0.5 for b in brands], avail, floor)
    cy = top
    for (nm, n, cars), h in zip(brands, hs):
        _card(d, (X0, cy, X1, cy + h), radius=16)
        paste_asset(d, im, (X0 + 16, cy + 16, X0 + 88, cy + 88), nm, nm, kind="logo")
        d.text((X0 + 100, cy + 40), truncate(d, nm, font(28, True), 260),
               font=font(28, True), fill=INK, anchor="lm")
        d.text((X0 + 100, cy + 76), "%d 款在售" % n, font=font(19, False),
               fill=GOLD, anchor="lm")
        area_top, area_bot = cy + 100, cy + h - 14
        lay, used = _layout_pills(d, cars, X0 + 100, 0, X1 - X0 - 126, h=36, fs=17, gap=8,
                                  max_lines=max(1, int((area_bot - area_top) // 44)))
        off = area_top + max(0.0, (area_bot - area_top - used) / 2)
        _draw_pills(d, lay, off, 36, 17)
        cy += h + gap


def bar_h(im, d, rows, y0=TOP, y1=BOT, max_bar=340, val_fmt=None, gap=10,
          cols=None, asset=False, bar_h_px=22):
    """横条榜。数值占用固定右列，条不压字。

    rows: [{name, value, sub, color, brand, vals:[]}]
    cols: 额外数值列（从右往左）[{w, label, fmt, size}]
    """
    rights, val_left = _rights(cols or [])
    slots = row_slots(len(rows), y0, y1, gap)
    vmax = max([abs(r["value"]) for r in rows] or [1]) or 1
    nx = X0 + (72 if asset else 24)
    for r, (ty, by) in zip(rows, slots):
        cy = (ty + by) / 2
        _card(d, (X0, ty, X1, by), radius=14)
        if asset:
            paste_asset(d, im, (X0 + 12, int(cy - 26), X0 + 64, int(cy + 26)),
                        r.get("brand", r["name"]), r["name"], kind="logo")
        d.text((nx, cy - (9 if r.get("sub") else 0)),
               truncate(d, r["name"], font(24, True), 210),
               font=font(24, True), fill=INK, anchor="lm")
        if r.get("sub"):
            d.text((nx, cy + 20), truncate(d, r["sub"], font(15, False), 230),
                   font=font(15, False), fill=SUB, anchor="lm")
        bx = nx + 236
        bw = max(8, int(max_bar * abs(r["value"]) / vmax))
        d.rounded_rectangle((bx, cy - bar_h_px / 2, bx + bw, cy + bar_h_px / 2),
                            radius=bar_h_px // 2, fill=r.get("color", GOLD))
        d.text((val_left, cy), (val_fmt[0].format(r["value"]) if val_fmt else "{:,.0f}".format(r["value"])),
               font=font(27, True), fill=r.get("color", GOLD), anchor="rm")
        for ci, (c, rx) in enumerate(zip(cols or [], rights)):
            v = (r.get("vals") or [])
            val = v[ci] if ci < len(v) else ""
            txt = c.get("fmt", "{:}").format(val) if val not in (None, "") else "—"
            d.text((rx, cy), str(txt), font=font(c.get("size", 22), True),
                   fill=(r.get("vcolors") or {}).get(ci) or c.get("color", INK), anchor="rm")


def series_bar(im, d, xs, series, y0=470, y1=1660, legend=True, brand=None,
               head=None):
    """序列柱。brand 给值时在左上角画品牌 logo，标题随图。"""
    n = len(xs)
    base = y1 - 60
    vmax = max(max(s[1]) for s in series) or 1
    plot_top = y0 + (60 if legend else 10)
    if brand:
        paste_asset(d, im, (X0 + 4, y0 - 10, X0 + 88, y0 + 54), brand, brand, kind="logo")
    span = base - plot_top
    group_w = (X1 - X0 - 60) / n
    bar_w = min(38, max(10, (group_w * 0.78 - 6 * (len(series) - 1)) / len(series)))
    if legend:
        lx = X0 + 108 if brand else X0 + 20
        for label, _, col in series:
            d.rounded_rectangle((lx, y0 + 4, lx + 18, y0 + 22), radius=5, fill=col)
            d.text((lx + 26, y0 + 13), label, font=font(18, False), fill=SUB, anchor="lm")
            lx += 26 + int(d.textlength(label, font=font(18, False))) + 34
    for i, x in enumerate(xs):
        gx = X0 + 40 + group_w * i
        d.line([(gx, base), (gx + group_w - 12, base)], fill=LINE, width=1)
        for si, (_, vals, col) in enumerate(series):
            v = vals[i]
            h = max(2, int(span * v / vmax))
            cx = gx + group_w * 0.5 + (si - (len(series) - 1) / 2) * (bar_w + 6)
            d.rounded_rectangle((cx - bar_w / 2, base - h, cx + bar_w / 2, base),
                                radius=4, fill=col)
            if si == 0:
                d.text((cx, base - h - 16), "{:,.0f}".format(v), font=font(15, True),
                       fill=INK, anchor="mm")
        d.text((gx + group_w * 0.5, base + 26), x, font=font(17, False), fill=SUB, anchor="mm")


PUNCT = "，。、；：！？%）】」』”’"


def _wrap(d, text, fnt, max_w):
    """按宽度折行；收尾标点不落到行首。"""
    lines, cur = [], ""
    for ch in (text or ""):
        if d.textlength(cur + ch, font=fnt) > max_w and ch not in PUNCT:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines


def brief(im, d, items, y0=TOP - 10, y1=BOT, gap=14, logo_w=62):
    """资讯卡：品牌 logo 挂在标签左侧，标题同行，正文按行数自适应，不留空洞。"""
    fn = font(19, False)
    norm = []
    for item in items:
        tag, title, body, tcol, brand = (item.get("tag", ""), item.get("title", ""),
                                         item.get("body", ""), item.get("color", INK),
                                         item.get("brand"))
        norm.append((tag, title, _wrap(d, body, fn, X1 - X0 - 56), tcol, brand))
    need = [92 + max(1, len(l)) * 30 for _, _, l, _, _ in norm]
    space = y1 - y0 - gap * (len(items) - 1)
    extra = max(0.0, (space - sum(need)) / len(norm)) if norm else 0
    cur = y0
    for (tag, title, lines, tcol, brand), hd in zip(norm, need):
        h = hd + extra
        _card(d, (X0, cur, X1, cur + h))
        cy = cur + 40
        lx = X0 + 24
        if brand:
            paste_asset(d, im, (lx, cy - 30, lx + logo_w, cy + 32), brand, brand, kind="logo")
            lx += logo_w + 14
        tw = d.textlength(tag, font=font(18, True))
        d.rounded_rectangle((lx, cy - 18, lx + tw + 26, cy + 18), radius=12,
                            fill=(70, 110, 98, 230))
        d.text((lx + (tw + 26) / 2, cy), tag, font=font(18, True), fill=tcol, anchor="mm")
        lx += tw + 40
        d.text((lx, cy), truncate(d, title, font(24, True), X1 - lx - 20),
               font=font(24, True), fill=INK, anchor="lm")
        for li, ln in enumerate(lines):
            d.text((X0 + 26, cur + (h - len(lines) * 30) / 2 + 40 + li * 30),
                   ln, font=fn, fill=SUB, anchor="lm")
        cur += h + gap