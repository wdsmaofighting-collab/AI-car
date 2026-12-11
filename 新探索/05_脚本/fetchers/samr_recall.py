# -*- coding: utf-8 -*-
"""A1 召回避坑榜的数据管道。

市场监管总局的列表页是异步接口（POST build/unit，现返回 500），正文页可直接 GET。
所以这里走两条路：
    自动：读 inbox/recall/urls.txt 里的正文 URL，逐条抓取解析（有 URL 就能跑）
    投递：把另存的列表页 / 正文页 .html 丢进 inbox/recall/，脚本自动提取 URL 并解析

一篇公告常含多个召回编号（"一、…二、…"），按编号切分成多条。
台账主键：召回编号。
"""
import os
import re

import base as B

SUB = "recall"
LEDGER = "台账_召回.csv"
FIELDS = ["公告日期", "企业", "品牌", "车型", "召回编号",
          "数量", "缺陷原因", "召回措施", "来源"]

CODE_SPLIT = re.compile(r"召回编号\s*([A-Z]\d{4}[A-Z]\d{4}[A-Z])\s*[：:]")
QTY_RE = re.compile(r"共计\s*([\d,]+)\s*辆")
DATE_RE = re.compile(r"发布时间[：:]\s*(\d{4}-\d{2}-\d{2})")
ART_RE = re.compile(r"(https?://[^\"'\s]+?/art/\d{4}/art_[0-9a-f]{32}\.html)")
CORP_RE = re.compile(r"([\u4e00-\u9fa5A-Za-z（）()]{2,32}?(?:有限公司|集团|工厂|株式会社))")

BRANDS = ("福特|奔驰|宝马|奥迪|大众|丰田|本田|日产|别克|雪佛兰|凯迪拉克|沃尔沃|"
          "路虎|捷豹|保时捷|特斯拉|比亚迪|吉利|奇瑞|长安|长城|哈弗|小鹏|蔚来|"
          "理想|零跑|哪吒|极氪|领克|斯巴鲁|三菱|马自达|现代|起亚|标致|雪铁龙|"
          "Jeep|林肯|英菲尼迪|讴歌|雷克萨斯|捷尼赛思|smart|MINI|劳斯莱斯|宾利|"
          "法拉利|玛莎拉蒂|兰博基尼|阿斯顿马丁|五菱|宝骏|荣威|名爵|红旗|东风|"
          "解放|传祺|埃安|深蓝|启源|欧尚|捷途|星途|坦克|魏牌|岚图|极狐|问界|智界")


def _clean_corp(s):
    return re.sub(r"\s+", "", s or "").strip(" 　、，。0123456789一二三四五六七八九十")


def _brand_of(corp, model=""):
    """企业名 → 品牌名：去括号、去后缀、去地名前缀；再用品牌词表兜底。"""
    b = re.sub(r"[（(][^）)]*[)）]", "", corp or "")
    b = re.sub(r"(汽车|投资|贸易|控股|集团|股份|制造|销售|服务|技术|研发)+.*$", "", b)
    b = re.sub(r"^(北京|上海|广州|深圳|一汽|东风|上汽|广汽|华晨|奇瑞|长安|江铃|"
               r"长城|北汽|江淮|东南|郑州|南京|沈阳|天津|重庆|江铃)", "", b)
    b = b.strip()
    if b and b not in ("中国",):
        return b
    m = re.search(BRANDS, model or corp or "")
    return m.group(0) if m else (corp or "")[:6]


def _reason(body):
    m = re.search(r"本次召回范围内的?部分?(?:车辆|汽车)?[，,、]?(.{6,220}?)"
                  r"(?:，存在|。存在|，极端|。极端|，可能|。可能|，导致|。导致)", body)
    if m:
        return m.group(1).strip(" ，。")
    m = re.search(r"由于(.{6,200}?)(?:，|。)", body)
    if m:
        return m.group(1).strip(" ，。")
    # 兜底：取"本次召回"之后的第一句
    m = re.search(r"本次召回[^，。]{0,20}[，,]?(.{6,200}?)[。；]", body)
    return m.group(1).strip(" ，。") if m else ""


def _action(body):
    m = re.search(r"(?:将|拟)(?:委托|通过|组织)?[^，。]{0,26}?[，,]?\s*"
                  r"((?:免费)?.{6,200}?)(?:，以消除|。以消除|。$)", body)
    if m:
        return m.group(1).strip(" ，。")
    m = re.search(r"免费(.{6,180}?)(?:，以消除|。)", body)
    return ("免费" + m.group(1)).strip(" ，。") if m else ""


def _model(body):
    """正文里"召回XXXX年…生产的部分进口<车型>汽车" 取车型。"""
    m = re.search(r"生产的部分(?:进口)?(.{2,40}?)(?:汽车|车辆)", body)
    if not m:
        m = re.search(r"召回部分(?:进口)?(.{2,40}?)(?:汽车|车辆)", body)
    v = m.group(1).strip(" ，。") if m else ""
    # "进口""部分""汽车"这类词不是车型，宁可留空也不写进去
    if v in ("进口", "部分", "汽车", "车辆", "国产", "乘用车", ""):
        return ""
    return re.sub(r"^\d{4}-\d{4}年款", "", v)


def parse_articles(html, url=""):
    """正文页 → [召回记录]。一页多编号会拆成多条。"""
    t = B.html_text(html)
    date = DATE_RE.search(t).group(1) if DATE_RE.search(t) else ""
    head = t.split("你的位置")[0].strip()
    chunks = CODE_SPLIT.split(t)
    if len(chunks) < 3:
        return []
    out = []
    # chunks = [前文, code1, body1, code2, body2, ...]
    lead = head or chunks[0]
    for i in range(1, len(chunks), 2):
        code = chunks[i]
        body = chunks[i + 1] if i + 1 < len(chunks) else ""
        prev = chunks[i - 1] if i > 1 else lead
        corps = CORP_RE.findall(prev[-120:] if i > 1 else lead)
        corp = _clean_corp(corps[-1]) if corps else _clean_corp(lead.split("召回")[0])
        if not corp and corps:
            corp = _clean_corp(corps[0])
        model = _model(body) or _model(lead)
        model = model.replace(_brand_of(corp, model), "", 1) if model else ""
        qty = QTY_RE.search(body)
        out.append({
            "公告日期": date,
            "企业": corp,
            "品牌": _brand_of(corp, model),
            "车型": model[:40],
            "召回编号": code,
            "数量": int(qty.group(1).replace(",", "")) if qty else "",
            "缺陷原因": _reason(body)[:120],
            "召回措施": _action(body)[:120],
            "来源": url or "市场监管总局",
        })
    return out


def parse_article(html, url=""):
    """兼容单条调用。"""
    rs = parse_articles(html, url)
    return rs[0] if rs else None


def collect_urls():
    """inbox/recall/urls.txt + 目录里 .html 里能提取到的正文链接。"""
    urls = []
    p = os.path.join(B.INBOX, SUB, "urls.txt")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            urls += [ln.strip() for ln in f if ln.strip().startswith("http")]
    for f in B.inbox_files(SUB):
        if f.lower().endswith((".html", ".htm", ".txt")) and not f.endswith("urls.txt"):
            try:
                with open(f, encoding="utf-8", errors="ignore") as fh:
                    urls += ART_RE.findall(fh.read())
            except Exception:  # noqa: BLE001
                pass
            B.done_with(f)
    if os.path.exists(p):
        B.done_with(p)
    seen, out = set(), []
    for u in urls:
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out


def run():
    urls = collect_urls()
    if not urls:
        B.mark("samr_recall", False, 0,
               "无待抓 URL：把正文链接写进 inbox/recall/urls.txt")
        return {"ok": False, "msg": "inbox/recall/urls.txt 为空", "added": 0}

    rows, bad = [], []
    for u in urls:
        try:
            rows += parse_articles(B.get(u), u)
        except Exception as e:  # noqa: BLE001
            bad.append("%s (%s)" % (u, type(e).__name__))

    if not rows:
        B.mark("samr_recall", False, 0, "解析 0 条")
        return {"ok": False, "msg": "解析失败", "added": 0}

    added, updated, total = B.upsert_ledger(LEDGER, rows, ["召回编号"], FIELDS)
    msg = "抓 %d 条，新增 %d 更新 %d，台账共 %d" % (len(rows), added, updated, total)
    if bad:
        msg += "；失败 %d" % len(bad)
    B.mark("samr_recall", True, total, msg)
    return {"ok": True, "msg": msg, "added": added, "total": total}


if __name__ == "__main__":
    print(run())