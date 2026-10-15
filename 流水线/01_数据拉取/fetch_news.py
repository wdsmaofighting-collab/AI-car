#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI评车流水线 · 阶段1b：抓取懂车帝当日汽车热点资讯（免登录，绝不编造）
====================================================================
用法：
  python3 fetch_news.py                     # 抓取当天热点候选，默认 Top 10
  python3 fetch_news.py --top 10            # 明确条数
  python3 fetch_news.py --json out.json     # 指定输出路径

数据源：
  懂车帝首页 SSR 资讯流（https://www.dongchedi.com/）
  - 首页焦点图/卡片为编辑精选的重磅新车、热点对比、行业动态
  - 品牌官微（比亚迪/特斯拉/小米等）战报类内容会被懂车帝资讯流聚合转发
  - 单一权威源 = 懂车帝聚合流，保证数据可复核、不编造

选题标准（与《00_运营策略/热点事件定义与选题标准.md》一致）：
  - P1 榜单车动态：销量榜靠前车型的发布/换代/改款
  - P2 头部品牌事件：国内外 TOP 品牌（重点中国品牌）重大动作，好/坏皆可
  - P3 技术突破创新：固态电池/智驾/新平台等
  - P4~P6 支线：市场异动（降价/战报）、政策、产业出海
  评分 = 品牌权重(0-3) + 事件词(0-4) + 页面位置(0-2) + 时效(1)；≥6 分进候选池

输出：
  1) 终端打印 Top N 候选（序号 / ≤20字简介 / 原文链接）
  2) 保存 JSON 到 ./data/<YYYYMMDD>_hotnews_topN.json
     items[]: title / brief(≤20字) / url / image / score / tag(支柱标签)
"""
import argparse, datetime, json, os, re, sys, urllib.request

UA = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/126.0 Safari/537.36",
    "Referer": "https://www.dongchedi.com/",
}
HOME_URL = "https://www.dongchedi.com/"

# 广告/无关标题黑名单（出现即剔除）
BLACK = ("logo", "副本", "再替换素材", "二手车卖车指南", "卡丁车公开课", "懂车帝", "进圈热聊", "车友进圈")
DROP_RE = re.compile(r"已有\d+车友|进圈|热聊新车")

# 重点品牌表（超一线 = 3 分；一线 = 2 分；其余 TOP = 1 分）
TIER1 = ("比亚迪", "特斯拉", "小米", "问界", "鸿蒙智行", "丰田", "大众")
TIER2 = ("吉利", "奇瑞", "长安", "长城", "哈弗", "五菱", "红旗", "蔚来", "理想", "小鹏", "零跑",
         "极氪", "领克", "奔驰", "宝马", "奥迪", "保时捷", "本田", "日产", "别克", "福特",
         "捷豹", "路虎", "沃尔沃", "凯迪拉克", "雷克萨斯", "现代", "起亚", "智己", "深蓝", "埃安")
TIER3 = ("捷途", "星途", "银河", "腾势", "方程豹", "仰望", "阿维塔", "岚图", "乐道", "哪吒",
         "坦克", "宝骏", "标致", "雪铁龙", "斯柯达", "马自达", "斯巴鲁", "mini", "smart",
         "法拉利", "兰博基尼", "玛莎拉蒂", "劳斯莱斯", "宾利", "迈凯伦", "讴歌", "英菲尼迪",
         "广汽", "上汽", "东风", "北汽", "一汽", "江铃", "长城炮")

# 事件词权重
EVENT_WORDS = [
    (r"上市|发布|亮相|首发|预售|下线", 3, "发布"),
    (r"换代|改款|新款|中期改款", 3, "换代"),
    (r"销量|战报|交付|万辆|破纪录|破万", 2, "销量"),
    (r"降价|涨价|优惠|调价|补贴", 2, "价格"),
    (r"召回|停产|自燃|事故|刹车|维权|投诉", 2, "事件"),
    (r"智驾|智能驾驶|NOA|固态电池|超充|续航|增程|混动|新平台|架构|一体压铸", 3, "技术"),
    (r"出口|出海|海外|工厂|产能", 2, "产业"),
    (r"对比|对标|差距", 1, "对比"),
    (r"售价|价格|起售", 1, "价格"),
]


def brand_score(title):
    for b in TIER1:
        if b.lower() in title.lower():
            return 3, b
    for b in TIER2:
        if b.lower() in title.lower():
            return 2, b
    for b in TIER3:
        if b.lower() in title.lower():
            return 1, b
    return 0, None


def event_score(title):
    best = (0, "")
    for pat, w, tag in EVENT_WORDS:
        if re.search(pat, title):
            if w > best[0]:
                best = (w, tag)
    return best


def brief_of(title, limit=20):
    """生成 ≤limit 字的简介：标题截断并清理尾部标点"""
    t = re.sub(r"[·•，。,。!！?？\s]+$", "", title.strip())
    if len(t) <= limit:
        return t
    cut = t[: limit]
    # 避免截断成半个词：截到最后一个中文字符/字母组边界
    m = re.search(r"[\u4e00-\u9fff]$", cut)
    if not m:
        cut = re.sub(r"[a-zA-Z0-9]+$", "", cut)
    return cut.rstrip("，。、:： ")


def fetch_home():
    req = urllib.request.Request(HOME_URL, headers=UA)
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8", "ignore")


def extract_candidates(html):
    """提取候选事件（title/url/image），带页面位置索引"""
    cands = []
    seen = set()

    # 1) 焦点图/卡片：img alt 即标题，邻近 <a href> 为文章链接
    for m in re.finditer(r'<a href="(/ugc/article/\d+|/article/\d+|https?://\S+)"[^>]*>(?:(?!</a>).)*?alt="([^"]{6,60})"', html, re.S):
        href, alt = m.group(1), m.group(2).strip()
        if not alt or any(b in alt for b in BLACK) or DROP_RE.search(alt):
            continue
        if alt in seen:
            continue
        seen.add(alt)
        url = "https://www.dongchedi.com" + href if href.startswith("/") else href
        img = ""
        im = re.search(r'<img[^>]*src="([^"]+)"[^>]*alt="' + re.escape(alt) + r'"', m.group(0))
        if im:
            img = im.group(1)
        cands.append({"title": alt, "url": url, "image": img, "pos": len(cands)})

    # 2) 卡片标题文本（含事件词即可）
    seen_t = set()
    for m in re.finditer(r'>([^<>{}]{8,50})<', html):
        t = m.group(1).strip()
        if not re.search(r'[\u4e00-\u9fff]', t) or not re.search(r'上市|发布|亮相|首发|预售|换代|改款|销量|战报|交付|万辆|降价|涨价|召回|停产|智驾|固态|超充|增程|出口|工厂|对比|对标', t):
            continue
        if any(b in t for b in BLACK) or t in seen_t:
            continue
        seen_t.add(t)
        cands.append({"title": t, "url": "", "image": "", "pos": len(cands)})

    return cands


def score_and_pick(cands, top):
    """评分并取 Top N"""
    scored = []
    for c in cands:
        bs, bname = brand_score(c["title"])
        ew, etag = event_score(c["title"])
        if bs == 0 and ew == 0:
            continue  # 无品牌无事件 → 剔除
        pos_score = max(0, 2 - c["pos"] * 0.5)  # 越靠前分越高
        total = bs + ew + pos_score + 1  # +1 时效
        if total < 6:
            continue
        scored.append({
            "title": c["title"],
            "brief": brief_of(c["title"]),
            "url": c["url"],
            "image": c["image"],
            "score": round(total, 1),
            "tag": etag or ("品牌" if bname else ""),
            "brand": bname or "",
        })
    scored.sort(key=lambda x: -x["score"])
    return scored[:top]


def main():
    ap = argparse.ArgumentParser(description="抓取懂车帝当日热点候选（评分制）")
    ap.add_argument("--top", type=int, default=10, help="保留候选条数")
    ap.add_argument("--json", default="", help="JSON 输出路径")
    args = ap.parse_args()

    html = fetch_home()
    cands = extract_candidates(html)
    if not cands:
        print("⚠ 未抓到资讯，请检查网络或懂车帝页面结构变化", file=sys.stderr)
        sys.exit(1)
    out = score_and_pick(cands, args.top)
    if not out:
        print("⚠ 候选评分后为空（无≥6分事件），可适当调低阈值", file=sys.stderr)
        sys.exit(1)

    today = datetime.date.today().strftime("%Y%m%d")
    path = args.json or os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", f"{today}_hotnews_top{len(out)}.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    payload = {
        "source": "https://www.dongchedi.com/",
        "fetched_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "note": "数据来自懂车帝首页资讯流（编辑精选），按热点定义评分，未做任何编造",
        "rule": "评分=品牌(0-3)+事件词(0-4)+位置(0-2)+时效(1)，≥6分入候选池",
        "items": out,
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"✅ 今日热点候选 Top {len(out)}（来源：懂车帝资讯流 | 按热点定义评分）")
    for i, r in enumerate(out, 1):
        tag = f"[{r['tag']}]" if r["tag"] else ""
        print(f"  {i}. {r['brief']} {tag} {r['score']}分")
        if r["url"]:
            print(f"      {r['url']}")
    print(f"\n已保存: {path}")


if __name__ == "__main__":
    main()
