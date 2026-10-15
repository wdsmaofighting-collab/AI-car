#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI评车流水线 · 阶段1b：抓取懂车帝当日汽车热点资讯（免登录，绝不编造）
====================================================================
用法：
  python3 fetch_news.py                     # 抓取当天热点，默认 Top 8
  python3 fetch_news.py --top 5             # 只保留 5 条
  python3 fetch_news.py --json out.json     # 指定输出路径

数据源：
  懂车帝首页 SSR 资讯流（https://www.dongchedi.com/）
  - 首页焦点图/卡片为编辑精选的重磅新车、热点对比、行业动态
  - 提取真实标题 + 文章链接 + 配图，按页面出现顺序（即热度排序）取 Top N
  - 品牌官微（比亚迪/特斯拉/小米等）战报类内容会被懂车帝资讯流聚合转发，
    故本脚本以懂车帝聚合流为单一权威源，保证数据可复核、不编造

输出：
  1) 终端打印可读列表（含序号/标题/链接）
  2) 保存 JSON 到 ./data/<YYYYMMDD>_hotnews_topN.json
    字段：title / url / image / summary(标题衍生) / fetched_at
"""
import argparse, datetime, json, os, re, sys, urllib.request

UA = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/126.0 Safari/537.36",
    "Referer": "https://www.dongchedi.com/",
}
HOME_URL = "https://www.dongchedi.com/"

# 广告/无关标题黑名单（出现即跳过）
BLACK = ("logo", "副本", "再替换素材", "二手车卖车指南", "普拉多", "卡丁车公开课", "懂车帝", "进圈热聊", "车友进圈")
DROP_RE = re.compile(r"已有\d+车友|进圈|热聊新车")


def fetch_home():
    req = urllib.request.Request(HOME_URL, headers=UA)
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8", "ignore")


def extract_news(html):
    """从首页 HTML 提取 (title, url, image) 列表，按出现顺序（热度）"""
    rows = []
    seen = set()

    # 1) 焦点图/卡片：img alt 即标题，邻近 <a href> 为文章链接
    #    结构：<a href="/article/123" ...><div><img alt="标题" .../></div></a>
    for m in re.finditer(r'<a href="(/ugc/article/\d+|/article/\d+|https?://\S+)"[^>]*>(?:(?!</a>).)*?alt="([^"]{6,60})"', html, re.S):
        href, alt = m.group(1), m.group(2).strip()
        if not alt or any(b in alt for b in BLACK) or DROP_RE.search(alt):
            continue
        url = "https://www.dongchedi.com" + href if href.startswith("/") else href
        key = alt
        if key in seen:
            continue
        seen.add(key)
        img = ""
        im = re.search(r'<img[^>]*src="([^"]+)"[^>]*alt="' + re.escape(alt) + r'"', m.group(0))
        if im:
            img = im.group(1)
        rows.append({"title": alt, "url": url, "image": img, "summary": alt})

    # 2) 其他卡片标题文本（div/span 内 8-50 字，含 上市/发布/销量/交付/降价/预售/召回/万辆/新车 关键词）
    seen_t = set()
    for m in re.finditer(r'>([^<>{}]{10,50})<', html):
        t = m.group(1).strip()
        if not re.search(r'[\u4e00-\u9fff]', t) or not re.search(r'上市|发布|交付|销量|战报|召回|降价|预售|万辆|新车|售价|对标|亮相', t):
            continue
        if any(b in t for b in BLACK) or t in seen_t:
            continue
        seen_t.add(t)
        rows.append({"title": t, "url": "", "image": "", "summary": t})

    return rows


def main():
    ap = argparse.ArgumentParser(description="抓取懂车帝当日热点资讯")
    ap.add_argument("--top", type=int, default=8, help="保留条数")
    ap.add_argument("--json", default="", help="JSON 输出路径")
    args = ap.parse_args()

    html = fetch_home()
    rows = extract_news(html)
    if not rows:
        print("⚠ 未抓到资讯，请检查网络或懂车帝页面结构变化", file=sys.stderr)
        sys.exit(1)

    # 去重（标题相似度简化：精确去重即可）
    seen = set()
    out = []
    for r in rows:
        if r["title"] in seen:
            continue
        seen.add(r["title"])
        out.append(r)
        if len(out) >= args.top:
            break

    today = datetime.date.today().strftime("%Y%m%d")
    path = args.json or os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", f"{today}_hotnews_top{len(out)}.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    payload = {
        "source": "https://www.dongchedi.com/",
        "fetched_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "note": "数据来自懂车帝首页资讯流（编辑精选），未做任何编造",
        "items": out,
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"✅ 今日热点资讯 Top {len(out)}（来源：懂车帝首页资讯流）")
    for i, r in enumerate(out, 1):
        print(f"  {i}. {r['title']}")
        if r["url"]:
            print(f"      {r['url']}")
    print(f"\n已保存: {path}")


if __name__ == "__main__":
    main()
