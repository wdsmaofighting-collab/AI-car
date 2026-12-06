# -*- coding: utf-8 -*-
r"""按下周排期规则，从「可对比车型池」自动生成 21 条排期（台账 + MD）。

规则（铁律 48 / 49）：
  每天 07:00 / 11:00 / 19:00 三条，其中 11:00 固定三车（E），每天至少 1 条两车
  每周 ≥2 条高端（入门价 ≥60 万；40–60 万算中门槛，不进高端），高端条 BGM 固定「无人扶我青云志」
  车只能从池子取：02_参数库\可对比车型池.csv

用法：
  python gen_next_schedule.py --dry     # 只看排了什么，不写台账
  python gen_next_schedule.py           # 写台账（旧台账自动备份）+ 生成 MD
"""
import argparse
import collections
import csv
import datetime
import os
import re
import shutil
import subprocess
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import week_config as C  # noqa: E402

POOL = os.path.join(C.BASE, "02_参数库", "可对比车型池.csv")
MASTER = C.MASTER
SCHED_NEXT = os.path.join(C.BASE, "02_参数库", "排期台账_下周.csv")
MD_OUT = os.path.join(C.BASE, "06_文档", "排期_下周_%s.md" % C.NEXT_WEEK)
IMG_SUB = "下周_" + C.NEXT_WEEK
HIGH_BGM = "无人扶我青云志"

# 被平台判「同质化内容」处罚过的车（2026-12-03/04/05 三组）：本期排期一律不再入选，
# 避免同车近似组合复发再次被罚。精确车名匹配，不误杀近似名（如马自达EZ-6 ≠ EZ-60）。
BANNED = {
    "零跑D19", "比亚迪大唐EV", "深蓝S09",
    "大众ID.ERA5S", "马自达EZ-6",
    "岚图追光S", "广汽传祺向往S9", "比亚迪海狮08DM",
}

# ---- 文案套池（同质化整改：句式按周内序号轮换，并接入真实差异点）----
# 占位符：seg 价位段 / lv1 单级别 / an bn cn 去点车名 / gap 同价或差X千X万 /
#         ba bb bc 品牌 / dim 对比角度 / diff 口语差异短语 / win 占优车名 / ea eb ec 能源简称
# 模板分两类：win=True 必须有真实占优车才取用；False 为通用句式（互有胜负/能源不同也能落地）。
# 所有差异口径同源走 dim / win_line / win_short，模板不再写死「续航更长 / 后备厢更宽裕」这类固定结论。
COPY_A = [
    # —— 通用（无占优车也成立）——
    {"title": "{seg}级{lv1}怎么选", "short": "{seg}两车怎么挑",
     "voice": "预算{seg} {an}和{bn} 你更认哪台",
     "desc": "{an} 和 {bn}，{seg} {gap}，优缺点都列在卡片上，自己对照选。"},
    {"title": "家用{seg} {an}还是{bn}稳妥", "short": "家用两车怎么挑",
     "voice": "{an}和{bn} 家用代步 你更认哪台",
     "desc": "日常通勤家用，{an} 与 {bn} {gap}，看重哪项配置自己定。"},
    {"title": "{seg} {an}对{bn}二选一", "short": "{seg}两车对比",
     "voice": "{seg}预算 {an}和{bn} 怎么挑不纠结",
     "desc": "{seg} 买 {lv1}，{an} {bn} 二选一，这条对比给你做参考。"},
    {"title": "{seg}级{lv1} {an}{bn}谁更值", "short": "{seg}两车谁更值",
     "voice": "{seg}左右 {an}{bn} 哪台更划算",
     "desc": "{lv1} 两台 {an} {bn}，{seg} 预算，优缺点都列在卡片上。"},
    {"title": "{ea}{an}对上{eb}{bn}", "short": "能源取向对比",
     "voice": "同为{seg} 一台{ea}一台{eb} 怎么挑",
     "desc": "{an} 是{ea}，{bn} 是{eb}，{seg} 价位，用车场景不同选择也不同。"},
    # —— 需占优车 ——
    {"win": True, "title": "{win}{diff} {bn}怎么选", "short": "{win_short}谁占优",
     "voice": "{an}{bn} {dim}上 {win_line}",
     "desc": "{an} 和 {bn}，{seg} {gap}，{win_line}，其余参数见图。"},
    {"win": True, "title": "{an}和{bn} {gap} 赢在{dim}", "short": "{dim}谁占优",
     "voice": "同样{seg} 这两台 {dim} 上见分晓",
     "desc": "{an} {bn} {gap}，{win_line}，其余参数画面里都有。"},
    {"win": True, "title": "{win} {diff} 这台更值得看", "short": "{win}差异点突出",
     "voice": "{an}{bn} 这条 {dim} 差别最明显",
     "desc": "把 {an} 和 {bn} 放在一起，{win_line}，看完再决定。"},
    {"win": True, "title": "{seg} {an}便宜{bn}贵 怎么挑", "short": "价差两车对比",
     "voice": "{an}{diff} 同档差价看值不值",
     "desc": "{seg} 价位，{an} 价格更低，{bn} 贵在配置还是用料，图上逐项对照。"},
    {"win": True, "title": "{an}{diff} {bn}差在哪", "short": "{an}占优",
     "voice": "{an}在{dim}上{diff} 你认哪台",
     "desc": "{an} {win_line}，{bn} 取向不同，按你用车需求选。"},
]
COPY_E = [
    {"title": "{seg}三台{lv1}怎么选", "short": "三台谁更值",
     "voice": "同样{seg} 三台{lv1} 看谁更领先",
     "desc": "{an} {bn} {cn} 三台 {lv1}，{seg} 价位，各有长短，参数见图。"},
    {"title": "{an}{bn}{cn} 对比", "short": "三台对比",
     "voice": "{seg} 这三台{lv1} 哪台更对需求",
     "desc": "三台 {lv1}：{an} {bn} {cn}，{seg} 预算，各有长短，按场景挑。"},
    {"title": "{seg}三台{lv1}谁更值得买", "short": "三台谁更值",
     "voice": "{an}{bn}{cn} 同台 {seg} 你认哪台",
     "desc": "{an} {bn} {cn} 同台 {seg}，核心参数放一起，哪台更符合预算看图。"},
    {"title": "家用{seg} 三台{lv1}怎么挑", "short": "家用三台怎么挑",
     "voice": "三台{lv1} {seg} 各有取向 你认哪台",
     "desc": "家用选 {lv1}，{an} {bn} {cn} 各有取向，优缺点都在卡片上。"},
    {"title": "{seg}级{lv1}三车横评", "short": "三车横评参考",
     "voice": "{seg} 这三台 性价比谁更高",
     "desc": "同样 {seg}，{an} {bn} {cn} 三台横评，配置价格都在图上。"},
    {"win": True, "title": "{win}{diff} 三台里更突出", "short": "三台差异点",
     "voice": "{seg}预算 三台{lv1} {win}更抢眼",
     "desc": "{an} {bn} {cn} 都是 {seg} 级 {lv1}，{win_line}，其余见图。"},
    {"win": True, "title": "{win} 在{dim}上占优", "short": "三台谁占优",
     "voice": "三台{lv1} 对比下来 {win} 优先考虑",
     "desc": "同样 {seg}，{an} {bn} {cn} 同台，{win_line}，取向差异看图。"},
    {"win": True, "title": "{win}{diff} 这台值得先看", "short": "三车横评参考",
     "voice": "{an}{bn}{cn} 差距主要看{dim} {win}更合适",
     "desc": "{an} {bn} {cn} 三台 {lv1}，{win_line}，参数都在卡片上。"},
]
COPY_G = [
    {"win": True, "title": "高端{seg} {an}对{bn}", "short": "高端两车对比",
     "voice": "{an}和{bn} {gap} 高端局你认谁",
     "desc": "{seg} 旗舰，{an} 对上 {bn}，{gap}，{win_line}。"},
    {"title": "{seg}级{lv1}高端怎么选", "short": "高端怎么挑",
     "voice": "高端{seg} {an}和{bn} 差在哪",
     "desc": "{seg} 旗舰对决 {an} {bn}，{gap}，看重品牌还是用料，卡片上对照。"},
]
COPY_C = [
    {"title": "{seg} {an}越级{bn}怎么选", "short": "越级对比怎么挑",
     "voice": "{an}和{bn} {gap} 级别差一档",
     "desc": "{an} 越级对上 {bn}，{seg} {gap}，级别差一档，跨级买值不值看图。"},
    {"title": "差一级 {an}对{bn}怎么挑", "short": "跨级买车参考",
     "voice": "越级对比 {an}对{bn} 怎么挑",
     "desc": "{an} 比 {bn} 高一级，{seg} {gap}，加钱上一级还是退一档，看完对比再说。"},
]
# 话题标签已按同质化整改精简为 2~3 个精准标签（车型/级别/高端），不再堆砌泛大词。

# 默认下周 7 天（2026-11-16 ~ 11-22）；要排别的周用 --start 指定周一
DATES = ["2026-11-%02d" % d for d in range(16, 23)]
WK_LABEL = "下周排期 2026-11-16 ~ 11-22（7 天 21 条）"
WEEKDAY = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
SLOTS = ["07:00", "11:00", "19:00"]

# 特殊槽位（0=07:00, 1=11:00, 2=19:00）
D_SLOTS = {}   # 2026-11-14 用户判定「比后备厢大」这类题材没意义 → 停用 D 榜
               # （原先周三/周五 07:00 放 D 榜，现在自动回落到两车对比）
HIGH_SLOTS = {5, 6}                        # 周六、周日 19:00 放高端
C_SLOTS = {2, 3}                           # 周三、周四 19:00 放「差一级」C


def set_week(start, out_csv=None, out_md=None, label="", img_sub=None):
    """切换到任意一周：start 必须是周一。不给路径时按日期自动命名，避免覆盖已有台账。"""
    global DATES, WK_LABEL, SCHED_NEXT, MD_OUT, IMG_SUB
    d0 = datetime.date.fromisoformat(start)
    if d0.weekday() != 0:
        raise SystemExit("--start 必须是周一：%s 是%s" % (d0, WEEKDAY[d0.weekday()]))
    DATES = [(d0 + datetime.timedelta(days=i)).isoformat() for i in range(7)]
    d1 = d0 + datetime.timedelta(days=6)
    span = "%s至%s" % (DATES[0], d1.strftime("%m-%d"))
    WK_LABEL = "%s排期 %s ~ %s（7 天 21 条）" % (label or "该周", DATES[0], d1.strftime("%m-%d"))
    SCHED_NEXT = out_csv or os.path.join(C.BASE, "02_参数库", "排期台账_%s.csv" % span)
    MD_OUT = out_md or os.path.join(C.BASE, "06_文档", "排期_%s.md" % span)
    IMG_SUB = img_sub or span
    return span


def _hp(r):
    for k in ("最大马力(Ps)", "系统综合马力(Ps)", "电动机总马力(Ps)"):
        v = _num(r.get(k))
        if v:
            return v
    return None


def _ev(r):
    for k in ("CLTC纯电续航里程(km)", "WLTC纯电续航里程(km)", "NEDC纯电续航里程(km)"):
        v = _num(r.get(k))
        if v:
            return v
    return None


def load_master():
    """car -> {file, min, 级别, 厂商, 能源, trims:[原始档位行...]}。

    同车系多档位全部保留；代表档由 diff_ctx 按与卡片相同的选档规则挑出，
    保证文案占优结论与卡片标红用同一档、同一列（铁律口径对齐）。
    """
    cars = {}
    for r in csv.DictReader(open(MASTER, encoding="utf-8-sig")):
        raw = (r.get("price") or "").replace("万", "").strip()
        try:
            p = float(raw)
        except ValueError:
            continue
        c = r.get("car") or ""
        d = cars.get(c)
        if d is None:
            cars[c] = {"file": r.get("file") or "", "min": p, "max": p,
                       "级别": r.get("级别") or "", "厂商": r.get("厂商") or "",
                       "能源": r.get("能源类型") or "",
                       "后备厢": _num(r.get("后备厢容积(L)")), "trims": [r]}
        else:
            d["min"] = min(d["min"], p)
            d["max"] = max(d["max"], p)
            if d.get("后备厢") is None:
                d["后备厢"] = _num(r.get("后备厢容积(L)"))
            d["trims"].append(r)
    return cars


def _pair_pick(rs_a, rs_b):
    """复刻卡片 pair_trims：两车全部档位两两组合，挑总价差最小的一对。"""
    best = None
    for x in rs_a:
        for y in rs_b:
            px, py = _num(x.get("price")), _num(y.get("price"))
            if px is None or py is None:
                continue
            g = abs(px - py)
            if best is None or g < best[0]:
                best = (g, x, y)
    return (best[1], best[2]) if best else (rs_a[0], rs_b[0])


def _trio_pick(names, cars):
    """复刻卡片 trio_pick：锚点=各车最低价的中位价，每车挑离锚最近的一档。"""
    rs = [cars[n]["trims"] for n in names]
    lows = []
    for rows in rs:
        ps = [_num(x.get("price")) for x in rows if _num(x.get("price"))]
        lows.append(min(ps) if ps else None)
    anchor = sorted(x for x in lows if x is not None)[len(lows) // 2]
    out = []
    for rows in rs:
        best, bg = None, 1e9
        for x in rows:
            p = _num(x.get("price"))
            if p is None:
                continue
            g = abs(p - anchor)
            if g < bg:
                best, bg = x, g
        out.append(best or rows[0])
    return out


def _num(s):
    m = re.search(r"\d+(?:\.\d+)?", (s or "").replace(",", ""))
    return float(m.group()) if m else None


def load_pool():
    rows = list(csv.DictReader(open(POOL, encoding="utf-8-sig")))
    return ([r for r in rows if r["类型"] == "两车"],
            [r for r in rows if r["类型"] == "三车"],
            [r for r in rows if r["类型"] == "高端"],
            [r for r in rows if r["类型"] == "中门槛"])


def fmt_wan(p):
    """21.98 -> 22万；10.98 -> 11万"""
    return "%d万" % round(p)


def fmt_gap(diff):
    """0.1 -> 差1千；0.0 -> 同价"""
    k = int(round(diff * 10))
    if k <= 0:
        return "同价"
    if k >= 10:
        return "差%d万" % (k // 10)
    return "差%d千" % k


def tier_of(row):
    """从池记录拿价位段文本，如 '21万'"""
    a = float(row["入门价"].split("/")[0])
    return fmt_wan(a)


def pick_trios(trios, n):
    """按级别轮转，保证 7 条 E 覆盖 7 个不同级别"""
    out, used_lv, used_car = [], set(), set()
    for r in trios:
        if r["级别"] in used_lv:
            continue
        cars = (r["车A"], r["车B"], r["车C"])
        if any(c in used_car for c in cars):
            continue
        out.append(r)
        used_lv.add(r["级别"])
        used_car.update(cars)
        if len(out) >= n:
            break
    # 不够就放宽级别限制
    if len(out) < n:
        for r in trios:
            if r in out:
                continue
            out.append(r)
            if len(out) >= n:
                break
    return out


def pick_pairs(pairs, n):
    out, used_lv, used_car = [], set(), set()
    for r in pairs:
        if r["级别"] in used_lv:
            continue
        if r["车A"] in used_car or r["车B"] in used_car:
            continue
        out.append(r)
        used_lv.add(r["级别"])
        used_car.update((r["车A"], r["车B"]))
        if len(out) >= n:
            break
    if len(out) < n:
        for r in pairs:
            if r in out:
                continue
            if r["车A"] in used_car or r["车B"] in used_car:
                continue
            out.append(r)
            used_car.update((r["车A"], r["车B"]))
            if len(out) >= n:
                break
    return out


def _norm_car(x):
    """去掉动力后缀，用于识别「同一台车的两个版本」"""
    x = x or ""
    for t in ("PHEV", "EV", "DM-i", "DMi", "DM", "EM-i", "EMi", "增程", "插混", "纯电"):
        x = x.replace(t, "")
    return x.strip()


def _same_family(a, b):
    """同车系双胞胎：宝马5系 / i5 这种同平台，参数几乎全平，做对比没看点"""
    na, nb = _norm_car(a), _norm_car(b)
    return bool(na) and bool(nb) and (na == nb or na in nb or nb in na)


def _same_brand(r):
    """是否同品牌：优先用品牌列，列缺失时用车名前两字兜底"""
    ba, bb = (r.get("品牌A") or "").strip(), (r.get("品牌B") or "").strip()
    if ba and bb:
        return ba == bb
    return (r.get("车A") or "")[:2] == (r.get("车B") or "")[:2]


def pick_highs(highs, n):
    """高端对：排除同品牌与同车系双胞胎，跨级别的优先，级别不撞"""
    cand = [r for r in highs
            if not r["备注"]
            and not _same_brand(r)
            and not _same_family(r["车A"], r["车B"])]
    cand.sort(key=lambda r: (0 if "/" in (r["级别"] or "") else 1, -float(r["价差"] or 0)))
    out, used_lv = [], set()
    for r in cand:
        if r["级别"] in used_lv:
            continue
        out.append(r)
        used_lv.add(r["级别"])
        if len(out) >= n:
            break
    for r in cand:                                   # 级别不够时放宽级别
        if len(out) >= n:
            break
        if r not in out:
            out.append(r)
    for r in highs:                                  # 兑底
        if len(out) >= n:
            break
        if r not in out:
            out.append(r)
    return out
    for r in cand:                                   # 级别不够时放宽级别
        if len(out) >= n:
            break
        if r not in out:
            out.append(r)
    for r in highs:                                  # 兑底
        if len(out) >= n:
            break
        if r not in out:
            out.append(r)
    return out


def pick_d(seg, cars):
    """按后备厢容积取该价位段 Top5"""
    lo, hi = [float(x.replace("至", "").replace("万", "")) for x in re.split(r"至", seg.replace("万", ""))]
    cand = [(v["后备厢"], c) for c, v in cars.items() if lo <= v["min"] < hi and v["后备厢"]]
    cand.sort(reverse=True)
    return [c for _, c in cand[:5]]


def pick_c(cars, used, n=2, gap=2.0):
    """C 版式（差一级）：入门价接近但级别不同、不同厂商"""
    names = [c for c in cars if c not in used and c not in BANNED and cars[c]["min"]]
    cands = []
    for a, b in __import__("itertools").combinations(names, 2):
        if cars[a]["级别"] == cars[b]["级别"] or not cars[a]["级别"] or not cars[b]["级别"]:
            continue
        if cars[a]["厂商"] == cars[b]["厂商"]:
            continue
        diff = abs(cars[a]["min"] - cars[b]["min"])
        if diff > gap:
            continue
        low, high = (a, b) if cars[a]["min"] <= cars[b]["min"] else (b, a)
        cands.append((round(diff, 2), low, high))
    cands.sort()
    out, used_car = [], set(used)
    for diff, low, high in cands:
        if low in used_car or high in used_car:
            continue
        out.append({"级别": "%s / %s" % (cars[low]["级别"], cars[high]["级别"]),
                    "车A": low, "车B": high, "车C": "", "价差": diff})
        used_car.update((low, high))
        if len(out) >= n:
            break
    return out


def interleave(rows):
    """按级别交错排列，避免整周都在同一个级别里打转"""
    g = collections.OrderedDict()
    for r in rows:
        g.setdefault((r.get("级别") or "").split(" / ")[0], []).append(r)
    out = []
    while True:
        moved = False
        for lv in list(g.keys()):
            if g[lv]:
                out.append(g[lv].pop(0))
                moved = True
        if not moved:
            break
    return out


def _fam_clash(r, week_fams):
    """这一条里有没有「本周已经用过的车系」（汉L EV / 汉L DM、尚界Z7 / Z7T 算同一车系）"""
    for c in (r.get("车A"), r.get("车B"), r.get("车C")):
        if c and any(_same_family(c, f) for f in week_fams):
            return True
    return False


def _take(cands, state, day_lv, used_car, week_fams=None):
    """取一条：优先「当天级别没重复 + 车没在全周用过 + 车系没在本周出现过」，取不到再逐级放宽"""
    n = len(cands)
    for k in range(n):                                   # 第一轮：严格（含车系）
        i = (state["i"] + k) % n
        r = cands[i]
        lv = (r.get("级别") or "").split(" / ")[0]
        cs = [c for c in (r.get("车A"), r.get("车B"), r.get("车C")) if c]
        if (lv and lv in day_lv) or any(c in used_car for c in cs):
            continue
        if week_fams is not None and _fam_clash(r, week_fams):
            continue
        state["i"] = (i + 1) % n
        if lv:
            day_lv.add(lv)
        used_car.update(cs)
        return r
    for k in range(n):                                   # 第二轮：只避当天级别
        i = (state["i"] + k) % n
        r = cands[i]
        lv = (r.get("级别") or "").split(" / ")[0]
        if lv and lv in day_lv:
            continue
        state["i"] = (i + 1) % n
        if lv:
            day_lv.add(lv)
        used_car.update([c for c in (r.get("车A"), r.get("车B"), r.get("车C")) if c])
        return r
    r = cands[state["i"] % n]                            # 兜底
    state["i"] = (state["i"] + 1) % n
    return r


def brand_of(car, cars):
    v = cars.get(car, {}).get("厂商") or ""
    for suf in ("汽车", "集团", "股份", "有限公司"):
        v = v.replace(suf, "")
    return v or car.split(" ")[0][:4]


_EN_SHORT = {"纯电动": "纯电", "插电式混合动力": "插混", "油电混动": "混动", "增程式": "增程"}


def _es(e):
    return _EN_SHORT.get(e or "", "燃油")


def diff_ctx(cars, a, b, c=""):
    """挑一条最强对比角度，供标题/口播塞真实差异点。

    返回 dim 角度 / win_key 占优车下标(a/b/c) / diff 口语短语 / es 各车能源简称。
    数据缺失就退回「综合 · 互有胜负」，不编参数。
    """
    names = [x for x in (a, b, c) if x]
    info = {n: cars.get(n, {}) for n in names}

    # 选代表档：两车复刻 pair_trims、三车复刻 trio_pick，与卡片出图同一档
    if len(names) == 3:
        reps = dict(zip(names, _trio_pick(names, cars)))
    else:
        ra, rb = _pair_pick(info[names[0]]["trims"], info[names[1]]["trims"])
        reps = {names[0]: ra, names[1]: rb}

    def _val(n, kind):
        r = reps.get(n) or {}
        if kind == "hp":
            return _hp(r)
        if kind == "ev":
            return _ev(r)
        if kind == "boot":
            return _num(r.get("后备厢容积(L)"))
        if kind == "price":
            return _num(r.get("price"))
        return None

    es = [_es((reps[n] or {}).get("能源类型")) for n in names]

    def _pick(kind, thr, unit, label, better="max"):
        vals = [(n, _val(n, kind)) for n in names if _val(n, kind) is not None]
        if len(vals) < 2:
            return None
        nums = [v for _, v in vals]
        if max(nums) - min(nums) < thr:
            return None
        win = max(vals, key=lambda x: x[1]) if better == "max" else min(vals, key=lambda x: x[1])
        lo = min(nums)
        gap_v = int(round(win[1] - lo))
        return {"dim": label, "win_key": win[0], "diff": "%s%d%s" % (
            "大出" if better == "max" else "便宜", gap_v, unit)}

    # 能源形式不同：本身就是看点（跨能源动力/续航不打分，文案也不挑占优方）
    if len(set(es)) > 1:
        return {"dim": "动力形式", "win_key": "", "diff": "一台%s一台%s" % (es[0], es[1]), "es": es}

    hit = (_pick("hp", 10, "匹", "动力") or _pick("ev", 30, "km", "续航")
           or _pick("boot", 80, "L", "空间"))
    if hit:
        hit["es"] = es
        return hit

    # 价位：便宜者占优（价位行卡片只展示不标红，仅作文案看点）
    prices = [(n, _val(n, "price")) for n in names if _val(n, "price") is not None]
    if len(prices) >= 2 and max(p for _, p in prices) - min(p for _, p in prices) >= 0.3:
        win = min(prices, key=lambda x: x[1])
        gap = (max(p for _, p in prices) - win[1])
        unit = "万" if gap >= 1 else "千"
        amt = gap if gap >= 1 else int(round(gap * 10))
        return {"dim": "价位", "win_key": win[0], "diff": "便宜%d%s" % (amt, unit), "es": es}

    return {"dim": "综合", "win_key": "", "diff": "参数互有胜负", "es": es}


def clean_name(name):
    """去掉车名里的点号（大众 ID.4CROZZ → 大众ID4CROZZ），纯给标题/短标题/配音用"""
    return (name or "").replace(".", "")


def clean_tag(v):
    """话题标签清洗：厂商名里的空格必须去掉，否则 `#AITO 问界` 会被空格截断只认前半段；
    中英混排时优先取中文段（AITO 问界 → 问界）。"""
    v = (v or "").strip()
    parts = [p for p in v.split() if p]
    if not parts:
        return ""
    zh = [p for p in parts if re.search(r"[\u4e00-\u9fff]", p)]
    return (zh[0] if zh else parts[-1]).replace(" ", "")


def _strip_punct(s):
    return "".join(ch for ch in (s or "") if ("\u4e00" <= ch <= "\u9fff" or ch.isdigit() or ch.isalpha() or ch == " "))


def compose_copy(mode, idx, ctx, diff=None):
    """按方式与周内序号取一套文案，长度/标点不合规自动回退保底。

    ctx: seg 价位段 / lv 级别 / an bn cn 去点车名 / gap 同价或差X千X万 /
         ba bb bc 品牌 / a b c 原始车名（话题用）。
    diff: diff_ctx 算出的真实差异点（dim/diff/win_key/es），没有就退回综合口径。
    返回 标题 / 短标题 / 配音 / 描述（描述含话题串）。
    """
    lv1 = (ctx.get("lv") or "").split(" / ")[0]
    ctx = dict(ctx); ctx["lv1"] = lv1
    diff = diff or {}
    name_to_disp = {ctx.get("a"): ctx.get("an"), ctx.get("b"): ctx.get("bn"),
                    ctx.get("c"): ctx.get("cn")}
    win = name_to_disp.get(diff.get("win_key", ""), "")
    dim = {"综合": "整体", "动力形式": "能源形式", "价位": "价格"}.get(
        diff.get("dim", "综合"), diff.get("dim", "综合"))
    difftxt = diff.get("diff", "参数互有胜负")
    es = diff.get("es", [])
    ea = es[0] if len(es) > 0 else ""
    eb = es[1] if len(es) > 1 else ""
    ec = es[2] if len(es) > 2 else ""
    ctx.update(win=win, dim=dim, diff=difftxt, ea=ea, eb=eb, ec=ec)

    # 派生占优句：有占优车落到具体结论；无占优车按「能源不同 / 互有胜负」给中性句，不出现「领先方」。
    if win:
        ctx["win_line"] = ("%s %s" % (win, difftxt)) if dim == "价位" \
            else "%s 在%s上%s" % (win, dim, difftxt)
        ctx["win_short"] = win
    elif dim == "动力形式":
        ctx["win_line"] = "一台%s一台%s 取向不同" % (ea, eb or ea)
        ctx["win_short"] = "能源取向"
    else:
        ctx["win_line"] = "参数互有胜负 各有取舍"
        ctx["win_short"] = "互有胜负"

    pool = {"A": COPY_A, "E": COPY_E, "G": COPY_G, "C": COPY_C}[mode]
    need = [p for p in pool if p.get("win")]
    free = [p for p in pool if not p.get("win")]
    # 综合兜底（无占优、非跨能源）：优先选不含 {dim} 维度槽的通用句，避免「整体」空词
    neutral = diff.get("dim") == "综合"
    if win and need:
        tpl = need[idx % len(need)]
    else:
        free_pool = free
        if neutral:
            safe = [p for p in free
                    if "{dim}" not in p.get("voice", "") and "{dim}" not in p.get("desc", "")]
            free_pool = safe or free
        tpl = free_pool[idx % len(free_pool)] if free_pool else pool[idx % len(pool)]
    f = lambda k: tpl[k].format(**ctx)
    # 兜底三元组：标题 / 短标题 / 配音，句式与主池错开，避免兜底后两句雷同
    fb = {
        "A": ("{seg}级{lv1}怎么选", "{seg}两车怎么挑", "这两台{lv1} 优缺点都在卡片上"),
        "E": ("{seg}三台{lv1}怎么选", "三台{lv1}挑哪台", "三台{lv1} 看谁更领先"),
        "G": ("{seg}级{lv1}怎么选", "{seg}高端怎么挑", "高端{seg} 这两台差在哪"),
        "C": ("{seg} 差一级怎么挑", "越级对比怎么挑", "越级对比 这两台怎么挑"),
    }[mode]

    def _fmt(key, obj):
        return _strip_punct(obj[key].format(**ctx))

    def _ok(s):
        return s and "{" not in s and "}" not in s

    title = _fmt("title", tpl)
    if len(title) > 20 or not _ok(title):
        # 含车名模板超长/占位残留：先回退套池内不含车名占位的模板，再退回保底句式
        alt = next((p for p in pool
                    if "{an}" not in p["title"] and "{bn}" not in p["title"] and "{cn}" not in p["title"]), None)
        if alt:
            cand = _fmt("title", alt)
            if len(cand) <= 20 and _ok(cand):
                title = cand
        if len(title) > 20 or not _ok(title):
            title = _strip_punct(fb[0].format(**ctx))
    short = _fmt("short", tpl)
    if not (6 <= len(short) <= 16) or not _ok(short):
        short = _strip_punct(fb[1].format(**ctx))
    voice = f("voice")
    if len(voice) > 30 or not _ok(voice):
        voice = fb[2].format(**ctx)
    if len(voice) > 30 or not _ok(voice):
        voice = ("这两台{lv1} 怎么挑" if mode != "E" else "三台{lv1} 怎么挑").format(**ctx)

    an, bn, cn = ctx["an"], ctx["bn"], ctx.get("cn", "")
    if mode == "E":
        tags = [an, bn, cn]
    elif mode == "G":
        tags = [an, bn, "高端车"]
    else:
        tags = [an, bn, ctx.get("seg", "")]
    tags = [clean_tag(t) for t in tags]
    tags = [t for t in tags if t]
    desc = f("desc") + "\n\n" + " ".join("#" + t for t in tags)
    return {"标题": title, "短标题": short, "配音": voice, "描述": desc}


def rec_for(mode, cars, row=None, extra=None):
    """构造一条台账记录"""
    r = collections.OrderedDict()
    r["周次"] = WK_LABEL
    r["日期"] = extra["日期"]
    r["星期"] = extra["星期"]
    r["时点"] = extra["时点"]
    r["编号"] = extra["编号"]
    r["对比方式"] = mode
    r["高端"] = "否"
    r["BGM"] = ""
    return r


def _brand_key(car, carmap):
    """品牌识别用：有厂商列用厂商，没有就取车名前两个字（宝马7系 / 宝马i7 都归「宝马」）"""
    v = (carmap.get(car, {}).get("厂商") or "").strip()
    for suf in ("汽车", "集团", "股份", "有限公司"):
        v = v.replace(suf, "")
    if v:
        return v
    return (car or "")[:2]


def _brands_differ(cars_list, carmap):
    """同一组车里品牌不能撞（奥迪A8+宝马7系+宝马i7 这种要剔掉）"""
    br = [_brand_key(c, carmap) for c in cars_list if c]
    return len(set(br)) == len(br)


def _no_family_clash(cars_list):
    """同车系双胞胎（魏牌高山 / 魏牌高山PHEV）不能同框"""
    cs = [c for c in cars_list if c]
    for i in range(len(cs)):
        for j in range(i + 1, len(cs)):
            if _same_family(cs[i], cs[j]):
                return False
    return True


def _energy_class(car, carmap):
    """能源归四类：BEV 纯电 / PHEV 插混 / REEV 增程 / ICE 燃油·混动；跨类不互比动力续航。"""
    e = (carmap.get(car, {}).get("能源") or "")
    if "纯电" in e and "插" not in e and "增程" not in e:
        return "BEV"
    if "插" in e:
        return "PHEV"
    if "增程" in e:
        return "REEV"
    return "ICE"


def _same_energy(r, carmap):
    cs = [r.get(k) for k in ("车A", "车B", "车C") if r.get(k)]
    return len({_energy_class(c, carmap) for c in cs}) == 1


def _group_ok(r, carmap):
    cs = [r.get(k) for k in ("车A", "车B", "车C")]
    if any(c in BANNED for c in cs if c):          # 处罚过的车本期不排
        return False
    if not all(c in carmap for c in cs if c):      # 池子里有总表没收录的车 → 出不了图，直接剔掉
        return False
    return _brands_differ(cs, carmap) and _no_family_clash(cs)


def _data_ok(rows, carmap):
    """两台车都得在车型配置总表里，否则出图时取不到参数（路虎卫士/途锐这种）"""
    return [r for r in rows
            if all(c in carmap for c in (r.get("车A"), r.get("车B"), r.get("车C")) if c)]


def build(pairs, trios, highs, mids, cars):
    rows = []
    # 高端车只在高端槽出现，避免两车槽又抓到一台、把高端条数冲成 3 条
    high_cars = set()
    for r in highs + mids:
        high_cars.update([r["车A"], r["车B"]])

    # 1) 三车先定：一周 7 条、7 个不同级别（同一级别不在一周里重复）
    trios_ok = [r for r in trios if _group_ok(r, cars)]
    # 同能源组合优先入选；混搭组合只在同能源候选不足时兜底（跨能源动力/续航不在卡片上互比）
    trios_ok.sort(key=lambda r: 0 if _same_energy(r, cars) else 1)
    trios_head = pick_trios(interleave(trios_ok), 7)
    e_sel = trios_head[:len(DATES)]
    e_cars = {c for r in e_sel for c in (r["车A"], r["车B"], r["车C"]) if c}

    # 2) 双槽：周六 19:00 旗舰（≥60 万）+ 周日 19:00 中门槛（40–60 万）
    #    避开当天 11:00 三车已占的级别，也避开三车里已出现的车
    def _hi_cand(lst, di):
        lv = (e_sel[di].get("级别") or "").split(" / ")[0] if di < len(e_sel) else ""
        cand = [r for r in lst
                if not any(c in e_cars for c in (r["车A"], r["车B"], r["车C"]) if c)
                and not any(c in BANNED for c in (r["车A"], r["车B"], r["车C"]) if c)
                and (r.get("级别") or "").split(" / ")[0] != lv]
        return cand or lst

    highs_sel = pick_highs(_hi_cand(_data_ok(highs, cars), min(HIGH_SLOTS)), 1) if highs else []
    mids_sel = pick_highs(_hi_cand(_data_ok(mids, cars), max(HIGH_SLOTS)), 1) if mids else []

    used_car = set(e_cars)
    for r in highs_sel + mids_sel:
        used_car.update([c for c in (r["车A"], r["车B"], r["车C"]) if c])

    # 3) 两车/差一级：剔掉本周已占的车、高端车，并按级别交错排版
    pairs_sel = interleave([r for r in pairs
                            if _group_ok(r, cars)
                            and not any(c in used_car for c in (r["车A"], r["车B"], r["车C"]) if c)
                            and not any(c in high_cars for c in (r["车A"], r["车B"], r["车C"]) if c)])
    trios_sel = trios_head + [r for r in interleave(trios_ok) if r not in trios_head]
    c_sel = pick_c(cars, used_car, 8)
    st_p, st_t, st_h, st_c = {"i": 0}, {"i": 0}, {"i": 0}, {"i": 0}
    # 本周已经占掉的车系（三车先占，两车/C 再避让，避免汉L EV / 汉L DM 这种同车系重复）
    week_fams = [_norm_car(c) for r in e_sel
                 for c in (r["车A"], r["车B"], r["车C"]) if c]
    no = 14600
    copy_idx = {"A": 0, "E": 0, "G": 0, "C": 0}   # 各方式文案套池轮换计数
    for di, date in enumerate(DATES):
        day_lv = set()
        e_row = e_sel[di] if di < len(e_sel) else None
        if e_row and e_row.get("级别"):
            day_lv.add(e_row["级别"])       # 当天 11:00 的级别先占住，两车槽避让
        for si, tm in enumerate(SLOTS):
            no += 1
            base = collections.OrderedDict()
            base["周次"] = WK_LABEL
            base["日期"] = date
            base["星期"] = WEEKDAY[di]
            base["时点"] = tm
            base["编号"] = str(no)
            base["热度"] = "—"

            if si == 1:                              # 11:00 固定 E 三车
                row = e_row or _take(trios_sel, st_t, day_lv, used_car, week_fams)
                seg = tier_of(row)
                lv = row["级别"]
                a, b, c = row["车A"], row["车B"], row["车C"]
                ba, bb, bc = brand_of(a, cars), brand_of(b, cars), brand_of(c, cars)
                an, bn, cn = clean_name(a), clean_name(b), clean_name(c)
                ci = copy_idx["E"]; copy_idx["E"] += 1
                cp = compose_copy("E", ci, {"seg": seg, "lv": lv, "an": an, "bn": bn, "cn": cn,
                                            "gap": "同价", "ba": ba, "bb": bb, "bc": bc,
                                            "a": a, "b": b, "c": c},
                                   diff=diff_ctx(cars, a, b, c))
                base.update({"对比方式": "E", "车A": a, "车B": b, "车C": c,
                             "品牌A": ba, "品牌B": bb, "品牌C": bc,
                             "级别": lv, "价差": "—",
                             "标题": cp["标题"], "短标题": cp["短标题"],
                             "配音": cp["配音"], "描述": cp["描述"],
                             "素材A": cars.get(a, {}).get("file", ""),
                             "素材B": cars.get(b, {}).get("file", ""),
                             "素材C": cars.get(c, {}).get("file", ""),
                             "成图": "%s_%s_E_%svs%svs%s.png" % (date[5:], tm.replace(":", ""), a, b, c),
                             "视频文件名": "%s_%s_E_%s_8s.mp4" % (date, tm.replace(":", ""), (base.get("短标题") or "三台对比")),
                             "状态": "待生产", "高端": "否", "BGM": ""})

            elif si == 0 and di in D_SLOTS:          # D 榜
                seg = D_SLOTS[di]
                top = pick_d(seg, cars)
                base.update({"对比方式": "D", "车A": "%s 按后备厢" % seg, "车B": "Top5", "车C": "",
                             "品牌A": "", "品牌B": "", "品牌C": "", "级别": "%s→后备厢" % seg, "价差": "—",
                             "标题": "%s 后备厢Top5" % seg,
                             "短标题": "%s后备厢排行" % seg,
                             "配音": "%s 谁的后备厢最大" % seg,
                             "描述": "%s 这个价位，后备厢最大的五台车，第一名你猜到了吗？\n\n#后备厢 #%s #车型排行 #买车怎么选 #空间 #SUV #轿车 #汽车知识" % (seg, seg),
                             "素材A": "", "素材B": "", "素材C": "",
                             "成图": "%s_%s_D_%s_后备厢.png" % (date[5:], tm.replace(":", ""), seg),
                             "视频文件名": "%s_%s_D_%s后备厢排行_8s.mp4" % (date, tm.replace(":", ""), seg),
                             "状态": "待生产", "高端": "否", "BGM": ""})

            elif si == 2 and di in HIGH_SLOTS and (highs_sel or mids_sel):
                # 周六 19:00 = 旗舰（≥60 万），周日 19:00 = 中门槛（40–60 万）
                _sel = highs_sel if di == min(HIGH_SLOTS) else mids_sel
                if not _sel:
                    _sel = highs_sel or mids_sel
                row = _sel[0]
                _cs = [c for c in (row["车A"], row["车B"]) if c]
                used_car.update(_cs)
                _lv = (row["级别"] or "").split(" / ")[0]
                if _lv:
                    day_lv.add(_lv)
                a, b = row["车A"], row["车B"]
                diff = float(row["价差"])
                gap = fmt_gap(diff)
                lv = row["级别"]
                seg = tier_of(row)
                # 文案里的车名去掉 "ID.4CROZZ" 这类点号，避免标题/短标题踩「禁标点」校验
                an, bn = clean_name(a), clean_name(b)
                ba, bb = brand_of(a, cars), brand_of(b, cars)
                ci = copy_idx["G"]; copy_idx["G"] += 1
                cp = compose_copy("G", ci, {"seg": seg, "lv": lv, "an": an, "bn": bn, "gap": gap,
                                            "ba": ba, "bb": bb, "a": a, "b": b},
                                   diff=diff_ctx(cars, a, b))
                base.update({"对比方式": "G", "车A": a, "车B": b, "车C": "",
                             "品牌A": ba, "品牌B": bb, "品牌C": "",
                             "级别": lv, "价差": "%.2f万" % diff,
                             "标题": cp["标题"], "短标题": cp["短标题"],
                             "配音": cp["配音"], "描述": cp["描述"],
                             "素材A": cars.get(a, {}).get("file", ""),
                             "素材B": cars.get(b, {}).get("file", ""),
                             "素材C": "",
                             "成图": "%s_%s_G_%svs%s.png" % (date[5:], tm.replace(":", ""), a, b),
                             "视频文件名": "%s_%s_G_%s_8s.mp4" % (date, tm.replace(":", ""), base.get("短标题") or "高端对比"),
                             "状态": "待生产",
                             "高端": "是" if row.get("类型") == "高端" else "中",
                             "BGM": HIGH_BGM})

            elif si == 2 and di in C_SLOTS and c_sel:   # 「差一级」C 版式
                row = _take(c_sel, st_c, day_lv, used_car, week_fams)
                a, b = row["车A"], row["车B"]
                diff = float(row["价差"])
                gap = fmt_gap(diff)
                lv = row["级别"]
                seg = fmt_wan(cars[a]["min"])
                an, bn = clean_name(a), clean_name(b)
                ba, bb = brand_of(a, cars), brand_of(b, cars)
                ci = copy_idx["C"]; copy_idx["C"] += 1
                cp = compose_copy("C", ci, {"seg": seg, "lv": lv, "an": an, "bn": bn, "gap": gap,
                                            "ba": ba, "bb": bb, "a": a, "b": b},
                                   diff=diff_ctx(cars, a, b))
                base.update({"对比方式": "C", "车A": a, "车B": b, "车C": "",
                             "品牌A": ba, "品牌B": bb, "品牌C": "",
                             "级别": lv, "价差": "%.2f万" % diff,
                             "标题": cp["标题"], "短标题": cp["短标题"],
                             "配音": cp["配音"], "描述": cp["描述"],
                             "素材A": cars.get(a, {}).get("file", ""),
                             "素材B": cars.get(b, {}).get("file", ""),
                             "素材C": "",
                             "成图": "%s_%s_C_%svs%s.png" % (date[5:], tm.replace(":", ""), a, b),
                             "视频文件名": "%s_%s_C_%s_8s.mp4" % (date, tm.replace(":", ""), base.get("短标题") or "差一级"),
                             "状态": "待生产", "高端": "否", "BGM": ""})

            else:                                     # 两车
                row = _take(pairs_sel, st_p, day_lv, used_car, week_fams)
                a, b = row["车A"], row["车B"]
                diff = float(row["价差"])
                gap = fmt_gap(diff)
                lv = row["级别"]
                seg = tier_of(row)
                cross = row["备注"] == "跨级别"
                mode = "C" if cross else "A"
                an, bn = clean_name(a), clean_name(b)
                ba, bb = brand_of(a, cars), brand_of(b, cars)
                ci = copy_idx[mode]; copy_idx[mode] += 1
                cp = compose_copy(mode, ci, {"seg": seg, "lv": lv, "an": an, "bn": bn, "gap": gap,
                                            "ba": ba, "bb": bb, "a": a, "b": b},
                                   diff=diff_ctx(cars, a, b))
                base.update({"对比方式": mode, "车A": a, "车B": b, "车C": "",
                             "品牌A": ba, "品牌B": bb, "品牌C": "",
                             "级别": lv, "价差": "%.2f万" % diff,
                             "标题": cp["标题"], "短标题": cp["短标题"],
                             "配音": cp["配音"], "描述": cp["描述"],
                             "素材A": cars.get(a, {}).get("file", ""),
                             "素材B": cars.get(b, {}).get("file", ""),
                             "素材C": "",
                             "成图": "%s_%s_%s_%svs%s.png" % (date[5:], tm.replace(":", ""), mode, a, b),
                             "视频文件名": "%s_%s_%s_%s_8s.mp4" % (date, tm.replace(":", ""), mode, base.get("短标题") or "对比"),
                             "状态": "待生产", "高端": "否", "BGM": ""})
            # 成片名统一用最终短标题（update 之后再算，否则取到空值）；短标题去空格，
            # 与落盘文件名口径一致（compose_one 的 theme 同样去空格），否则清单按台账名找不到成片/封面
            base["视频文件名"] = "%s_%s_%s_%s_8s.mp4" % (
                base["日期"], base["时点"].replace(":", ""), base["对比方式"], base["短标题"].replace(" ", ""))
            # 任一台入门价 ≥60 万 → 这条属于高端题材，BGM 固定「无人扶我青云志」
            hi_cars = [c for c in (base.get("车A"), base.get("车B"), base.get("车C"))
                       if c and c in cars and cars[c].get("min", 0) >= 60]
            if hi_cars and base["高端"] != "中":
                base["高端"] = "是"
                base["BGM"] = HIGH_BGM
            for c in (base.get("车A"), base.get("车B"), base.get("车C")):
                if c:
                    week_fams.append(_norm_car(c))
            rows.append(base)
    return rows


def validate(rows):
    probs = []
    for r in rows:
        k = "%s %s %s" % (r["日期"], r["时点"], r["对比方式"])
        if len(r["标题"]) > 20:
            probs.append("%s 标题超20字(%d): %s" % (k, len(r["标题"]), r["标题"]))
        bad = [ch for ch in r["标题"] if not ("\u4e00" <= ch <= "\u9fff" or ch.isdigit() or ch.isalpha() or ch == " ")]
        if bad:
            probs.append("%s 标题含标点: %s" % (k, "".join(bad)))
        if not (6 <= len(r["短标题"]) <= 16):
            probs.append("%s 短标题%d字超范围: %s" % (k, len(r["短标题"]), r["短标题"]))
        bad = [ch for ch in r["短标题"] if not ("\u4e00" <= ch <= "\u9fff" or ch.isdigit() or ch.isalpha() or ch == " ")]
        if bad:
            probs.append("%s 短标题含标点: %s" % (k, "".join(bad)))
        if len(r["配音"]) > 30:
            probs.append("%s 配音%d字超30: %s" % (k, len(r["配音"]), r["配音"]))
        if re.search(r"\d+\.\d+\s*万", r["配音"]):
            probs.append("%s 配音含小数价格: %s" % (k, r["配音"]))
        n = len([t for t in r["描述"].split("#")[1:] if t.strip()])
        if not (2 <= n <= 3):
            probs.append("%s 描述话题%d个(要求2~3)" % (k, n))
    return probs


# 老链路反复出现的套话，同周命中过多即判同质
BOILER = ["摆一起", "对上", "同台", "逐项", "心里有数", "不吹不黑", "放一起", "对上号"]


def _norm_text(s):
    return re.sub(r"\s+", "", s or "")


def similarity_check(rows):
    """同周文案相似度自检：抓标题重复/前缀扎堆、配音首尾扎堆、套话频次、标签重复。"""
    probs = []

    title_map = collections.defaultdict(list)
    for r in rows:
        title_map[_norm_text(r["标题"])].append(r)
    for t, rs in title_map.items():
        if len(rs) > 1:
            probs.append("标题重复 %d 条: %s" % (len(rs), t))

    pref = collections.defaultdict(list)
    for r in rows:
        n = _norm_text(r["标题"])
        if len(n) >= 6:
            pref[n[:6]].append(n)
    for p, ns in pref.items():
        if len(ns) >= 3:
            probs.append("标题前缀扎堆(%d条): %s…" % (len(ns), p))

    head = collections.Counter(_norm_text(r["配音"])[:4] for r in rows if _norm_text(r["配音"]))
    tail = collections.Counter(_norm_text(r["配音"])[-4:] for r in rows if len(_norm_text(r["配音"])) >= 4)
    for h, n in head.items():
        if n >= 3:
            probs.append("配音开头扎堆(%d条): %s…" % (n, h))
    for t, n in tail.items():
        if n >= 3:
            probs.append("配音结尾扎堆(%d条): …%s" % (n, t))

    for w in BOILER:
        hits = [r for r in rows if w in r["描述"]]
        if len(hits) >= 3:
            probs.append("套话「%s」出现%d条" % (w, len(hits)))

    tag_map = collections.defaultdict(int)
    for r in rows:
        for t in r["描述"].split("#")[1:]:
            t = t.strip()
            if t:
                tag_map[t] += 1
    for t, n in tag_map.items():
        if n > 2:
            probs.append("话题标签重复 %d 次: #%s" % (n, t))

    return probs


def main():
    ap = argparse.ArgumentParser(description="生成某周排期（默认下周）")
    ap.add_argument("--dry", action="store_true", help="不写台账，只打印")
    ap.add_argument("--start", help="该周周一，YYYY-MM-DD；不给则沿用默认下周 2026-11-16")
    ap.add_argument("--out", help="台账 CSV 路径；不给则按日期自动命名")
    ap.add_argument("--md", help="MD 输出路径；不给则按日期自动命名")
    ap.add_argument("--label", default="", help="周次标签，如 下下周")
    ap.add_argument("--imgdir", help="成图目录名（相对 03_对比方案），如 下下周_2026-11-30至12-06")
    a = ap.parse_args()
    if a.start:
        span = set_week(a.start, a.out, a.md, a.label, a.imgdir)
        print("目标周：%s（%s）" % (WK_LABEL, span))
        print("台账：%s" % SCHED_NEXT)
        print("文档：%s" % MD_OUT)
        print("成图目录：03_对比方案\\%s\n" % IMG_SUB)

    cars = load_master()
    pairs, trios, highs, mids = load_pool()
    rows = build(pairs, trios, highs, mids, cars)
    probs = validate(rows) + similarity_check(rows)

    cnt = collections.Counter(r["对比方式"] for r in rows)
    print("生成 %d 条：E %d｜A %d｜C %d｜D %d｜G(高端) %d" % (
        len(rows), cnt["E"], cnt["A"], cnt["C"], cnt["D"], cnt["G"]))
    print("旗舰条 %d｜中门槛条 %d（BGM=%s）" % (
        sum(1 for r in rows if r["高端"] == "是"),
        sum(1 for r in rows if r["高端"] == "中"), HIGH_BGM))
    for di in range(7):
        day = [r for r in rows if r["日期"] == DATES[di]]
        modes = [r["对比方式"] for r in day]
        ok = "E" in modes and any(m in ("A", "C", "G") for m in modes)
        print("  %s %s %s %s" % (DATES[di], WEEKDAY[di], " ".join(modes), "OK" if ok else "!!! 缺三车或两车"))
    print("文案问题 %d 项" % len(probs))
    for p in probs:
        print("  ! " + p)

    if a.dry:
        print("\n--dry：不写台账")
        return
    if probs:
        print("\n文案问题未清零，已中止写入（先修模板再加 --force 也不写）")
        return

    if os.path.exists(SCHED_NEXT):
        bak = SCHED_NEXT.replace(".csv", "_旧_%s.csv" % datetime.datetime.now().strftime("%Y%m%d_%H%M"))
        shutil.copy2(SCHED_NEXT, bak)
        print("旧台账已备份：%s" % os.path.basename(bak))
    fields = list(rows[0].keys())
    with open(SCHED_NEXT, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print("已写台账：%s（%d 列 %d 行）" % (SCHED_NEXT, len(fields), len(rows)))

    py = sys.executable
    rc = subprocess.call([py, os.path.join(_HERE, "render_sched_md.py"),
                          "--sched", SCHED_NEXT, "--md", MD_OUT,
                          "--title", WK_LABEL.replace("（7 天 21 条）", ""),
                          "--imgdir", IMG_SUB])
    print("render_sched_md exit=%d" % rc)


if __name__ == "__main__":
    main()
