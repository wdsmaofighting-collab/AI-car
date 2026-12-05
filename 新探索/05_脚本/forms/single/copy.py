# -*- coding: utf-8 -*-
"""单车速览文案套池：标题 / 短标题 / 配音 / 描述（话题 2~3 精准标签）。"""
from gen_next_schedule import clean_name, clean_tag

# 占位符：car 去点车名 / lv 单级别 / es 能源简称 / price 价位
COPY_S = [
    {"title": "{car} 新车速览", "short": "{car}速览",
     "voice": "{car} 刚上市 卖点一次看清楚",
     "desc": "{car} {lv} {es}，近期上市新车，核心卖点一次摆开，看完你再判断适不适合。"},
    {"title": "近期上市 {car}", "short": "{car}新车",
     "voice": "近期上市的 {car} 卖点都在这",
     "desc": "预算 {price} 看 {car}，{lv} {es}，这台车值不值得等，参数卖点自己判断。"},
    {"title": "{car} 这台车怎么样", "short": "{car}怎么样",
     "voice": "{car} 刚上 配置空间一次说清",
     "desc": "{car} {es} {lv}，新车速览把动力能耗空间座舱逐项列出来，不吹不黑。"},
]


def _strip_punct(s):
    return "".join(ch for ch in s if ("一" <= ch <= "鿿" or ch.isdigit() or ch.isalpha() or ch == " "))


def compose_copy(rec, idx):
    """返回 标题 / 短标题 / 配音 / 描述（描述含话题串）。"""
    ctx = {
        "car": clean_name(rec.get("车A") or rec.get("车系") or ""),
        "lv": (rec.get("级别") or "").split(" / ")[0],
        "es": rec.get("能源简称") or rec.get("能源类型") or "",
        "price": rec.get("price") or "",
    }
    tpl = COPY_S[idx % len(COPY_S)]

    title = _strip_punct(tpl["title"].format(**ctx))
    short = _strip_punct(tpl["short"].format(**ctx))
    voice = tpl["voice"].format(**ctx)
    desc = tpl["desc"].format(**ctx)

    # 长度兜底
    if len(title) > 20:
        title = ctx["car"] + " 速览"
    if not (6 <= len(short) <= 16):
        short = ctx["car"] + "速览"
    if len(voice) > 30:
        voice = ctx["car"] + " 卖点一次看清楚"

    tags = [clean_tag(ctx["car"]), clean_tag(ctx["lv"])]
    tags = [t for t in tags if t]
    desc = desc + "\n\n" + " ".join("#" + t for t in tags)
    return {"标题": title, "短标题": short, "配音": voice, "描述": desc}
