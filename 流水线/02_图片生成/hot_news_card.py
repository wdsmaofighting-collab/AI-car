#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI评车流水线 · 阶段2b：热点新闻卡片图生成（与榜单图同视觉体系）
================================================================
用法：
  python3 hot_news_card.py ../01_数据拉取/data/<hotnews>.json [--top 1|3|5] [--out out.png] [--title 标题]

版式：
  --top 1  单条「精装版」：事件标题 + 官方车型图（榜单反查真实图）+ 价格区间 + 月销量 + 标签
           数据全部来自 fetch_news.py 的 JSON（懂车帝真实数据），无图/无价格则自动省略该行
  --top>1  多条「列表版」：Top N 标题列表

依赖：同 generate.py（本地 Chromium headless 截图）
"""
import argparse, datetime, json, os, subprocess, sys, glob, urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "output")
CACHE = os.path.join(ROOT, "assets", "cache")
os.makedirs(OUT, exist_ok=True)
os.makedirs(CACHE, exist_ok=True)

# 品牌小图标素材库（铁律：图内必须有品牌小图标）——与 rank_anim_video.py 共用同一逻辑
LOGO_DIR = os.path.join(ROOT, "assets", "brand_logos")
BRAND_ALIAS = {
    "吉利汽车": "吉利", "零跑汽车": "零跑", "小鹏汽车": "小鹏", "理想汽车": "理想",
    "五菱汽车": "五菱", "深蓝汽车": "深蓝", "AITO问界": "问界", "小米汽车": "小米",
    "奇瑞QQ": "奇瑞QQ", "名爵": "MG", "MG汽车": "MG", "特斯拉汽车": "特斯拉",
    "长安汽车": "长安", "哈弗汽车": "哈弗", "比亚迪汽车": "比亚迪", "丰田汽车": "丰田",
    "大众汽车": "大众", "本田汽车": "本田", "宝马汽车": "宝马", "奥迪汽车": "奥迪",
    "奔驰汽车": "奔驰", "红旗汽车": "红旗", "蔚来汽车": "蔚来", "极氪汽车": "极氪",
    "领克汽车": "领克", "别克汽车": "别克", "福特汽车": "福特", "捷途汽车": "捷途",
    "方程豹汽车": "方程豹", "埃安汽车": "埃安", "坦克汽车": "坦克", "奔腾汽车": "奔腾",
    "长安启源汽车": "长安启源", "吉利银河汽车": "吉利银河", "华境汽车": "华境",
    "firefly萤火虫": "firefly萤火虫",
}

def brand_logo_path(brand_name):
    if not brand_name:
        return ""
    key = (BRAND_ALIAS.get(brand_name) or brand_name).strip()
    for cand in (key, key.replace("汽车", ""), key.replace("汽车", "").replace("品牌", "")):
        p = os.path.join(LOGO_DIR, cand + ".png")
        if os.path.exists(p):
            return "file://" + p
    return ""

def brand_logo_html(brand_name, size=30):
    p = brand_logo_path(brand_name)
    if p:
        return f'<span class="bl"><img src="{p}" alt=""></span>'
    ch = (brand_name or "车")[0]
    return f'<span class="bl bl-fallback">{ch}</span>'

UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"}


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


def esc(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def download_img(tag, url):
    """下载配图到本地缓存，返回 file:// 路径（失败返回空）"""
    if not url:
        return ""
    if not url.startswith("http"):
        url = "https:" + url
    ext = ".png" if "png" in url else ".jpg"
    p = os.path.join(CACHE, f"{tag}{ext}")
    if not os.path.exists(p) or os.path.getsize(p) == 0:
        try:
            req = urllib.request.Request(url, headers=UA)
            data = urllib.request.urlopen(req, timeout=15).read()
            if len(data) > 2000:
                with open(p, "wb") as f:
                    f.write(data)
        except Exception:
            return ""
    return p if os.path.exists(p) and os.path.getsize(p) > 2000 else ""


def load_series_data(series_id):
    """读取懂车帝车型页数据（data/series_<id>.json，浏览器抓取沉淀），合并到卡片"""
    if not series_id:
        return None
    p = os.path.join(ROOT, "..", "01_数据拉取", "data", f"series_{series_id}.json")
    p = os.path.abspath(p)
    if not os.path.exists(p):
        return None
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return None


def fmt_price(mn, mx):
    if not mn or not mx:
        return ""
    if mn == mx:
        return f"{mn}万"
    return f"{mn}~{mx}万"


def fmt_sale(n):
    n = int(n or 0)
    if n >= 10000:
        return f"{n/10000:.1f}万辆"
    if n > 0:
        return f"{n:,}辆"
    return ""


def render(html, png, height=1440):
    bin_ = find_chromium()
    if not bin_:
        raise SystemExit("未找到 Chromium，请按 README 安装 playwright 或 Chrome")
    html_abs = os.path.abspath(html)
    subprocess.run([bin_, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                    f"--window-size=1080,{height}", "--screenshot=" + png, "file://" + html_abs],
                   capture_output=True, timeout=90)


# ---------- 版式一：单条精装版（车图 + 价格 + 销量 + 标签） ----------
def build_single(it, title, date_label):
    # 合并懂车帝车型页专属数据（若候选带 series_id 且已沉淀系列数据文件）
    sd = load_series_data(it.get("series_id"))
    car_img_src = ""
    if sd and sd.get("image"):
        p = os.path.join(ROOT, sd["image"])  # series 数据中的 image 为相对 02_图片生成 的路径
        if os.path.exists(p):
            car_img_src = p
    img_path = car_img_src or download_img("news_car", it.get("car_image") or it.get("image"))
    img_tag = f'<img class="car" src="file://{img_path}">' if img_path else '<div class="car car-empty">🚗 新车速递</div>'

    # 价格优先级：车型页专属价 > 榜单反查价
    mn, mx = None, None
    if sd and sd.get("price_min"):
        mn, mx = sd["price_min"], sd.get("price_max")
    elif it.get("min_price"):
        mn, mx = it.get("min_price"), it.get("max_price")
    price = fmt_price(mn, mx)

    # 亮点参数（车型页专属）
    hl_html = ""
    if sd and sd.get("highlights"):
        cells = "".join(f'<div class="hl"><span class="hv">{esc(h)}</span></div>' for h in sd["highlights"])
        hl_html = f'<div class="hlwrap">{cells}</div>'

    chips = []
    brand = (sd or {}).get("brand") or it.get("brand")
    if brand:
        chips.append(f'<span class="chip">{brand_logo_html(brand, 30)}<b>{esc(brand)}</b></span>')
    if it.get("tag"):
        chips.append(f'<span class="chip">{esc(it["tag"])}</span>')
    if price:
        chips.append(f'<span class="chip price">{esc(price)}</span>')
    sale = fmt_sale(it.get("sale_count"))
    if sale:
        chips.append(f'<span class="chip sale">{esc(sale)}<span class="sub">月销</span></span>')
    chips_html = "".join(chips) if chips else '<span class="chip">懂车帝资讯</span>'

    big_title = esc(title) if title else esc(it["brief"])
    return f'''<!DOCTYPE html><html><head><meta charset="utf-8"><style>
*{{margin:0;padding:0;box-sizing:border-box;font-family:"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif}}
body{{position:relative;width:1080px;min-height:1440px;background:radial-gradient(130% 100% at 18% 0%,#2e2150 0%,#221843 42%,#120d22 100%);color:#fff;padding:64px 60px 56px;display:flex;flex-direction:column}}
.brand{{font-size:28px;color:#ffd76a;font-weight:700;letter-spacing:2px}}
.brand small{{color:rgba(255,255,255,.55);font-weight:400;margin-left:10px;font-size:21px}}
h1{{font-size:58px;line-height:1.3;margin-top:18px;font-weight:800;text-shadow:0 4px 18px rgba(0,0,0,.45)}}
.date{{margin-top:12px;font-size:22px;color:rgba(255,255,255,.5)}}
.car{{width:100%;height:620px;object-fit:cover;border-radius:22px;margin-top:30px;box-shadow:0 18px 46px rgba(0,0,0,.5);background:rgba(255,255,255,.06)}}
.car-empty{{display:flex;align-items:center;justify-content:center;font-size:44px;font-weight:700;color:rgba(255,255,255,.35);background:linear-gradient(150deg,rgba(255,255,255,.07),rgba(255,255,255,.02))}}
.chips{{display:flex;gap:16px;flex-wrap:wrap;margin-top:28px}}
.chip{{padding:10px 22px;border-radius:999px;background:rgba(255,255,255,.12);font-size:26px;font-weight:600;color:#fff;display:inline-flex;align-items:center;gap:10px}}
.chip b{{font-weight:600}}
/* 品牌小图标（铁律）：白底圆形容器内嵌 logo，无素材用首字圆徽兜底 */
.bl{{width:30px;height:30px;flex:none;border-radius:50%;background:#fff;display:inline-flex;align-items:center;justify-content:center;overflow:hidden;box-shadow:0 1px 4px rgba(0,0,0,.35)}}
.bl img{{width:80%;height:80%;object-fit:contain;background:transparent;padding:0;border-radius:0}}
.bl-fallback{{background:linear-gradient(135deg,#ffe08a,#f5a623);color:#2a1b05;font-size:15px;font-weight:800}}
.chip.price{{background:linear-gradient(135deg,#ffe08a,#f5a623);color:#3a2400}}
.chip.sale{{background:rgba(124,255,178,.16);color:#7CFFB2}}
.chip .sub{{font-size:18px;margin-left:6px;opacity:.7}}
.hlwrap{{display:flex;gap:16px;flex-wrap:wrap;margin-top:26px}}
.hl{{flex:1 1 200px;min-width:0;padding:16px 10px;border-radius:14px;background:rgba(255,255,255,.08);text-align:center;border:1px solid rgba(255,255,255,.1)}}
.hv{{font-size:26px;font-weight:700;color:#ffd76a;line-height:1.3}}
.foot{{margin-top:auto;padding-top:28px;border-top:1px solid rgba(255,255,255,.14);font-size:22px;color:rgba(255,255,255,.55)}}
.foot b{{color:#ffd76a;font-weight:700}}
</style></head><body>
  <div class="brand">AI评车 <small>说真的还得看真数据</small></div>
  <h1>{big_title}</h1>
  <div class="date">{date_label} · 懂车帝资讯</div>
  {img_tag}
  <div class="chips">{chips_html}</div>
  {hl_html}
  <div class="foot">数据来源：<b>懂车帝</b>（dongchedi.com 车型页与销量数据）｜关注 AI评车，每天看懂车圈大事</div>
</body></html>'''


# ---------- 版式二：多条列表版 ----------
def build_list(items, title, date_label):
    rows = ""
    for i, it in enumerate(items, 1):
        gold = 'style="background:linear-gradient(135deg,#ffe08a,#f5a623);color:#3a2400"' if i <= 1 else 'style="background:rgba(255,255,255,.12);color:#cbb8ff"'
        rows += f'''<div class="row">
  <div class="rank" {gold}>{i}</div>
  <div class="txt"><div class="nm">{esc(it["brief"] or it["title"])}</div></div>
</div>'''
    return f'''<!DOCTYPE html><html><head><meta charset="utf-8"><style>
*{{margin:0;padding:0;box-sizing:border-box;font-family:"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif}}
body{{position:relative;width:1080px;min-height:1440px;background:radial-gradient(130% 100% at 18% 0%,#2e2150 0%,#221843 42%,#120d22 100%);color:#fff;padding:70px 60px 60px;display:flex;flex-direction:column}}
.brand{{font-size:28px;color:#ffd76a;font-weight:700;letter-spacing:2px}}
.brand small{{color:rgba(255,255,255,.55);font-weight:400;margin-left:10px;font-size:21px}}
h1{{font-size:64px;line-height:1.2;margin-top:18px;text-shadow:0 4px 18px rgba(0,0,0,.45)}}
h1 em{{font-style:normal;color:#ffd76a}}
.sub{{margin-top:14px;font-size:22px;color:rgba(255,255,255,.5)}}
.list{{flex:1;display:flex;flex-direction:column;justify-content:center;gap:34px;margin-top:36px}}
.row{{display:flex;align-items:center;gap:22px}}
.rank{{width:76px;height:76px;flex:none;border-radius:16px;display:flex;align-items:center;justify-content:center;font-size:38px;font-weight:800;box-shadow:0 6px 18px rgba(0,0,0,.3)}}
.txt{{flex:1}}
.nm{{font-size:40px;font-weight:700;line-height:1.35;text-shadow:0 2px 10px rgba(0,0,0,.35)}}
.foot{{margin-top:44px;padding-top:22px;border-top:1px solid rgba(255,255,255,.14);font-size:22px;color:rgba(255,255,255,.55)}}
.foot b{{color:#ffd76a;font-weight:700}}
</style></head><body>
  <div class="brand">AI评车 <small>说真的还得看真数据</small></div>
  <h1>{esc(title)}<br><em>{date_label}</em></h1>
  <div class="sub">懂车帝资讯精选 · 昨日+今日车圈大事</div>
  <div class="list">{rows}</div>
  <div class="foot">数据来源：<b>懂车帝</b>（dongchedi.com 资讯流）｜关注 AI评车，每天看懂车圈大事</div>
</body></html>'''


def main():
    ap = argparse.ArgumentParser(description="热点新闻卡片图生成")
    ap.add_argument("json", help="fetch_news.py 输出的 JSON")
    ap.add_argument("--out", default="", help="PNG 输出路径")
    ap.add_argument("--top", type=int, default=5, help="条数（1=单条精装版）")
    ap.add_argument("--title", default="", help="卡片主标题（--top 1 时覆盖为事件大标题）")
    args = ap.parse_args()

    data = json.load(open(args.json, encoding="utf-8"))
    items = data.get("items", [])[: args.top]
    if not items:
        raise SystemExit("JSON 中没有 items")

    today = datetime.date.today()
    date_label = f"{today.year}年{today.month}月{today.day}日"
    out = args.out or os.path.join(OUT, f"{today.strftime('%Y%m%d')}_热点_top{len(items)}.png")

    if len(items) == 1:
        html_body = build_single(items[0], args.title, date_label)
    else:
        html_body = build_list(items, args.title or "今日汽车热点", date_label)

    html_tmp = os.path.join(OUT, "_hot_news_tmp.html")
    with open(html_tmp, "w", encoding="utf-8") as f:
        f.write(html_body)
    render(html_tmp, out, height=1440)
    os.remove(html_tmp)
    print(f"✅ 热点卡片已生成: {out}（{len(items)} 条，来源：懂车帝）")
    for it in items:
        extra = ""
        if it.get("match_series"):
            extra = f" ｜车图+{fmt_price(it.get('min_price'), it.get('max_price'))}+{fmt_sale(it.get('sale_count'))}"
        print(f"  - {it.get('brief') or it['title']}{extra}")


if __name__ == "__main__":
    main()
