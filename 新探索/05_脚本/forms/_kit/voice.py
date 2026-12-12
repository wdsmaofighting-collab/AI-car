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
import os
import re

# 口播字数上限（对应 10 秒片长）
HOOK_MAX = 40

# 回退口子：置 1 时老形态用各自 copy.py 里的旧文案（只在排查问题时开）
LEGACY_VOICE = os.environ.get("AI_CAR_LEGACY_VOICE", "") == "1"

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
    # ---- 日更三槽（老形态，2026-12-11 并入）----
    "rank": ["#汽车销量", "#买车参考"],
    "compare": ["#选车", "#同价位"],
    "single": ["#新车速览", "#看车"],
    "review_rank": ["#碰撞测试", "#买车看安全"],
    "corp_rank": ["#车系盘点", "#品牌布局"],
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
        # 短句也要收口：TTS 停在半句最伤完播率
        return t if t[-1:] in ("。", "！", "？") else t.rstrip("，,、；; ") + "。"
    cut = t[:HOOK_MAX]
    for mark in ("。", "！", "？"):
        i = cut.rfind(mark)
        if i >= 16:
            return cut[: i + 1]
    i = cut.rfind("，")
    if i >= 16:
        return cut[:i] + "。"
    return cut.rstrip("，,。") + "。"


# 检查其他模块（台账生成、选题池）里已有的口播串是否合规：字数、句末收口
normalize = _fit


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
    return "第一还是%s，但涨得最猛的是%s：上月 %s，这个月 %s。" % (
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
    return "最挤的细分市场是%s，%s在售。%s" % (name, (r0.get("vals") or [""])[0], tail)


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
    return "出口第一是%s %s，占这十家合计 %s。%s 跟在后面。" % (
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
        turn = ("可今年累计还跌 %s%%。" % _pct(abs(v))) if v < 0 else ("可今年累计还涨 %s%%。" % _pct(v))
    else:
        turn = ""
    # 数字后置，保持一句完整的话（「比亚迪 11 月批发 50 万辆，创年内新高」）；
    # 纯数字前置会念成「50 万辆，比亚迪 11 月批发」，听众不知道在说什么
    q = re.search(r"(\d+(?:\.\d+)?) ?(万辆|万台|万)", title)
    if q:
        num = q.group(1) + " " + q.group(2).replace("台", "辆")
        rest = (title[:q.start()] + title[q.end():]).strip(" ，,")
        high = re.search(r"创(\S{0,4})新高", body)
        tail2 = ("，创%s新高" % high.group(1)) if high else ""
        if len(rest) >= 4:
            return "%s %s%s。%s" % (rest, num, tail2, turn)
        return "%s%s。%s" % (num, tail2, turn)
    return "%s。%s" % (title, turn)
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
    # 主体不能省：只听「1 月批发 17.8 万辆」，听众不知道说的是谁
    title = (rec.get("标题") or "").strip()
    m = re.match(r"(.+?)(?:今年|全年|这|月度|每月)", title)
    subj = (m.group(1).strip() if m else "")
    return "%s%s批发 %s，%s %s，涨 %.1f 倍。" % (
        (subj + " ") if subj else "", xs[0], _qty(a).replace(" ", ""),
        xs[-1], _qty(b).replace(" ", ""), b / a - 1)


@hook("region_export")
def _region(rec):
    r0 = _top(rec)
    if not r0:
        return None
    others = [_brand_of(r) for r in (rec.get("rows") or [])[1:3]]
    tail = ("%s随后。" % "、".join([o for o in others if o])) if others else ""
    return "中国车卖最多的是%s，%s，占这十国合计 %s。%s" % (
        _brand_of(r0), _qty((r0.get("vals") or [""])[0]),
        (r0.get("vals") or ["", ""])[1], tail)


# ---------------- 日更三槽（老形态，2026-12-11 并入新文案层）----------------
def _cn(n):
    """销量口语化：12345 → 1万2千；196494 → 19.6万。"""
    n = int(round(float(n or 0)))
    if n >= 10000:
        return ("%d万" % (n // 10000)) if not (n % 10000) else ("%.1f万" % (n / 10000.0))
    return "%d" % n


def _money(raw):
    """'0.01万' → '100 块'；'0.20万' → '2000 块'；'—'/'-'/'同价' → ''。"""
    s = str(raw or "").strip()
    if s in ("", "-", "—", "－", "0", "0.0", "同价"):
        return ""
    n = _num(s)
    if n is None:
        return ""
    if "万" in s:
        return ("%d 块" % round(n * 10000)) if n < 1 else ("%.1f 万" % n)
    return "%d 块" % round(n)


def _car_full(row):
    """口播里车名带上品牌：星愿 → 吉利星愿，高山 → 魏牌高山；已含品牌的不重复。"""
    s = (row.get("series_name") or row.get("title") or "").strip()
    b = _short(row.get("brand_name") or row.get("brand") or "")
    if b and len(b) >= 2 and b not in s:
        return b + s
    return s


def _pct(v):
    """百分比口语化：95.0 → 「95」，99.3 → 「99.3」。"""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v)
    return ("%d" % int(round(f))) if abs(f - round(f)) < 0.05 else ("%.1f" % f)


def _price_cn(raw):
    """报价念得像人说的：9.7299万 → 9.7万；14.97万 → 15万；6.68万 → 6.7万。

    图上是官方精确指导价，口播只取一位小数（整万不带 .0），
    否则 TTS 会把「9.7299万」逐位念成「九点七二九九万」。
    """
    t = str(raw or "").strip()
    n = _num(t)
    if n is None or n <= 0:
        return t
    if "万" in t:
        v = round(n, 1)
        return ("%d万" % int(v)) if v == int(v) else ("%.1f万" % v)
    return "%d元" % round(n)


@hook("rank")
def _sale_rank(rec):
    rows = [r for r in (rec.get("rows") or []) if isinstance(r, dict)]
    if not rows:
        return None
    raw = (rec.get("维度标签") or "").replace("销量榜", "").strip() or "这个价位"
    # 口播不念「级别」二字：级别·MPV → MPV销量榜（图上标题仍保留「级别·」用于画面区分）
    seg = raw.replace("级别", "").replace("·", "").strip()
    label = (seg + "销量榜") if seg else "这个价位"
    a = _car_full(rows[0])
    n = rows[0].get("count")
    if not a or n is None:
        return None
    if len(rows) >= 2:
        b, m = _car_full(rows[1]), rows[1].get("count") or 0
        gap = n - m
        if m and gap > m * 0.6:          # 拉开档次：报差额
            return "%s，%s 卖了 %s台，比第二名 %s 多 %s台。" % (label, a, _cn(n), b, _cn(gap))
        if m and gap > m * 0.12:         # 领先但不算碾压：别硬说「压线」，也别超 40 字
            return "%s，%s 以 %s台第一，%s 排 %s台。" % (label, a, _cn(n), b, _cn(m))
        return "%s，%s 以 %s台压线第一，%s 咬到 %s台。" % (label, a, _cn(n), b, _cn(m))
    return "%s，%s 卖了 %s台，登顶。" % (label, a, _cn(n))


@hook("review_rank")
def _safety(rec):
    rows = [r for r in (rec.get("rows") or []) if isinstance(r, dict)]
    if not rows:
        return None
    a = rows[0].get("series") or ""
    mode = rec.get("切面") or "综合"
    if mode != "综合":
        return "碰撞测评 %s 这项，%s 排第一。" % (mode, a) if a else None
    v = rows[0].get("score_rate")
    if not a or v is None:
        return None
    if len(rows) >= 2:
        b, v2 = rows[1].get("series") or "", rows[1].get("score_rate")
        if v2 is not None:
            # 95.0% / 1.0 个点 会被念成「九十五点零百分之」，一律取整念
            return "碰撞测评，%s 综合得分率 %s%%，%s 差 %s 个点。" % (
                a, _pct(v), b, _pct(v - v2))
    return "碰撞测评 %d 款，%s 综合得分率 %s%%，最高。" % (len(rows), a, _pct(v))


@hook("corp_rank")
def _corp_brand(rec):
    subject = _short(rec.get("主体名") or "")
    kind = rec.get("卡型")
    rows = [r for r in (rec.get("rows") or []) if isinstance(r, dict)]
    if kind == "detail":
        n = 0
        try:
            from forms.corp_rank import snapshot as _snap
            n = len(_snap.resolve(rec)["items"])
        except Exception:      # noqa: BLE001
            n = 0
        if n and subject:
            return "%s 在售 %d 款，一款一款摆出来。" % (subject, n)
        return None
    if kind == "branches":
        # branches 行的车系数在 count 里，不是 series_count（写错会念成「在售 0 款」）
        # 集团名用全名：念「吉利」会和子品牌吉利汽车混在一起
        name = (rec.get("主体名") or "").strip() or subject
        total = sum((r.get("count") or r.get("series_count") or 0) for r in rows)
        if rows and name:
            top = max(rows, key=lambda r: r.get("count") or 0)
            tb = _short(top.get("brand") or "")
            if tb and tb != _short(name):      # 集团名和子品牌同名时不重复念
                return "%s 旗下 %d 个子品牌，共 %d 个车系在售，%s 最多。" % (
                    name, len(rows), total, tb)
            return "%s 旗下 %d 个子品牌，共 %d 个车系在售。" % (name, len(rows), total)
        return None
    # 总览榜：车系数按「跨品牌同车系合并」去重，和 group_compare 的
    # 「在售车型数（含动力版本）」不是同一口径，所以这里必须念「车系」，
    # 且并列第一要说明，不能拿差额编一句「差 0 款」。
    if rows:
        r0 = rows[0]
        a = r0.get("corp") or ""
        ca = r0.get("series_count") or 0
        tied = [r.get("corp") for r in rows[1:] if (r.get("series_count") or 0) == ca]
        if a and ca and tied:
            return "%s 和 %s 都是 %d 个车系，并列第一。" % (a, tied[0], ca)
        if a and ca:
            return "%s 在售 %d 个车系，全榜最多。" % (a, ca)
    return None


@hook("single")
def _single(rec):
    car = (rec.get("车A") or rec.get("车系") or "").strip()
    if not car:
        return None
    lv = (rec.get("级别") or "").split(" / ")[0].strip()
    es = (rec.get("能源简称") or rec.get("能源类型") or "").strip()
    # 「小型SUV汽油」这种硬拼念出来像口吃，改成「小型SUV，汽油版」有停顿
    es = {"汽油": "汽油版", "纯电动": "纯电版", "插电式混合动力": "插混",
          "油电混动": "混动版", "增程式": "增程"}.get(es, es)
    price = str(rec.get("price") or "").strip()
    if price in ("", "-"):
        price = ""
    elif "万" not in price:          # price 列自带「万」，再补就成「6.68万 万」
        price = price + "万"
    head = "，".join([x for x in (lv, es) if x]) or "这个价位"
    if price:
        # 三条单车不要同一句收尾（按日号取模，保证本周三条必不重复）
        d = re.sub(r"\D", "", str(rec.get("日期") or ""))[-2:] or "0"
        tail = ["这钱你还想挑谁？", "同价你会把它排进清单吗？", "这价格你服不服？"][int(d) % 3]
        return "%s 卖 %s，%s，%s" % (car, _price_cn(price), head, tail)
    return "%s 这台 %s，值不值得排进你的清单？" % (car, head)


@hook("compare")
def _versus(rec):
    mode = (rec.get("对比方式") or "").strip().upper()
    a = (rec.get("车A") or "").strip()
    b = (rec.get("车B") or "").strip()
    c = (rec.get("车C") or "").strip()
    gap = _money(rec.get("价差"))

    if mode == "D":                        # 排行类：只有一个主题，说"几台摆一起"
        t = re.sub(r"[ 　]+", " ", (rec.get("标题") or "")).strip(" 。？")
        if not t:
            return None
        return ("%s，前五名摆一张图。" if len(t) % 2 else "%s？五台逐台比。") % t
    if mode == "E" or c:                   # 三车
        if not (a and b and c):
            return None
        return ("三台同价位：%s、%s、%s。" if len(a) % 2 else "%s、%s、%s，一个价位三台车。") % (a, b, c)
    if not (a and b):
        return None
    if mode == "C":                        # 跨级：一个价位，两种取舍
        return "同价，%s 配置堆满，%s 级别更高，你选哪个？" % (a, b)
    if not gap:                            # 两车同价
        return "同价，%s 对 %s，一样的钱两种活法，你选哪个？" % (a, b)
    # 价差不到一千块时，念「差 100 块」在买车语境里很滑稽，直接说几乎同价
    if (_num(rec.get("价差")) or 1) < 0.1:
        return "两台几乎同价，%s 和 %s，你更认哪台？" % (a, b)
    # 两车有价差：六套骨架里只有三套提"差多少"，其余讲同价/直接对撞，
    # 避免同一批片子全是"差 X 块"一种腔调
    seed = sum(ord(ch) for ch in str(rec.get("日期") or "") + str(rec.get("时点") or "")
               + str(rec.get("标题") or ""))
    k = (len(a) * 3 + len(b) * 5 + seed) % 6
    return [
        "%s 和 %s 摆一张图，你选哪台？" % (a, b),
        "%s 还是 %s？差 %s。" % (a, b, gap),
        "%s，%s 和 %s 就这点差距。" % (gap, a, b),
        "同价段两台车：%s 对上 %s。" % (a, b),
        "%s 对 %s，价差 %s，怎么挑？" % (a, b, gap),
        "只差 %s：%s、%s。" % (gap, a, b),
    ][k]


def _fallback(rec):
    """没有专属钩子的形态：标题 + 结论句，绝不念"第1第2第3"。"""
    head = (rec.get("标题") or "").strip("。") + "。"
    tail = (rec.get("footer") or rec.get("tip") or "").strip(" 。；;，,")
    if tail and len(tail) > 6:
        return head + tail + "。"
    return head


def speak(form_id, rec, legacy=None):
    """出这条片子的口播。

    legacy：老形态 copy.py 里的旧文案，只在 AI_CAR_LEGACY_VOICE=1 时启用（回退口子）。
    """
    if LEGACY_VOICE and legacy:
        return _fit(legacy)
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


def caption(body, tags, second=""):
    """老形态用的描述拼装：第一行钩子 + 第二行标签·口径 + 第三行 hashtag。

    与 describe() 的区别：标签由各形态自己给（通常带车名/品牌名），分发更精准。
    """
    first = re.split(r"。|！|？", body or "")[0].strip() or (body or "").strip()
    tagstr = " ".join("#" + str(t).lstrip("#") for t in (tags or []) if t)
    return "%s\n%s\n%s" % (first, second or "看图看细节", tagstr)