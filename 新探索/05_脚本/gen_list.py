r"""从车型配置总表生成全量对比清单（md），每条可直接用于作图与发布"""
import csv
import collections
import itertools
import re
import os

BASE = r"D:\work\副业\ai_-car\新探索"
MASTER = os.path.join(BASE, "02_参数库", "车型配置总表.csv")
OUT = os.path.join(BASE, "06_文档", "对比图清单_全量.md")


def num(s):
    if s is None:
        return None
    s = str(s).strip()
    if not s or s in ("-", "暂无"):
        return None
    m = re.findall(r"\d+\.?\d*", str(s).replace(",", ""))
    return float(m[0]) if m else None


rows = list(csv.DictReader(open(MASTER, encoding="utf-8-sig")))
by_car = collections.defaultdict(list)
for r in rows:
    by_car[r["car"]].append(r)

LEVEL = {c: (rs[0].get("级别") or "").strip() for c, rs in by_car.items()}
ENERGY = {c: {(r.get("能源类型") or "").strip() for r in rs} for c, rs in by_car.items()}
EV = {"纯电动"}
OIL = {"汽油", "柴油", "汽油+48V轻混系统"}


def pair_rows(ra_list, rb_list):
    """两车系各自挑一档，使价差最小"""
    best = None
    for ra in ra_list:
        for rb in rb_list:
            pa, pb = num(ra.get("price")), num(rb.get("price"))
            if pa is None or pb is None:
                continue
            g = abs(pa - pb)
            if best is None or g < best[2]:
                best = (ra, rb, g)
    return best


levels = collections.defaultdict(list)
for c in by_car:
    levels[LEVEL[c]].append(c)

# ---------- A 同价对位：同级别，价差 <= 0.5 万 ----------
A = []
for lv, cs in levels.items():
    for a, b in itertools.combinations(sorted(cs), 2):
        p = pair_rows(by_car[a], by_car[b])
        if p and p[2] <= 0.5:
            A.append((a, b, p, "A"))

# ---------- C 越级挑战：相邻级别，价差 <= 1 万 ----------
ADJ = {
    "小型SUV": {"紧凑型SUV"}, "紧凑型SUV": {"中型SUV", "小型SUV"},
    "中型SUV": {"中大型SUV", "紧凑型SUV"}, "中大型SUV": {"大型SUV", "中型SUV"},
    "大型SUV": {"中大型SUV"},
    "小型车": {"紧凑型车"}, "紧凑型车": {"中型车", "小型车"},
    "中型车": {"中大型车", "紧凑型车"}, "中大型车": {"中型车"},
    "紧凑型MPV": {"中型MPV"}, "中型MPV": {"中大型MPV", "紧凑型MPV"},
    "中大型MPV": {"中型MPV"},
}
C = []
for lv, cs in levels.items():
    for lv2 in ADJ.get(lv, ()):
        for a in sorted(cs):
            for b in sorted(levels.get(lv2, [])):
                p = pair_rows(by_car[a], by_car[b])
                if p and p[2] <= 1.0:
                    C.append((a, b, p, "C"))

# ---------- G 纯电 vs 燃油：价差 <= 0.5 万 ----------
# 必须同车身形式：轿车 vs SUV 这种「电比油」不成立，
# 观众看到的是两台不同类别的车，对比点会被车型差异冲掉
def form(lv):
    if "SUV" in lv:
        return "SUV"
    if "MPV" in lv:
        return "MPV"
    return "轿车"


G = []
for a, b in itertools.combinations(sorted(by_car), 2):
    if form(LEVEL[a]) != form(LEVEL[b]):
        continue
    ea, eb = ENERGY[a], ENERGY[b]
    if (ea & EV and eb & OIL) or (eb & EV and ea & OIL):
        p = pair_rows(by_car[a], by_car[b])
        if p and p[2] <= 0.5:
            G.append((a, b, p, "G"))

# ---------- 去重：同一对车只留一条，A > C > G ----------
seen, uniq = set(), []
for item in A + C + G:
    key = tuple(sorted((item[0], item[1])))
    if key in seen:
        continue
    seen.add(key)
    uniq.append(item)
# 同价同级（A）的放前面，编号连续好查
uniq.sort(key=lambda x: ({"A": 0, "C": 1, "G": 2}[x[3]], -x[2][2]))

# ---------- F 新旧款：同车系 >=2 个年款 ----------
F = []
for c, rs in by_car.items():
    years = sorted({r.get("year") for r in rs if r.get("year")})
    if len(years) < 2:
        continue
    for i in range(len(years) - 1):
        y1, y2 = years[i], years[i + 1]
        old = [r for r in rs if r.get("year") == y1]
        new = [r for r in rs if r.get("year") == y2]
        p = pair_rows(old, new)
        if p:
            F.append((c, p, y1, y2))

# ---------- D 单项极限：价格带 x 指标 Top5 ----------
BANDS = [("10万内", 0, 10), ("10至15万", 10, 15), ("15至20万", 15, 20),
         ("20至30万", 20, 30), ("30万以上", 30, 99)]
METRICS = [
    ("后备厢", "后备厢容积(L)", "max"),
    ("纯电续航", "CLTC纯电续航里程(km)", "max"),
    ("轴距", "轴距(mm)", "max"),
    ("马力", "最大马力(Ps)", "max"),
    ("油耗最低", "WLTC综合油耗(L/100km)", "min"),
    ("中控屏", "中控屏幕尺寸", "max"),
    ("车长", "长*宽*高(mm)", "max"),
    ("质保最长", "整车质保", "max"),
]
D = []
for bname, lo, hi in BANDS:
    for mname, col, mode in METRICS:
        pool = []
        for c, rs in by_car.items():
            cand = [r for r in rs if num(r.get("price")) is not None and lo <= num(r.get("price")) < hi]
            if not cand:
                continue
            best = None
            for r in cand:
                v = num(r.get(col)) if col != "整车质保" else num(r.get(col))
                if v is None:
                    continue
                if best is None or (mode == "max" and v > best[0]) or (mode == "min" and v < best[0]):
                    best = (v, r)
            if best:
                pool.append((best[0], c, best[1]))
        if len(pool) >= 5:
            pool.sort(key=lambda x: -x[0] if mode == "max" else x[0])
            D.append((bname, mname, pool[:5]))

# ---------- E 三车同框：同级别 + 2万价格桶 ----------
ebuckets = collections.defaultdict(list)
for c, rs in by_car.items():
    for r in rs:
        p = num(r.get("price"))
        if p is None:
            continue
        ebuckets[(LEVEL[c], int(p) // 2)].append((p, c, r))
E = []
for (lv, bucket), items in sorted(ebuckets.items()):
    if len(items) < 3:
        continue
    items.sort(key=lambda x: x[0])
    for combo in itertools.combinations(items, 3):
        E.append((lv, bucket * 2, combo))
E = E[:43]

# ================= 文案生成 =================
def short_series(c):
    """去掉品牌前缀，车系简称"""
    m = re.match(r"^(吉利银河|吉利|奇瑞|哈弗|坦克|领克|极氪|长安|比亚迪|五菱|宝骏|红旗|星途|捷途|欧拉|魏牌|荣威|名爵|东风|广汽|传祺|埃安|小鹏|理想|蔚来|零跑|哪吒|iCAR|深蓝|启源|方程豹|腾势|智己|阿维塔|岚图|极狐|问界|智界|享界|尊界|小米|大众|丰田|本田|日产|别克|雪佛兰|福特|现代|起亚|马自达|斯柯达|标致|雪铁龙|沃尔沃|奥迪|宝马|奔驰|雷克萨斯|凯迪拉克|特斯拉|MINI|smart)\s*", c)
    if not m:
        return "", c
    brand = m.group(0).strip()
    rest = c[len(m.group(0)):].strip()
    # 车系名里的 - / + 等符号会破坏标题字符规则，统一清掉
    rest = re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9 ]", "", rest)
    if not rest:
        return brand, c
    # 品牌名长且辨识度高的只留一截，保证标题放得下
    brand = {"吉利银河": "银河"}.get(brand, brand)
    return brand, (brand + rest)


CN = "零一二三四五六七八九"


def wan(v):
    """取整万，用于标题"""
    return int(round(v))


def cn(n):
    """1~99 的中文数字"""
    n = int(n)
    if n < 10:
        return CN[n]
    if n == 10:
        return "十"
    if n < 20:
        return "十" + CN[n % 10]
    t, u = n // 10, n % 10
    return CN[t] + "十" + (CN[u] if u else "")


def bare(c):
    """去掉品牌前缀的车系名，用于标题降级"""
    m = re.match(r"^(吉利银河|吉利|奇瑞|哈弗|坦克|领克|极氪|长安|比亚迪|五菱|宝骏|红旗|星途|捷途|欧拉|魏牌|荣威|名爵|东风|广汽|传祺|埃安|小鹏|理想|蔚来|零跑|哪吒|iCAR|深蓝|启源|方程豹|腾势|智己|阿维塔|岚图|极狐|问界|智界|享界|尊界|小米|大众|丰田|本田|日产|别克|雪佛兰|福特|现代|起亚|马自达|斯柯达|标致|雪铁龙|沃尔沃|奥迪|宝马|奔驰|雷克萨斯|凯迪拉克|特斯拉|MINI|smart)\s*", c)
    if not m:
        return c
    s = re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9 ]", "", c[len(m.group(0)):]).strip()
    # 品牌就是车型代号的一部分（坦克400 / 领克09），剥掉只剩「400」「09」没法读
    if s and re.fullmatch(r"\d+", s):
        return c
    return s or c


def price_txt(v):
    """配音用的口语价格，整万，绝不出现小数点"""
    return cn(wan(v)) + "万"


def gap_txt(g):
    if g is None:
        return ""
    n = int(round(g * 10000))
    if n <= 0:
        return "同价"
    if n < 10000:
        return "差%d千" % max(1, int(round(n / 1000)))
    return "差%.1f万" % (n / 10000.0)


def lv_short(lv):
    return {
        "小型SUV": "小SUV", "紧凑型SUV": "紧凑SUV", "中型SUV": "中型SUV",
        "中大型SUV": "中大SUV", "大型SUV": "大型SUV",
        "小型车": "小车", "紧凑型车": "紧凑车", "中型车": "中型车",
        "中大型车": "中大车",
        "紧凑型MPV": "紧凑MPV", "中型MPV": "中型MPV", "中大型MPV": "中大MPV",
    }.get(lv, lv)


def top_item(ra, rb, col, mode="max"):
    va, vb = num(ra.get(col)), num(rb.get(col))
    if va is None or vb is None:
        return None
    if va == vb:
        return None
    better = ra if ((mode == "max") == (va > vb)) else rb
    return better


def blocks(name, series, ra, rb):
    """一条的两侧描述"""
    sa, na = short_series(name)
    sb, nb = short_series(series)
    return na, nb


def make_A(a, b, p, idx):
    ra, rb, gap = p
    pa, pb = num(ra["price"]), num(rb["price"])
    la = LEVEL[a]
    na = short_series(a)[1]
    nb = short_series(b)[1]
    low = wan(pa if pa is not None else pb)
    g = gap_txt(gap)
    ls = lv_short(la)
    na2, nb2 = bare(a), bare(b)
    titles = [
        "%s和%s %s怎么挑" % (na, nb, g),
        "%d万级 %s对上%s" % (low, na, nb),
        "%d万级 %s对上%s" % (low, na2, nb2),
        "%s和%s %s" % (na2, nb2, g),
        "%s对上%s %s" % (na2, nb2, g),
        "%d万级两台%s怎么选" % (low, ls),
        "%d万 一台%s一台%s" % (low, na2, nb2),
    ]
    title = titles[idx % len(titles)]
    shorts = ["%s对%s" % (na, nb), "%d万级%s怎么选" % (low, ls), "同价%s二选一" % ls]
    vo = [
        "同价位 %s和%s 你选哪台" % (na, nb),
        "%s和%s %s 你选哪个" % (na, nb, g),
        "都花%d万 %s和%s你站谁" % (low, na, nb),
    ]
    return titles, shorts, vo


def make_C(a, b, p, idx):
    ra, rb, gap = p
    pa, pb = num(ra["price"]), num(rb["price"])
    la, lb = LEVEL[a], LEVEL[b]
    big_raw, small_raw = (a, b) if la > lb else (b, a)
    big, small = short_series(big_raw)[1], short_series(small_raw)[1]
    low = wan(min(pa, pb))
    g = gap_txt(gap)
    s2, b2 = bare(small_raw), bare(big_raw)
    titles = [
        "%s和%s %s 越级吗" % (small, big, g),
        "%d万级 %s对上%s" % (low, small, big),
        "%d万级 %s能打%s吗" % (low, s2, b2),
        "差一级 %s和%s怎么挑" % (s2, b2),
        "%s对上%s 级差摆在这" % (s2, b2),
        "%d万 买%s还是%s" % (low, s2, b2),
    ]
    title = titles[idx % len(titles)]
    shorts = ["%s越级打%s" % (small, big), "差一级怎么选", "%s还是%s" % (small, big)]
    vo = [
        "同样的钱 你要%s还是要大一圈" % small,
        "差一级 你会为了大一圈多花钱吗",
        "%s和%s 你选大的还是选对的" % (small, big),
    ]
    return titles, shorts, vo


def make_G(a, b, p, idx):
    ra, rb, gap = p
    pa, pb = num(ra["price"]), num(rb["price"])
    ev_is_a = bool(ENERGY[a] & EV)
    na, nb = short_series(a)[1], short_series(b)[1]
    ev, oil = (na, nb) if ev_is_a else (nb, na)
    low = wan(min(pa, pb))
    g = gap_txt(gap)
    e2, o2 = bare(ev), bare(oil)
    titles = [
        "%d万 买电的还是买油的" % low,
        "%d万级 %s对燃油%s" % (low, ev, oil),
        "%s和%s %s 电和油怎么选" % (ev, oil, g),
        "%d万 纯电%s对%s" % (low, e2, o2),
        "同价位 纯电%s对上%s" % (e2, o2),
        "%d万 %s能替代%s吗" % (low, e2, o2),
    ]
    title = titles[idx % len(titles)]
    shorts = ["电还是油", "%s对%s" % (ev, oil), "%d万级电车油车" % low]
    vo = [
        "同样%d万 你选电还是选油" % low,
        "%s和%s 你怕续航还是怕油价" % (ev, oil),
        "开一年省的钱 够不够你充电",
    ]
    return titles, shorts, vo


def row_meta(ra, rb):
    """素材与档位全名"""
    fa = ra.get("file") or ""
    fb = rb.get("file") or ""
    ta = "%s %s %s" % (ra.get("year") or "", ra.get("trim") or "", ra.get("price") or "")
    tb = "%s %s %s" % (rb.get("year") or "", rb.get("trim") or "", rb.get("price") or "")
    return ta.strip(), tb.strip(), fa, fb


LINES = []
n = 0
WAY_NAME = {"A": "A 同价对位", "C": "C 越级挑战", "G": "G 纯电vs燃油"}
BAD = re.compile(r"[^\u4e00-\u9fa5A-Za-z0-9 ]")


def T(cands, idx=0):
    """标题：≤20 字、只用中文数字字母空格"""
    k = len(cands)
    for i in range(k):
        c = cands[(idx + i) % k]
        if len(c) <= 20 and not BAD.search(c):
            return c
    return "同价位两台车怎么选"


def S(cands, idx=0):
    """短标题：6~16 字符"""
    k = len(cands)
    for i in range(k):
        c = cands[(idx + i) % k]
        if 6 <= len(c) <= 16 and not BAD.search(c):
            return c
    return "同价位怎么选车"


def V(cands, idx=0, a="", b=""):
    """配音：≤32 字、不出现带小数的数字"""
    k = len(cands)
    for i in range(k):
        c = cands[(idx + i) % k]
        if len(c) <= 32 and not re.search(r"\d+\.\d", c):
            return c
    # 兜底：车名太长导致全候选超限时，用去掉品牌的简称重造短句
    if a and b:
        sa, sb = short_series(a)[1], short_series(b)[1]
        for t in ("%s和%s你怎么选" % (sa, sb), "%s和%s 你选哪台" % (sa, sb),
                  "同价两台车 你怎么选"):
            if len(t) <= 32 and not re.search(r"\d+\.\d", t):
                return t
    return cands[0]


for item in uniq:
    n += 1
    way = item[3]
    a, b, p = item[0], item[1], item[2]
    ra, rb, gap = p
    ta, tb, fa, fb = row_meta(ra, rb)
    fn = {"A": make_A, "C": make_C, "G": make_G}[way]
    tl, sl, vo = fn(a, b, p, n)
    LINES.append(dict(no=n, way=WAY_NAME[way], a=a, b=b, ta=ta, tb=tb,
                      fa=fa, fb=fb, gap=gap, la=LEVEL[a], lb=LEVEL[b],
                      title=T(tl, n), short=S(sl, n), vo=V(vo, n, a, b)))

for c, p, y1, y2 in F:
    n += 1
    ra, rb, gap = p
    ta, tb, fa, fb = row_meta(ra, rb)
    nc = short_series(c)[1]
    titles = ["%s比%s多了什么" % (y2, y1),
              "%s 新老款怎么选" % nc,
              "%s %s值不值得等" % (y2, nc),
              "%s改款值不值" % nc,
              "%s和%s差在哪" % (y1, y2)]
    title = T(titles, n)
    LINES.append(dict(no=n, way="F 新旧款", a=c, b=c, ta=ta, tb=tb, fa=fa, fb=fb,
                      gap=gap, la=LEVEL[c], lb=LEVEL[c],
                      title=title, short="同价新老款二选一",
                      vo="同一个价 买新款还是抄老款"))

for bname, mname, pool in D:
    n += 1
    names = [x[1] for x in pool]
    vals = [x[0] for x in pool]
    LINES.append(dict(no=n, way="D 单项极限", a="%s 按%s" % (bname, mname),
                      b="Top5", ta=" / ".join("%s %.0f" % (k, v) for k, v in zip(names, vals)),
                      tb="", fa="", fb="", gap=None, la=bname, lb=mname,
                      title="%s 谁的%s最能打" % (bname, mname.replace("最低", "").replace("最长", "")),
                      short="%s%s排行" % (bname, mname),
                      vo="%s里 谁的%s排第一" % (bname, mname.replace("最低", "").replace("最长", ""))))
for lv, bucket, combo in E:
    n += 1
    cs = [x[1] for x in combo]
    LINES.append(dict(no=n, way="E 三车同框", a="/".join(cs), b="", ta=" / ".join(
        "%s %s" % (x[1], x[2].get("price") or "") for x in combo), tb="", fa="", fb="",
        gap=None, la=lv, lb="%d万档" % bucket,
        title="都是%s 三台%s你选谁" % (price_txt(combo[0][0]), lv),
        short="三台%s三选一" % lv_short(lv),
        vo="同样%s 三台车 你选哪台" % price_txt(combo[0][0])))

# ================= 输出 md =================
head = """# 车型对比图 · 全量清单（%d 条）

> 自动生成，数据源 `02_参数库\\车型配置总表.csv`，素材源 `01_素材库\\车图\\`。
> 字段规则：标题 ≤20 字只用中文数字字母空格；短标题 6~16 字符；配音 ≤32 字且不写带小数的价格。
> 编号规则：001–%03d A/C/G 双车（同一对车只出一条）｜%03d–%03d F 新旧款｜%03d–%03d D 单项榜｜%03d–%03d E 三车同框。

""" % (n, len(uniq), len(uniq) + 1, len(uniq) + len(F), len(uniq) + len(F) + 1,
       len(uniq) + len(F) + len(D), len(uniq) + len(F) + len(D) + 1, n)

body = []
cur = None
for L in LINES:
    if L["way"][0] != cur:
        cur = L["way"][0]
        body.append("\n## %s\n" % L["way"])
        body.append("| 编号 | 车A | 车B | 价差 | 级别 | 素材 | 标题 | 短标题 | 配音 |")
        body.append("|---|---|---|---|---|---|---|---|---|")
    if L["gap"] is None:
        gtxt = "-"
    else:
        gtxt = "%.2f万" % L["gap"] if L["gap"] else "同价"
    mat = ("`%s` / `%s`" % (L["fa"], L["fb"])) if L["fa"] else "-"
    lvt = L["la"] if L["la"] == L["lb"] else "%s→%s" % (L["la"], L["lb"])
    body.append("| %03d | %s | %s | %s | %s | %s | %s | %s | %s |" % (
        L["no"], L["a"], L["b"], gtxt, lvt, mat, L["title"], L["short"], L["vo"]))

text = head + "\n".join(body) + "\n"
open(OUT, "w", encoding="utf-8").write(text)

# ---------- 字段合规自检 ----------
BAD = re.compile(r"[^\u4e00-\u9fa5A-Za-z0-9 ]")
bad_title = [L for L in LINES if len(L["title"]) > 20 or BAD.search(L["title"])]
bad_short = [L for L in LINES if not (6 <= len(L["short"]) <= 16) or BAD.search(L["short"])]
bad_vo = [L for L in LINES if len(L["vo"]) > 32 or re.search(r"\d+\.\d", L["vo"])]
print("输出", OUT, "条数", n, "大小 %.0fKB" % (len(text.encode("utf-8")) / 1024))
print("A/C/G %d  F %d  D %d  E %d" % (len(uniq), len(F), len(D), len(E)))
print("标题不合规 %d 条，例：%s" % (len(bad_title), [x["title"] for x in bad_title[:5]]))
print("短标题不合规 %d 条，例：%s" % (len(bad_short), [x["short"] for x in bad_short[:5]]))
print("配音不合规 %d 条，例：%s" % (len(bad_vo), [x["vo"] for x in bad_vo[:5]]))
