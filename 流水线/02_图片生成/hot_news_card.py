#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI评车流水线 · 阶段2b：热点新闻卡片图生成（与榜单图同视觉体系）
================================================================
用法：
  python3 hot_news_card.py ../01_数据拉取/data/20261015_hotnews_top6.json [--out output/20261015_热点.png] [--top 5] [--title 今日汽车热点]

输入：fetch_news.py 产出的 JSON（含 items[].title / url / image）
输出：1080x1440 竖版 PNG（深紫金风格，与榜单图统一）
数据：仅使用输入 JSON 中的真实标题，绝不编造
依赖：同 generate.py（本地 Chromium headless 截图）
"""
import argparse, datetime, json, os, subprocess, sys, glob

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "output")
os.makedirs(OUT, exist_ok=True)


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


def render(html, png, height=1440):
    bin_ = find_chromium()
    if not bin_:
        raise SystemExit("未找到 Chromium，请按 README 安装 playwright 或 Chrome")
    html_abs = os.path.abspath(html)
    subprocess.run([bin_, "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                    f"--window-size=1080,{height}", "--screenshot=" + png, "file://" + html_abs],
                   capture_output=True, timeout=90)


def build_page(items, title, date_label):
    rows = ""
    for i, it in enumerate(items, 1):
        gold = 'style="background:linear-gradient(135deg,#ffe08a,#f5a623);color:#3a2400"' if i <= 1 else 'style="background:rgba(255,255,255,.12);color:#cbb8ff"'
        rows += f'''<div class="row">
  <div class="rank" {gold}>{i}</div>
  <div class="txt"><div class="nm">{esc(it["title"])}</div></div>
</div>'''
    return f'''<!DOCTYPE html><html><head><meta charset="utf-8"><style>
*{{margin:0;padding:0;box-sizing:border-box;font-family:"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif}}
body{{position:relative;width:1080px;min-height:1440px;background:radial-gradient(130% 100% at 18% 0%,#2e2150 0%,#221843 42%,#120d22 100%);color:#fff;padding:70px 60px 60px;display:flex;flex-direction:column}}
body>*{{position:relative;z-index:1}}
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
    ap.add_argument("--top", type=int, default=5, help="最多条数")
    ap.add_argument("--title", default="今日汽车热点", help="卡片主标题")
    args = ap.parse_args()

    data = json.load(open(args.json, encoding="utf-8"))
    items = data.get("items", [])[: args.top]
    if not items:
        raise SystemExit("JSON 中没有 items")

    today = datetime.date.today()
    date_label = f"{today.year}年{today.month}月{today.day}日"
    out = args.out or os.path.join(OUT, f"{today.strftime('%Y%m%d')}_热点_top{len(items)}.png")

    html_tmp = os.path.join(OUT, "_hot_news_tmp.html")
    with open(html_tmp, "w", encoding="utf-8") as f:
        f.write(build_page(items, args.title, date_label))
    render(html_tmp, out, height=1440)
    os.remove(html_tmp)
    print(f"✅ 热点卡片已生成: {out}（{len(items)} 条，来源：懂车帝资讯流）")
    for i, it in enumerate(items, 1):
        print(f"  {i}. {it['title']}")


if __name__ == "__main__":
    main()
