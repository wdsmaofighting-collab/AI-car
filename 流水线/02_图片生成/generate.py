# -*- coding: utf-8 -*-
"""
榜单图生成器 · 配置驱动 + 周计划批量出图
数据来源：懂车帝销量排行接口（免登录）— 绝不手工编造数据

用法：
  python3 generate.py --template T01                 # 单模板生成（旧）
  python3 generate.py --template T01 --month 202609  # 指定月份
  python3 generate.py --list                         # 列出模板
  python3 generate.py --plan weeks/2026-W42/plan.json  # 按周计划批量出图+写文案
依赖：仅 Python 标准库 + 本地 Chromium（自动探测）
"""
import argparse, json, os, re, subprocess, sys, urllib.request, glob, hashlib

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "output")
ASSET = os.path.join(ROOT, "assets")
os.makedirs(OUT, exist_ok=True)

if sys.platform == "win32":
    UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36",
          "Referer": "https://www.dongchedi.com/"}
else:
    UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/126.0 Safari/537.36",
          "Referer": "https://www.dongchedi.com/"}

# ---------- 维度定义（已验证）----------
# 不传 new_energy_type=全部；0=燃油；1=纯电；2=插混；3=增程
ENERGY = {"all": None, "fuel": 0, "pure_ev": 1, "phev": 2, "erev": 3}
TIME_CODE = {"month": None, "half_year": 500, "year": 1000}
# 价位档（2026-10-24 扩展：低价区间按万元粒度切分，5万以下/6万/7万/…/15万以下均独立主题）
PRICE_BANDS = {"0-5": (0, 5), "5-6": (5, 6), "6-7": (6, 7), "7-8": (7, 8), "8-9": (8, 9),
               "9-10": (9, 10), "10-11": (10, 11), "11-12": (11, 12), "12-13": (12, 13),
               "13-14": (13, 14), "14-15": (14, 15), "15-20": (15, 20),
               "20-30": (20, 30), "30+": (30, 999)}

# 车身类型映射：series_id -> "SUV"/"轿车"/"MPV"（人工整理的静态分类；销量仍来自懂车帝）
def load_body_type():
    p = os.path.join(ROOT, "config", "body_type.json")
    if os.path.exists(p):
        try:
            d = json.load(open(p, encoding="utf-8"))
            return {int(k): v["type"] for k, v in d.items()}
        except Exception:
            return {}
    return {}
BODY = load_body_type()

# 懂车帝 rank_data 接口返回的 outter_detail_type 编码（权威车身类型，替代人工静态表）：
# 0=微型车(含微轿) / 1,2,3,4,5,6=轿车 / 10,11,12,13,14=SUV / 21,22,23,24=MPV
OUTTER_TYPE = {0: "轿车", 1: "轿车", 2: "轿车", 3: "轿车", 4: "轿车", 5: "轿车", 6: "轿车",
               10: "SUV", 11: "SUV", 12: "SUV", 13: "SUV", 14: "SUV",
               21: "MPV", 22: "MPV", 23: "MPV", 24: "MPV"}

def level_filter(rows, level):
    """按车身类型过滤榜单行。
    优先用接口权威字段 outter_detail_type（新车型也不会错），
    接口字段缺失时才回退本地静态表 body_type.json（兜底）。"""
    out = []
    for r in rows:
        ot = r.get("outter_detail_type")
        if ot is not None and ot in OUTTER_TYPE:
            t = OUTTER_TYPE[ot]
        else:
            t = BODY.get(r["series_id"])
        if t == level:
            out.append(r)
    return out

# ---------- 取数 ----------
def fetch(month, energy, count, brand_id=None):
    p = [f"month={month}", f"count={count}", "rank_data_type=11"]
    if energy is not None:
        p.append(f"new_energy_type={energy}")
    if brand_id:
        p.append(f"brand_id={brand_id}")
    url = "https://www.dongchedi.com/motor/pc/car/rank_data?" + "&".join(p)
    req = urllib.request.Request(url, headers=UA)
    return json.load(urllib.request.urlopen(req, timeout=20))["data"]["list"]

def fetch_ytd(year, energy, count):
    agg = {}
    for m in range(1, 13):
        mm = f"{year}{m:02d}"
        try:
            rows = fetch(mm, energy, 300)
        except Exception:
            continue
        if not rows:
            break
        for x in rows:
            d = agg.setdefault(x["series_id"], {"series_name": x["series_name"], "brand_name": x["brand_name"],
                                                "image": x["image"], "min_price": x["min_price"],
                                                "max_price": x["max_price"], "last_rank": 0, "count": 0})
            d["count"] += x["count"]
    lst = sorted(agg.values(), key=lambda r: -r["count"])[:count]
    for i, r in enumerate(lst, 1):
        r["rank"] = i
    return lst

def price_filter(rows, band):
    lo, hi = PRICE_BANDS[band]
    out = []
    for r in rows:
        mn, mx = r.get("min_price") or 0, r.get("max_price") or 999
        if mn <= hi and mx >= lo:
            out.append(r)
    return out

def download_img(key, url):
    # 缓存 key 必须绑定图片内容（URL 哈希），不能用行号：不同榜单（燃油/纯电/插混…）
    # 轮换生成时行号相同但车型不同，按行号缓存会把上一张榜单的旧车图配到新车上。
    if not url:
        return ""
    h = hashlib.md5(url.encode("utf-8")).hexdigest()[:12]
    p = os.path.join(ASSET, f"car_{h}.png")
    if not os.path.exists(p):
        try:
            urllib.request.urlretrieve(url, p)
        except Exception:
            return ""
    return p if os.path.exists(p) else ""

# ---------- 渲染 ----------
def rank_change(r):
    if r.get("climb"):
        return f"↑{r['climb']}", "#7CFFB2"
    lr = r.get("last_rank") or 0
    if lr == 0:
        return "新", "#7CFFB2"
    ch = lr - r["rank"]
    if ch > 0:
        return f"↑{ch}", "#7CFFB2"
    if ch < 0:
        return f"↓{-ch}", "#FF8A8A"
    return "持平", "#cccccc"

def full_name(r):
    """车系全名 = 品牌 + 车型（文案用）。名字里已含品牌核心词的不再重复。"""
    s = r["series_name"]
    b = (r.get("brand_name") or "").strip()
    if not b:
        return s
    core = b.replace("汽车", "")
    if b in s or core in s or s.startswith(b[:2]):
        return s
    return b + s

def clean_brand(b):
    """品牌名清洗：去掉 汽车/集团/股份/有限公司 等后缀，避免话题标签冗余。"""
    b = (b or "").strip()
    for suf in ("汽车", "集团", "股份", "有限公司", "品牌"):
        if b.endswith(suf):
            b = b[: -len(suf)]
    return b

def strip_power(s):
    """车型名清洗：去掉末尾独立写的动力类型（DM / EV / 增程…），并去空格。"""
    s = re.sub(r'\s+(DM|DM-i|DMi|EV|PHEV|EREV|增程|纯电|插混|油电混动)$', '', s or "", flags=re.I)
    return s.replace(" ", "")

def brand_model_tag(r):
    """品牌+车型话题标签：清洗品牌后缀，并避免与车型名前缀重复。"""
    b = clean_brand(r.get("brand_name"))
    s = strip_power(r.get("series_name"))
    if not b:
        return s
    if s.startswith(b) or b in s:
        return s
    return b + s

def gen_brand_tags(rows, top=3):
    """根据榜单内容里的车，生成品牌话题标签：前 top 名各自的品牌 + 冠军的品牌+车型。"""
    out = []
    for r in rows[:top]:
        b = clean_brand(r.get("brand_name"))
        if b and b not in out:
            out.append(b)
    champ = rows[0] if rows else None
    if champ:
        combo = brand_model_tag(champ)
        if combo and combo not in out:
            out.append(combo)
    return out

def trunc(s, n=16):
    """视频标题硬约束：超过 n 个字符直接截断（n 按平台限制取 16）。"""
    s = s or ""
    return s[:n] if len(s) > n else s

def watermark_html():
    """平铺 'AI评车' 虚影水印，防止图片被盗用。"""
    spans = []
    for row in range(14):
        top = 30 + row * 200
        left = -80 if row % 2 == 0 else 150
        for c in range(3):
            spans.append(f'<span style="top:{top}px;left:{left + c * 520}px">AI评车</span>')
    return '<div class="wm">' + "".join(spans) + "</div>"

def col_header():
    """紧凑表格的列字段说明表头。"""
    return ('<div class="hd"><span class="h1">排名</span><span class="h2">车型</span>'
            '<span class="h3">车型 / 品牌</span>'
            '<span class="h4">销量（辆）</span><span class="h5">较上月</span></div>')

def row_html(i, r, hue, key):
    n = i + 1
    ch, chc = rank_change(r)
    img = download_img(key, r.get("image"))
    badge = "gold" if n == 1 else "silver" if n == 2 else "bronze" if n == 3 else "norm"
    img_tag = f'<div class="ic"><img src="file://{img}"></div>' if img else '<div class="ic"></div>'
    return f'''
    <div class="row">
      <div class="rank {badge}">{n}</div>
      {img_tag}
      <div class="meta"><div class="nm">{r['series_name']}</div><div class="br">{r['brand_name']}</div></div>
      <div class="val">{r['count']:,}</div>
      <div class="ch" style="color:{chc}">{ch}</div>
    </div>'''

ROW_MX = [1]

def render_bars(rows, title_html, subtitle, unit):
    ROW_MX[0] = max((r["count"] for r in rows), default=1)
    n = len(rows)
    # 安全区预算：固定开销(品牌+标题+表头)≈555px，榜单行可用 1320-555≈765px
    # 行高按行数均分，行数少时放大做卡片，行数多时压缩做表格
    avail = 765
    row_h = max(40, avail // n)
    if n <= 5:
        row_h = min(row_h, 160)
        img_h = 90
    elif n <= 12:
        row_h = min(row_h, 80)
        img_h = 60
    else:
        img_h = 46
    cards = col_header()
    for i, r in enumerate(rows):
        cards += row_html(i, r, 0, f"b{i}")
    return page(cards, title_html, subtitle, unit, has_ch=True, row_h=row_h, img_h=img_h)

def render_table(rows, title_html, subtitle, unit):
    show_ch = any(r.get("last_rank") for r in rows)
    tr = ""
    for i, r in enumerate(rows):
        n = i + 1
        ch, chc = rank_change(r) if show_ch else ("", "")
        mn, mx = r.get("min_price"), r.get("max_price")
        price = f"{mn}-{mx}万" if mn and mx else "—"
        img = download_img(f"t{i}", r.get("image"))
        img_tag = f'<img src="file://{img}">' if img else ""
        ch_td = f'<td style="color:{chc}">{ch}</td>' if show_ch else ''
        tr += f'''<tr>
          <td class="{'gold' if n<=3 else ''}">{n}</td><td>{img_tag}</td>
          <td class="nm">{r['series_name']}</td><td>{r['brand_name']}</td>
          <td class="num">{r['count']:,}</td>{ch_td}<td class="pr">{price}</td></tr>'''
    head_ch = '<th>名次</th>' if show_ch else ''
    table = f'''<table><thead><tr><th>排名</th><th></th><th>车型</th><th>品牌</th><th>销量</th>{head_ch}<th>价格(万)</th></tr></thead><tbody>{tr}</tbody></table>'''
    return page(table, title_html, subtitle, unit, has_ch=False, table=True)

def render_compare(ev, fl, title_html, subtitle):
    ROW_MX[0] = max([r["count"] for r in ev + fl], default=1)
    body = col_header()
    body += '<div class="sech" style="color:#7CFFB2">⚡ 新能源 Top' + str(len(ev)) + '</div>'
    for i, r in enumerate(ev):
        body += row_html(i, r, 150, f"ev{i}")
    body += '<div class="sech" style="color:#ffb36a">🔥 燃油 Top' + str(len(fl)) + '</div>'
    for i, r in enumerate(fl):
        body += row_html(i, r, 28, f"fl{i}")
    return page(body, title_html, subtitle, "辆", has_ch=True)

def page(body, title_html, subtitle, unit, has_ch, table=False, row_h=76, img_h=60):
    legend = ('<div class="legend">↑↓＝名次较上月升/降 · 持平＝与上月名次相同 · 新＝上月未上榜</div>') if has_ch else ""
    return f'''<!DOCTYPE html><html><head><meta charset="utf-8"><style>
*{{margin:0;padding:0;box-sizing:border-box;font-family:"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif}}
body{{position:relative;width:1080px;height:1920px;overflow:hidden;background:radial-gradient(130% 100% at 18% 0%,#2e2150 0%,#221843 42%,#120d22 100%);color:#fff;padding:280px 60px 0;display:flex;flex-direction:column}}
body>*:not(.wm):not(.foot){{position:relative;z-index:1}}
.wm{{position:absolute;top:0;left:0;width:100%;height:100%;overflow:hidden;z-index:0;pointer-events:none}}
.wm span{{position:absolute;font-size:86px;font-weight:800;color:rgba(255,255,255,.04);transform:rotate(-24deg);white-space:nowrap;letter-spacing:26px}}
.brand{{text-align:center;font-size:30px;color:#ffd76a;font-weight:700;letter-spacing:3px}}
.brand small{{color:rgba(255,255,255,.5);font-weight:400;margin-left:12px;font-size:20px;letter-spacing:1px}}
.subtitle{{margin-top:16px;text-align:center;font-size:24px;color:rgba(255,255,255,.55);letter-spacing:3px}}
h1{{margin-top:10px;text-align:center;font-size:60px;line-height:1.15;font-weight:800;text-shadow:0 4px 18px rgba(0,0,0,.45)}}
h1 em{{font-style:normal;color:#ffd76a}}
.legend{{margin-top:12px;text-align:center;font-size:20px;color:rgba(255,255,255,.4)}}
.list{{margin-top:30px;display:flex;flex-direction:column}}
.hd{{display:flex;align-items:center;font-size:20px;font-weight:600;color:rgba(255,255,255,.5);padding:0 4px 10px;border-bottom:1px solid rgba(255,255,255,.16)}}
.hd .h1{{width:64px;flex:none;text-align:center}}
.hd .h2{{width:130px;flex:none}}
.hd .h3{{width:280px;flex:none;padding-left:14px}}
.hd .h4{{width:140px;flex:none;text-align:right;padding-left:36px}}
.hd .h5{{width:90px;flex:none;text-align:right;padding-left:20px}}
.row{{display:flex;align-items:center;height:{row_h}px;border-bottom:1px solid rgba(255,255,255,.07)}}
.rank{{width:46px;height:46px;flex:none;border-radius:10px;display:flex;align-items:center;justify-content:center;font-size:24px;font-weight:800;margin-left:9px}}
.rank.gold{{background:linear-gradient(135deg,#ffe08a,#f5a623);color:#3a2400}}
.rank.silver{{background:linear-gradient(135deg,#e5e7eb,#9ca3af);color:#1f2937}}
.rank.bronze{{background:linear-gradient(135deg,#f0b27a,#b45309);color:#fff}}
.rank.norm{{background:rgba(255,255,255,.12);color:#cbb8ff}}
.ic{{width:130px;flex:none;display:flex;justify-content:center}}
.row img{{width:120px;height:{img_h}px;object-fit:contain;background:rgba(255,255,255,.06);border-radius:8px;padding:4px}}
.meta{{width:280px;flex:none;padding-left:14px}}
.nm{{font-size:28px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.br{{font-size:19px;color:rgba(255,255,255,.55);margin-top:2px}}
.val{{width:140px;flex:none;text-align:right;padding-left:36px;font-size:30px;font-weight:800;color:#ffd76a}}
.ch{{width:90px;flex:none;text-align:right;padding-left:20px;font-size:24px;font-weight:700}}
table{{width:100%;border-collapse:collapse;font-size:26px}}
th{{color:rgba(255,255,255,.55);font-weight:600;text-align:left;padding:14px 10px;border-bottom:2px solid rgba(255,255,255,.15)}}
td{{padding:16px 10px;border-bottom:1px solid rgba(255,255,255,.08)}}
td.nm{{font-weight:700}}
td.num{{color:#ffd76a;font-weight:800;text-align:right}}
td.pr{{color:rgba(255,255,255,.75);text-align:right}}
td.gold{{color:#ffd76a;font-weight:800}}
table img{{width:100px;height:60px;object-fit:contain;background:rgba(255,255,255,.06);border-radius:8px;padding:3px}}
.foot{{position:absolute;top:1340px;left:60px;right:60px;text-align:center;font-size:20px;color:rgba(255,255,255,.42)}}
.foot b{{color:rgba(255,255,255,.65)}}
</style></head><body>
{watermark_html()}
<div class="brand">AI评车 <small>看懂车，不踩坑</small></div>
<div class="subtitle">{subtitle}</div>
<h1>{title_html}</h1>
{legend}
<div class="list">{body}</div>
<div class="foot">数据来源：懂车帝公开销量数据（零售量） · <b>AI评车</b>出品</div>
</body></html>'''

# ---------- 截图 ----------
def find_chromium():
    pats = [
        os.path.expanduser("~/Library/Caches/ms-playwright/*/chrome-mac/headless_shell"),
        os.path.expanduser("~/Library/Caches/ms-playwright/*/chrome-mac/chrome"),
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    ]
    if sys.platform == "win32":
        pats = [
            os.path.expanduser(r"~\AppData\Local\ms-playwright\*\chrome-win\headless_shell.exe"),
            os.path.expanduser(r"~\AppData\Local\ms-playwright\*\chrome-win\chrome.exe"),
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        ]
    for p in pats:
        hits = glob.glob(p)
        if hits:
            return sorted(hits)[-1]
    return None

def screenshot(html, png, height=1440):
    bin_ = find_chromium()
    if not bin_:
        raise SystemExit("未找到 Chromium，请按 README 安装 playwright 或 Chrome")
    # file:// 必须用绝对路径，否则 chromium 解析相对路径失败 → 截出空白图
    html_abs = os.path.abspath(html)
    subprocess.run([bin_, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                    f"--window-size=1080,{height}", "--screenshot=" + png, "file://" + html_abs],
                   capture_output=True, timeout=90)

# ---------- 文案生成 ----------
def fmt(n):
    n = int(n)
    if n >= 10000:
        return f"{n/10000:.1f}万"
    return f"{n:,}"

def month_label(slot, month):
    t = slot.get("time", "month")
    if t == "ytd":
        return f"{month[:4]}年累计"
    if t == "year":
        return f"{month[:4]}年"
    if t == "half_year":
        return "近半年"
    return f"{int(month[4:])}月"

def advice_line(kind):
    if "纯电" in kind:
        return "10-15万预算闭眼上看前几名，20万以上重点看名次稳的。"
    if "燃油" in kind:
        return "燃油车尽量选销量高的，保值率和维修网点都更有保障。"
    if "品牌" in kind or "比亚迪" in kind:
        return "同品牌内优先销量高的走量款，优惠和保值都更好。"
    if "黑马" in kind:
        return "黑马适合想抄底的朋友，但建议再观察1-2个月确认持续性。"
    if "对比" in kind or "vs" in kind:
        return "两种路线各有拥趸，按你的充电条件和长途频率选最稳。"
    return "预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。"

def sanitize_title(s):
    """视频号「短标题」规则：最少 6 字、最多 16 字；符号仅支持《》""：+？%℃，其余如 - / vs 需替换。"""
    s = s or ""
    s = s.replace("-", "到").replace("~", "到")
    s = s.replace("vs", "与").replace("VS", "与")
    # 兜底：仅保留中文、字母、数字、空格及允许符号；其余标点（含括号·等）剔除
    allowed = set('《》"\':+？%℃ ')
    out = []
    for ch in s:
        if ch.isalnum() or ch in allowed or "一" <= ch <= "鿿":
            out.append(ch)
    s = "".join(out)
    if len(s) > 16:
        s = s[:16]
    if len(s) < 6:
        s = (s + "销量榜")[:16]
    return s


def make_video_title(slot, month, rows, ev=None, fuel=None):
    """视频标题：平台限制 6–16 字、符号受限，按类型给精简模板，再 sanitize。"""
    ml = month_label(slot, month)
    kind = slot["kind"]
    ctype = slot["ctype"]
    if ctype == "price":
        band = slot.get("price_band", "").replace("-", "到")
        base = kind.split("(")[0]
        return sanitize_title(f"{band}万{base}销量榜")
    if ctype == "brand":
        return sanitize_title(f"{slot.get('brand_name') or kind}{ml}销量榜")
    if ctype == "ytd":
        return sanitize_title(f"{month[:4]}累计销量总榜")
    if ctype == "window":
        return sanitize_title(f"{ml}销量总榜")
    if ctype == "blackhorse":
        return sanitize_title(f"{ml}销量黑马榜")
    if ctype == "compare":
        return sanitize_title("新能源与燃油销量榜")
    return sanitize_title(f"{ml}{kind}销量榜")

def make_copy(slot, month, rows, ev=None, fuel=None):
    ml = month_label(slot, month)
    raw_tags = list(slot.get("tags", []))
    # 内容相关车的品牌标签：通用标签在前，品牌/品牌+车型在后（去重）
    seen = set()
    tags = []
    for t in raw_tags + gen_brand_tags(rows):
        if t and t not in seen:
            seen.add(t)
            tags.append(t)
    ctype = slot["ctype"]
    kind = slot["kind"]
    if ctype == "month_energy":
        champ = rows[0]
        climbers = [r for r in rows if r.get("climb")]
        bh = max(climbers, key=lambda r: r["climb"]) if climbers else None
        bh_note = f"，第{bh['rank']}名{full_name(bh)}（↑{bh['climb']}）才是真黑马" if bh else ""
        post_title = f"{ml}{kind}销量榜出炉！{full_name(champ)}卖{fmt(champ['count'])}台{bh_note}"
        body = (f"{ml}{kind}销量榜刚出炉，冠军{full_name(champ)}单月卖出{fmt(champ['count'])}台，势头很猛。\n"
                + (f"但真正值得关注的是第{bh['rank']}名——{full_name(bh)}，上个月还排第{bh['last_rank']}，这个月直接冲到第{bh['rank']}（↑{bh['climb']}），典型黑马。\n" if bh else "")
                + f"图里前{len(rows)}我都标了名次涨跌，红箭头越多说明势头越足。\n"
                + advice_line(kind)
                + "你的车排第几？评论区告诉我，下期出专门解读。\n"
                + " ".join("#" + t for t in tags))
        title_html = f"{ml}<em>{kind}</em>销量排行榜"
    elif ctype == "price":
        champ = rows[0]
        band = slot.get("price_band", "")
        base = kind.split("(")[0]
        post_title = f"预算{band}万买{base}怎么选？这张销量榜帮你闭眼入"
        n2 = full_name(rows[1]) if len(rows) > 1 else ""
        n3 = full_name(rows[2]) if len(rows) > 2 else ""
        body = (f"预算{band}万的朋友们看过来，{ml}这个价位的{base}销量榜我整理好了。\n"
                f"冠军{full_name(champ)}卖了{fmt(champ['count'])}台，闭眼入基本不踩坑。\n"
                f"第2、第3名分别是{n2}和{n3}，预算卡得紧的建议重点看前5。\n"
                + advice_line(kind)
                + "你在这个价位看中哪台？评论区聊聊。\n"
                + " ".join("#" + t for t in tags))
        title_html = f"{ml}<em>{kind}</em>销量榜"
    elif ctype == "brand":
        total = sum(r["count"] for r in rows)
        brand = slot.get("brand_name") or kind
        top3 = "、".join(f"{full_name(r)}（{fmt(r['count'])}台）" for r in rows[:3])
        post_title = f"{brand}{ml}卖出{fmt(total)}台！这些车型贡献最大"
        body = (f"{brand}{ml}战报来了，全系一共卖出{fmt(total)}台。\n"
                f"扛把子的三款是：{top3}。\n"
                "想买" + brand + "的朋友，优先看销量高的这几款，市场验证过的更稳。\n"
                + advice_line(kind)
                + "你是" + brand + "车主吗？评论区报个到。\n"
                + " ".join("#" + t for t in tags))
        title_html = f"{ml}<em>{brand}</em>销量战报"
    elif ctype == "ytd":
        champ = rows[0]
        post_title = f"{ml}销量总榜：{full_name(champ)}领跑，累计{fmt(champ['count'])}台"
        body = (f"{ml}累计销量总榜出炉，冠军{full_name(champ)}一口气卖了{fmt(champ['count'])}台，断层领先。\n"
                "前3分别是" + "、".join(f"{full_name(r)}（{fmt(r['count'])}台）" for r in rows[:3]) + "。\n"
                "年初到现在还在纠结买啥的，这张榜直接当购车清单用。\n"
                + advice_line(kind)
                + "你的车上榜了吗？评论区见。\n"
                + " ".join("#" + t for t in tags))
        title_html = f"{ml}<em>销量</em>总榜"
    elif ctype == "window":
        champ = rows[0]
        post_title = f"{ml}销量榜：{full_name(champ)}夺冠，卖{fmt(champ['count'])}台"
        body = (f"{ml}口径的销量榜来了，冠军{full_name(champ)}卖出{fmt(champ['count'])}台。\n"
                "拉长周期看，头部车型的地位其实很稳，闭眼跟大部队走不容易错。\n"
                + advice_line(kind)
                + "你更信单月还是长期数据？评论区说说。\n"
                + " ".join("#" + t for t in tags))
        title_html = f"{ml}<em>{kind}</em>销量榜"
    elif ctype == "blackhorse":
        champ = rows[0]
        post_title = f"{ml}销量黑马榜：{full_name(champ)}飙升{champ['climb']}名，最出乎意料"
        body = (f"{ml}这几款车排名飙升，是真正的黑马：\n"
                + "\n".join(f"第{i+1}名 {full_name(r)}：从第{r['last_rank']}冲到第{r['orig_rank']}（↑{r['climb']}）" for i, r in enumerate(rows[:5]))
                + "\n黑马往往意味着新款/降价/口碑发酵，想抄底的朋友可以重点盯。你看好哪匹黑马？评论区押注。\n"
                + " ".join("#" + t for t in tags))
        title_html = f"{ml}<em>销量黑马</em>排行榜"
    elif ctype == "compare":
        evc, fc = ev[0], fuel[0]
        diff = evc["count"] - fc["count"]
        post_title = f"新能源 vs 燃油：{ml}冠军差了{fmt(abs(diff))}台，谁更猛？"
        body = (f"{ml}新能源冠军{full_name(evc)}卖了{fmt(evc['count'])}台，燃油冠军{full_name(fc)}卖了{fmt(fc['count'])}台。\n"
                f"一边是新势力狂飙，一边是老牌选手守擂，差距{fmt(abs(diff))}台。\n"
                + advice_line(kind)
                + "两种路线你站哪边？评论区开辩。\n"
                + " ".join("#" + t for t in tags))
        title_html = f"{ml}<em>新能源 vs 燃油</em>"
    else:
        post_title = f"{ml}{kind}销量榜"
        body = f"{ml}{kind}销量榜见下图。\n" + " ".join("#" + t for t in tags)
        title_html = f"{ml}<em>{kind}</em>销量榜"
    return {"title_html": title_html, "post_title": post_title, "post_body": body,
            "tags": tags, "video_title": make_video_title(slot, month, rows, ev=ev, fuel=fuel)}

# ---------- 取数（按 slot 配方）----------
def build_rows(slot, month):
    if slot.get("style") == "compare":
        ev = fetch(month, ENERGY["pure_ev"], 30)[:slot.get("count", 5)]
        fl = fetch(month, ENERGY["fuel"], 30)[:slot.get("count", 5)]
        return ev, fl
    t = slot.get("time", "month")
    energy = ENERGY[slot.get("energy", "all")]
    cnt = slot.get("count", 10)
    band = slot.get("price_band")
    brand = slot.get("brand_id")
    if t == "ytd":
        rows = fetch_ytd(int(month[:4]), energy, cnt)
    elif t in ("year", "half_year"):
        code = TIME_CODE[t]
        n = 200 if slot.get("level") else max(cnt, 60)
        rows = fetch(code, energy, n)
        if band:
            rows = price_filter(rows, band)
        if brand:
            rows = [r for r in rows if r.get("brand_id") == brand]
        if slot.get("level"):
            rows = level_filter(rows, slot["level"])
        rows = rows[:cnt]
    else:
        # 品牌筛选走服务端参数（客户端截断会漏车型）
        n = 200 if slot.get("level") else max(cnt, 60)
        rows = fetch(month, energy, n, brand_id=brand)
        if band:
            rows = price_filter(rows, band)
        if slot.get("level"):
            rows = level_filter(rows, slot["level"])
        if slot.get("ctype") == "blackhorse":
            cand = []
            for r in rows:
                lr = r.get("last_rank") or 0
                climb = lr - r["rank"] if lr > 0 else 0
                if climb > 0:
                    r["climb"] = climb
                    r["orig_rank"] = r["rank"]
                    cand.append(r)
            cand.sort(key=lambda r: -r["climb"])
            rows = cand[:cnt]
            for i, r in enumerate(rows, 1):
                r["rank"] = i
        else:
            rows = rows[:cnt]
    return rows

# ---------- 单槽出图 + 写文案 ----------
def gen_slot(slot, month, img_path):
    if slot.get("style") == "compare":
        ev, fl = build_rows(slot, month)
        copy = make_copy(slot, month, ev, ev=ev, fuel=fl)
        title_html = copy["title_html"]
        sub = f"零售销量 · {month_label(slot, month)}"
        html = render_compare(ev, fl, title_html, sub)
        rows_for_h = max(len(ev), len(fl))
        per, base = 80, 760
        height = max(1500, base + rows_for_h * per * 2)
    else:
        rows = build_rows(slot, month)
        copy = make_copy(slot, month, rows)
        title_html = copy["title_html"]
        sub = f"零售销量 · {month_label(slot, month)}"
        style = slot.get("style", "bars")
        if style == "table":
            html = render_table(rows, title_html, sub, "辆")
        else:
            html = render_bars(rows, title_html, sub, "辆")
        # 视频号竖屏满幅 1080×1920，安全区布局（见 图片版式规范.md），不再动态增高
        height = 1920
    html_tmp = img_path + ".html"
    open(html_tmp, "w").write(html)
    screenshot(html_tmp, img_path, height)
    os.remove(html_tmp)
    return img_path, copy

# ---------- 旧：单模板入口 ----------
def load_templates():
    with open(os.path.join(ROOT, "config", "templates.json"), encoding="utf-8") as f:
        return json.load(f)

def ctype_from_style(tpl):
    if tpl["id"] == "T13":
        return "blackhorse"
    if tpl["id"] == "T14":
        return "compare"
    return "month_energy"

def run_template(tpl, month, count):
    if tpl.get("status") == "pending":
        raise SystemExit(f"模板【{tpl['name']}】依赖车型级别/燃油维度，需先解锁（见 README）。")
    p = tpl["params"]
    slot = {"time": p.get("time", "month"), "energy": p["energy"], "price_band": p.get("price_band"),
            "brand_id": p.get("brand_id"), "count": count or p.get("count", 12),
            "style": tpl.get("style", "bars"), "kind": tpl.get("kind", ""),
            "ctype": ctype_from_style(tpl), "tags": ["懂车帝", "销量榜", "购车指南"]}
    m = month or ("2026" if p.get("time") in ("ytd", "year") else "202609")
    if p.get("time") in ("ytd", "year"):
        m = m[:4]
    img = os.path.join(OUT, f"{tpl['id']}_{m}.png")
    img_path, copy = gen_slot(slot, m, img)
    md = f"# {copy['post_title']}\n\n{copy['post_body']}\n"
    open(os.path.join(OUT, f"{tpl['id']}_{m}.md"), "w", encoding="utf-8").write(md)
    print("生成完成 ->", img)

# ---------- 新：周计划批量 ----------
def write_weekly_posts(plan, collected, post_dir):
    week = plan["week"]
    L = []
    L.append(f"# {week} 发布文案总表（共 {len(collected)} 张图）\n")
    L.append("> 数据来源：网络公开销量数据（零售量），单位：辆。图片在 `images/` 目录，文件名与下表一一对应；D08 为备用/可替换日。\n")
    L.append("| 序号 | 文件名 | 日期/星期 | 时段 | 主题 | 短标题 | 图文标题 |")
    L.append("|------|--------|-----------|------|------|--------|----------|")
    for i, (slot, copy) in enumerate(collected, 1):
        fn = slot["file"] + ".png"
        d = slot.get("date", "")
        wd = slot.get("weekday", "")
        pub = "早" if slot.get("publish") == "morning" else "晚"
        L.append(f"| {i} | {fn} | {d} {wd} | {pub} | {slot.get('kind','')} | {copy.get('video_title','')} | {copy.get('post_title','')} |")
    L.append("")
    for i, (slot, copy) in enumerate(collected, 1):
        fn = slot["file"] + ".png"
        pub = "早" if slot.get("publish") == "morning" else "晚"
        L.append(f"## {i}. {fn}\n")
        L.append(f"**主题**：{slot.get('kind','')}　**时段**：{pub}（{slot.get('date','')} {slot.get('weekday','')}）\n")
        L.append(f"**短标题**：{copy.get('video_title','')}\n")
        L.append(f"**图文标题**：{copy.get('post_title','')}\n")
        L.append(f"**描述**：\n{copy.get('post_body','')}\n")
        L.append(f"**标签**：{' '.join('#' + t for t in copy.get('tags', []))}\n")
        L.append("")
    out = os.path.join(post_dir, f"{week}_发布文案.md")
    open(out, "w", encoding="utf-8").write("\n".join(L))
    return out

def cmd_plan(plan_path):
    with open(plan_path, encoding="utf-8") as f:
        plan = json.load(f)
    base = os.path.dirname(os.path.abspath(plan_path))
    img_dir = os.path.join(base, "images")
    post_dir = os.path.join(base, "posts")
    os.makedirs(img_dir, exist_ok=True)
    os.makedirs(post_dir, exist_ok=True)
    # 清理旧的逐张文案（改为按周单文件，避免 posts 目录散落十几份 md）
    for old in glob.glob(os.path.join(post_dir, "*.md")):
        try:
            os.remove(old)
        except Exception:
            pass
    month = plan["month"]
    print(f"周计划 {plan['week']}（数据月份 {month}，类型 {plan['type']}），共 {len(plan['slots'])} 张")
    ok, fail = 0, 0
    collected = []
    for slot in plan["slots"]:
        slug = slot["file"]
        img = os.path.join(img_dir, slug + ".png")
        try:
            _, copy = gen_slot(slot, month, img)
            collected.append((slot, copy))
            print("  ✓", slug)
            ok += 1
        except Exception as e:
            print(f"  ✗ {slug}  失败：{e}")
            fail += 1
    md_path = write_weekly_posts(plan, collected, post_dir)
    print(f"完成：成功 {ok} 张，失败 {fail} 张。图片在 {img_dir}；本周文案总表在 {md_path}")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--template", help="模板ID，如 T01")
    ap.add_argument("--month", help="YYYYMM 或 YYYY（年/累计），默认内置")
    ap.add_argument("--count", type=int)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--plan", help="周计划 plan.json 路径")
    args = ap.parse_args()
    if args.plan:
        cmd_plan(args.plan)
        return
    tpls = load_templates()["templates"]
    if args.list or not args.template:
        print("可用模板：")
        for t in tpls:
            flag = "✅" if t.get("status") != "pending" else "⏳待接口"
            print(f"  {t['id']}  {t['name']}  [{flag}]  {t['params']}")
        return
    tpl = next((t for t in tpls if t["id"] == args.template), None)
    if not tpl:
        raise SystemExit("模板不存在：" + args.template)
    run_template(tpl, args.month, args.count)

if __name__ == "__main__":
    main()
