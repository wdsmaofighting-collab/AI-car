# -*- coding: utf-8 -*-
"""单车速览文案套池：标题 / 短标题 / 配音 / 描述（话题 2~3 精准标签）。"""
from gen_next_schedule import clean_name, clean_tag

from forms._kit import voice as V

# 占位符：car 去点车名 / lv 单级别 / es 能源简称 / price 价位
COPY_S = [
    {"title": "{car} 新车速览", "short": "{car}速览",
     "voice": "{car} 刚上市 卖点一次看清楚",
     "desc": "{car} {lv} {es}，近期上市新车，核心卖点都在卡片上，看完再判断适不适合。"},
    {"title": "近期上市 {car}", "short": "{car}新车",
     "voice": "近期上市的 {car} 卖点都在这",
     "desc": "预算 {price} 看 {car}，{lv} {es}，值不值得等，参数卖点自己判断。"},
    {"title": "{car} 这台车怎么样", "short": "{car}怎么样",
     "voice": "{car} 刚上 配置空间一次说清",
     "desc": "{car} {es} {lv}，动力能耗空间座舱都列在速览里，自己对照。"},
    {"title": "{price} 买 {car} 值不值", "short": "{car}值不值",
     "voice": "{price} 这台 {car} 先看卖点再决定",
     "desc": "{lv} {es} 取向的 {car}，预算 {price}，优缺点都摆在速览卡片上。"},
    {"title": "{car} 家用还是代步", "short": "{car}定位",
     "voice": "{car} 适合家用还是通勤 一看便知",
     "desc": "{car} {lv} {es}，按你用车场景对参数，速览里给你列清楚。"},
]


def _strip_punct(s):
    return "".join(ch for ch in s if ("一" <= ch <= "鿿" or ch.isdigit() or ch.isalpha() or ch in " ."))


def compose_copy(rec, idx):
    """返回 标题 / 短标题 / 配音 / 描述（描述含话题串）。"""
    price = rec.get("price") or ""
    if price in ("", "-"):
        price = ""
    ctx = {
        "car": clean_name(rec.get("车A") or rec.get("车系") or ""),
        "lv": (rec.get("级别") or "").split(" / ")[0],
        "es": rec.get("能源简称") or rec.get("能源类型") or "",
        "price": price,
    }
    # 含价格占位的句式，缺价车不取用，避免标题出现空占位与多余空格
    tpl = next((t for t in COPY_S if "{price}" not in t["title"] or ctx["price"]), COPY_S[0])

    title = _strip_punct(tpl["title"].format(**ctx))
    short = _strip_punct(tpl["short"].format(**ctx))
    legacy = tpl["voice"].format(**ctx)
    desc_body = tpl["desc"].format(**ctx)

    # 长度兜底
    if len(title) > 20:
        title = ctx["car"] + " 速览"
    if not (6 <= len(short) <= 16):
        short = ctx["car"] + "速览"

    # 新文案由 _kit.voice 的 single 钩子生成（价格锚 + 提问）；legacy 仅回退用
    voice = V.speak("single", rec, legacy=legacy)

    tags = [clean_tag(ctx["car"]), clean_tag(ctx["lv"])]
    tags = [t for t in tags if t]
    desc = V.caption(voice, tags, desc_body)
    return {"标题": title, "短标题": short, "配音": voice, "描述": desc}
