# -*- coding: utf-8 -*-
"""口播与发布描述：一个形态一套说话方式。

为什么单独成文件
----------------
13 条片子如果都念「第1，X，数值。第2，Y，数值。完整榜单见图」，视频号会判同质化。
所以这里不做通用模板，而是**每个形态注册一个专属钩子**：开头第一句必须带
这个形态独有的叙事角度（反差 / 算钱 / 提问 / 解密 / 损失感），开头词互不复用。

硬约束
------
片子不超过 10 秒 → 口播不超过 40 字（SAMI 实测约 4.6 字/秒，40 字 ≈ 8.7 秒）。
`_fit()` 在句号处收口，宁短不多；返回后由 video_kit 再核一次真实时长。

加形态
------
写完 hook 用 `@hook("form_id")` 注册；不注册就走 `_fallback()`，不会报错。
"""
import re

# 口播字数上限（对应 10 秒片长）
HOOK_MAX = 40

HOOKS = {}

# 每个形态自己的话题标签，避免 13 条挂同一串 hashtag
TAGS = {
    "recall_rank": ["#汽车召回", "#买车避坑"],
    "energy_compare": ["#电车电耗", "#用车成本"],
    "brand_sales": ["#汽车销量", "#新能源车"],
    "segment_rank": ["#细分市场", "#怎么选车"],
    "export_brand": ["#汽车出口", "#中国车出海"],
    "group_compare": ["#比亚迪", "#吉利", "#品牌布局"],
    "credit_compare": ["#双积分", "#新能源积分"],
    "used_value": ["#保值率", "#二手车"],
    "industry_brief": ["#车市快讯", "#行业观察"],
    "corp_revenue": ["#车企财报", "#赚钱"],
    "group_series": ["#比亚迪销量", "#月度数据"],
    "region_export": ["#汽车出口", "#卖到哪"],
}

# 描述里的"看图看什么"，按版式分化
VIEW = {
    "rank": "完整排名看图",
    "rank2": "三格明细看图",
    "epair": "七项参数逐条看图",
    "credit": "两边明细和图底结论看图",
    "gpair": "四个品牌格看图",
    "gtree": "品牌树看图",
    "bar": "条长看营收差距",
    "series": "三条柱看走势",
    "brief": "六条快讯看图",
}


def hook(form_id):
    def deco(fn):
        HOOKS[form_id] = fn
        return fn
    return deco


# ---------------- 取值工具 ----------------
def _num(s):
    m = re.search(r"-?\d+(?:\.\d+)?", str(s or "").replace(",", ""))
    return float(m.group()) if m else None


def _wan(s):
    """196,494 → 19.6万；422914 → 42.3万；不足一万原样。"""
    n = _num(s)
    if n is None:
        return str(s or "").strip()
    if abs(n) >= 10000:
        return "%.1f万" % (n / 10000.0)
    return ("%d" % n) if n == int(n) else ("%.1f" % n)


def _qty(raw):
    """"0.78万" → "7800 台"；"5.5万" → "5.5 万辆"；"186,704" → "18.7 万辆"。"""
    t = str(raw or "").strip()
    n = _num(t)
    if n is None:
        return t
    if "万" in t:
        return ("%d 台" % round(n * 10000)) if n < 1 else ("%.1f 万辆" % n)
    if n >= 10000:
        return "%.1f 万辆" % (n / 10000.0)
    return "%d 台" % round(n)


def _kv(d, key):
    for row in (d or {}).get("rows") or []:
        if row and row[0] == key:
            return str(row[1])
    return ""


def _short(name):
    """比亚迪汽车工业有限公司 → 比亚迪；奇瑞汽车 → 奇瑞；一汽-大众汽车有限公司 → 一汽-大众。"""
    s = re.sub(r"[（(][^）)]*[)）]", "", str(name or ""))
    s = re.sub(r"(汽车工业|汽车制造|汽车|投资|控股|集团|股份|有限公司|公司)+$", "", s)
    return s.strip() or str(name or "")


def _brand_of(row):
    """榜单行 → 口语名字。

    "斯巴鲁 森林人/力狮" → 斯巴鲁（先按空格切品牌，再谈车型）
    "Model Y" / "ZEEKR 009"  → 整串（型号自带空格，不能切）
    """
    t = (row.get("title") or "").strip()
    if " " in t:
        head, rest = t.split(" ", 1)
        if re.fullmatch(r"[A-Za-z0-9.\- ]+", rest.strip()):
            return t                      # Model Y 这类型号整体保留
        return head.strip()
    for sep in ("、", "/"):
        if sep in t:
            return t.split(sep, 1)[0].strip()
    return t


def _top(rec, i=0):
    rows = rec.get("rows") or []
    return rows[i] if i < len(rows) else None


def _model(d, drop_brand=True):
    """left/right 的车型名：比亚迪汉EV → 汉EV；大众与众09 → 与众09。"""
    m = (d or {}).get("model") or (d or {}).get("car") or ""
    if drop_brand:
        for b in ("比亚迪", "大众安徽", "大众"):
            if m.startswith(b):
                return m[len(b):].strip()
    return m


def _corp(d):
    """credit 的厂名：corp 可能被截断（一汽-大），优先用 brand 清洗。"""
    b = _short((d or {}).get("brand"))
    name = (d or {}).get("corp") or ""
    return b if (b and len(name) < len(b)) else (name or b)


def _fit(t):
    """压到 HOOK_MAX 字以内，优先在句号/叹号/问号处收口。"""
    t = re.sub(r"[ 　]+", " ", (t or "").strip())
    if len(t) <= HOOK_MAX:
        return t
    cut = t[:HOOK_MAX]
    for mark in ("。", "！", "？"):
        i = cut.rfind(mark)
        if i >= 16:
            return cut[: i + 1]
    i = cut.rfind("，")
    if i >= 16:
        return cut[:i] + "。"
    return cut.rstrip("，,。") + "。"


# ---------------- 各形态钩子 ----------------
@hook("recall_rank")
def _recall(rec):
    r0 = _top(rec)
    if not r0:
        return None
    others = [_brand_of(r) for r in (rec.get("rows") or [])[1:3]]
    tail = ("%s 紧随其后。" % "、".join([o for o in others if o])) if others else ""
    # 反差：召回量最大的经常不是热门新势力
    return "召回最多的不是新势力，是%s，一次 %s。%s" % (
        _brand_of(r0), _qty((r0.get("vals") or [""])[0]), tail)


@hook("energy_compare")
def _energy(rec):
    L, R = rec.get("left") or {}, rec.get("right") or {}
    e1, e2 = _num(_kv(L, "百公里电耗")), _num(_kv(R, "百公里电耗"))
    if not (e1 and e2):
        return None
    p1, p2 = _num(_kv(L, "指导价")), _num(_kv(R, "指导价"))
    gap_y = int(round(abs(e2 - e1) * 20000 / 100.0 * 0.6 / 10.0) * 10)  # 6 毛一度、年跑 2 万公里
    lo, hi = (L, R) if e1 < e2 else (R, L)
    head = ("两台 %s 万" % ("%.2f" % p1)) if (p1 and p2 and abs(p1 - p2) <= 0.2) else _short(lo.get("brand"))
    return "%s，电耗 %.1f 对 %.1f 度，一年电费差 %d 块。" % (
        head, min(e1, e2), max(e1, e2), gap_y)


@hook("brand_sales")
def _brand(rec):
    rows = rec.get("rows") or []
    if not rows:
        return None
    cand = [(r, _num((r.get("vals") or ["", ""])[2])) for r in rows[1:]]
    cand = [(r, v) for r, v in cand if v is not None]
    if not cand:
        return None
    surge, mv = max(cand, key=lambda x: x[1])
    if mv < 40:            # 变化不够猛就不当钩子
        return None
    return "第一还是%s，但刺激的是%s：上月 %s，这个月 %s。" % (
        _brand_of(rows[0]), _brand_of(surge),
        _qty((surge.get("vals") or ["", ""])[1]), _qty((surge.get("vals") or [""])[0]))


@hook("segment_rank")
def _segment(rec):
    r0, r2 = _top(rec), _top(rec, 2)
    if not r0:
        return None
    name = (r0.get("title") or "").replace(" ", "")
    tail = ("%s 也挤到 %s。" % ((r2.get("title") or "").replace(" ", ""),
                                (r2.get("vals") or [""])[0])) if r2 else ""
    return "最挤的格子是%s，%s在售。%s" % (name, (r0.get("vals") or [""])[0], tail)


@hook("export_brand")
def _export(rec):
    r0, r1 = _top(rec), _top(rec, 1)
    if not r0:
        return None
    brand = _short(_brand_of(r0))
    rival = _short(_brand_of(r1)) if r1 else ""
    # 反差：出口冠军常被误认成国内销冠
    if "比亚迪" not in brand and rival:
        return "出口最多的不是比亚迪，是%s %s，比亚迪只 %s。" % (
            brand, _qty((r0.get("vals") or [""])[0]), _qty((r1.get("vals") or [""])[0]))
    return "出口第一是%s %s，占榜内 %s。%s 跟在后面。" % (
        brand, _qty((r0.get("vals") or [""])[0]),
        (r0.get("vals") or ["", ""])[1], rival)


@hook("group_compare")
def _group(rec):
    if rec.get("版式") == "gtree":
        bs = rec.get("品牌们") or []
        names = [(_short(b[0]) if isinstance(b, (list, tuple)) else _short(b)) for b in bs]
        tot = sum((b[1] if isinstance(b, (list, tuple)) and len(b) > 1 else 0) for b in bs)
        mid = "、".join(names[1:-1])
        return "一个集团 %d 个品牌 %d 款车，从%s铺到%s%s。" % (
            len(names), tot, names[0] if names else "",
            names[-1] if names else "",
            ("，中间夹着" + mid) if mid else "")
    L, R = rec.get("left") or {}, rec.get("right") or {}
    a, b = L.get("total"), R.get("total")
    if not (a and b):
        return None
    big, small = (L, R) if a > b else (R, L)
    nb = abs((L.get("nbrand") or 0) - (R.get("nbrand") or 0))
    return "车海战术谁更狠？%s %d 款对%s %d 款，%s还多 %d 个品牌。" % (
        _short(big.get("group")), big["total"], _short(small.get("group")), small["total"],
        _short(small.get("group")), nb)


@hook("credit_compare")
def _credit(rec):
    L, R = rec.get("left") or {}, rec.get("right") or {}
    if not (L.get("big") and R.get("big")):
        return None
    return "攒得最狠是%s %s，%s欠 %s。欠的必须买分。" % (
        _corp(L), L["big"].lstrip("+"), _corp(R), R["big"].lstrip("-"))


@hook("used_value")
def _value(rec):
    rows = rec.get("rows") or []
    if len(rows) < 2:
        return None
    h = _num((rows[0].get("vals") or [""])[0])
    l = _num((rows[-1].get("vals") or [""])[0])
    if not (h and l):
        return None
    return "开一年，%s 值 %.1f%%，%s 只 %.1f%%，差近 %.0f 点。" % (
        _brand_of(rows[0]), h, _brand_of(rows[-1]), l, h - l)


@hook("industry_brief")
def _brief(rec):
    rows = rec.get("rows") or []
    pick = None
    for r in rows:                       # 优先挑带走势的那条当钩子
        if re.search(r"批发|新高|首次|涨|跌|回落", r.get("title", "")):
            pick = r
            break
    pick = pick or (rows[0] if rows else None)
    if not pick:
        return None
    title = re.sub(r"(\d+)\.[0-9]+", r"\1", pick.get("title") or "").strip("。")
    body = pick.get("body") or ""
    m = re.search(r"同比 ?([-+]\d+(?:\.\d+)?)%", body)
    if m:
        v = float(m.group(1))
        turn = ("可累计还跌 %.1f%%。" % abs(v)) if v < 0 else ("可累计还涨 %.1f%%。" % v)
    else:
        turn = ""
    # 把数字提到句首，避免三条片子都从"比亚迪"开头
    q = re.search(r"(\d+(?:\.\d+)?) ?(万辆|万台|万)", title)
    if q:
        num = q.group(1) + " " + q.group(2).replace("台", "辆")
        rest = (title[:q.start()] + title[q.end():]).strip()
        high = re.search(r"创(\S{0,4})新高", body)
        high = ("创%s新高" % high.group(1)) if high else ""
        return "%s，%s%s。%s" % (num, rest, high, turn)
    return "%s。%s" % (title, turn)


@hook("corp_revenue")
def _revenue(rec):
    rows = rec.get("rows") or []
    if len(rows) < 2:
        return None
    top = max(rows, key=lambda r: r.get("value") or 0)
    both = [r for r in rows
            if (_num((r.get("vals") or [""])[1]) or -1) > 0
            and (_num((r.get("vals") or ["", "", ""])[2]) or -1) > 0]
    if not both or both[0] is top:
        return None
    win = both[0]
    yoy = _num((top.get("vals") or ["", "", ""])[1])
    ratio = (win.get("value") or 0) / (top.get("value") or 1)
    neg = ("跌 %.0f%%" % abs(yoy)) if (yoy is not None and yoy < 0) else ("涨 %.0f%%" % (yoy or 0))
    return "%s卖最多，净利%s；%s营收仅它 %.0f%%，却是唯一双增的。" % (
        _short(top.get("name")), neg, _short(win.get("name")), ratio * 100)


@hook("group_series")
def _series(rec):
    xs = rec.get("xs") or []
    ser = rec.get("series") or []
    if len(xs) < 2 or not ser:
        return None
    vals = ser[0][1]
    a, b = vals[0], vals[-1]
    if not (a and b):
        return None
    return "%s批发 %s，%s %s，%d 个月涨 %.1f 倍。" % (
        xs[0].replace("月", " 月"), _qty(a), xs[-1].replace("月", " 月"), _qty(b), len(vals) - 1, b / a - 1)


@hook("region_export")
def _region(rec):
    r0 = _top(rec)
    if not r0:
        return None
    others = [_brand_of(r) for r in (rec.get("rows") or [])[1:3]]
    tail = ("%s随后。" % "、".join([o for o in others if o])) if others else ""
    return "中国车卖最多的是%s，%s，占榜内 %s。%s" % (
        _brand_of(r0), _qty((r0.get("vals") or [""])[0]),
        (r0.get("vals") or ["", ""])[1], tail)


def _fallback(rec):
    """没有专属钩子的形态：标题 + 结论句，绝不念"第1第2第3"。"""
    head = (rec.get("标题") or "").strip("。") + "。"
    tail = (rec.get("footer") or rec.get("tip") or "").strip(" 。；;，,")
    if tail and len(tail) > 6:
        return head + tail + "。"
    return head


def speak(form_id, rec):
    """出这条片子的口播。"""
    fn = HOOKS.get(form_id)
    t = None
    if fn:
        try:
            t = fn(rec)
        except Exception:      # noqa: BLE001
            t = None
    if not t:
        t = _fallback(rec)
    return _fit(t)


def describe(form_id, rec):
    """发布描述：第一行是人话钩子，不是「标题｜副标」这种机器格式。

    第二行放标签 + 副标（口径说明，观众判断可信度要用），没副标才退回看图提示。
    """
    body = speak(form_id, rec)
    first = re.split(r"。|！|？", body)[0].strip()
    if not first or len(first) < 6:
        first = (rec.get("标题") or "").strip()
    second = rec.get("副标") or VIEW.get(rec.get("版式"), "看图")
    tags = ["#AI评车"] + [t for t in TAGS.get(form_id, []) if t]
    return "%s\n%s · %s\n%s" % (first, rec.get("标签") or "车市", second, " ".join(tags))