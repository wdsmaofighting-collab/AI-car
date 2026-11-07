# -*- coding: utf-8 -*-
"""生成可手动发布的 W46 文案 md + 按「发布日期时间_主题」重命名成片

用法：
  python gen_publish_w46.py            # 只生成 md（不动物文件）
  python gen_publish_w46.py --rename   # 同时把 anim_demo/成片9s 里的成片改成新命名

铁律 12（手动可发布）落地：
  1) 视频文件名 = 发布日期_发布时间_主题.mp4
  2) md 每条必备「视频文件」「短标题」「视频描述」，可直接复制粘贴到视频号后台
  3) 短标题 7~16 字符，仅允许 汉字/字母/数字/空格/《》引号 冒号 加号 问号 百分号 摄氏度
  4) 描述带话题，含前五名车型的品牌（同品牌包揽时改用车系）
"""
import argparse, json, os, re, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PLAN = os.path.join(HERE, "weeks", "2026-W46", "plan.json")
MD = os.path.join(HERE, "weeks", "2026-W46", "posts", "2026-W46_发布文案.md")
DATA = os.path.join(ROOT, "01_数据拉取", "data")
FIN = os.path.join(HERE, "anim_demo", "成片9s")
PUB = {"morning": "0800", "evening": "1800"}
PUB_CN = {"morning": "早 08:00", "evening": "晚 18:00"}

# 短标题：7~16 字符，只用安全符号
TITLES = {
    "W46_D01_2026纯电SUV累计榜": "纯电SUV累计榜 谁在领跑？",
    "W46_D01_2026燃油轿车累计榜": "燃油轿车累计还剩多少？",
    "W46_D02_2026插混轿车累计榜": "插混轿车累计谁最能卖？",
    "W46_D02_2026燃油SUV累计榜": "燃油SUV累计榜 前三都是谁",
    "W46_D03_2026增程SUV累计榜": "增程SUV累计 理想L6断层第一",
    "W46_D03_2026轿车累计榜": "2026轿车累计 星愿断层领跑",
    "W46_D04_2026SUV累计榜": "2026SUV累计榜 谁是销冠",
    "W46_D04_2026MPV累计榜": "2026MPV累计 赛那稳坐第一",
    "W46_D05_2026纯电轿车累计榜": "纯电轿车累计 星愿领跑",
    "W46_D05_2026纯电SUV15-20万累计榜": "15到20万纯电SUV 谁最能卖",
    "W46_D06_2026比亚迪累计榜": "比亚迪累计 元UP领跑全系",
    "W46_D06_2026燃油车累计榜": "燃油车累计 博越L拿下第一",
    "W46_D07_近半年SUV榜": "近半年SUV 谁卖得最稳",
    "W46_D07_近半年插混轿车榜": "近半年插混轿车 谁最稳",
}
ALLOWED = set("《》""''：+？%℃ ")


def check_title(t):
    """返回 (是否合规, 问题说明)"""
    n = len(t)
    bad = [c for c in t if not (c.isalnum() or c in ALLOWED)]
    msgs = []
    if not (6 < n <= 16):
        msgs.append("长度 %d 不在 7~16" % n)
    if bad:
        msgs.append("含非法字符 %s" % " ".join(bad))
    return (not msgs), "；".join(msgs)


def cn(n):
    if n >= 10000:
        w, k = n // 10000, (n % 10000) // 1000
        return "%d万%d千" % (w, k) if k else "%d万" % w
    return str(n)


def topic_of(kind):
    # 话题不带空格和括号，避免后台解析失败
    return "#" + kind.replace(" ", "").replace("(", "").replace(")", "") + "榜"


def make_desc(slot, rows):
    ytd = slot["time"] == "ytd"
    # 年份由前缀提供，标题里去掉重复的 2026；6M 主题自带「近半年」，不再加时间前缀
    kind = slot["kind"].replace("2026", "").strip().replace(" ", "") + "榜"
    win = "2026年1-9月" if ytd else ""
    a, b, c = rows[0], rows[1], rows[2]

    brands = []
    for r in rows[:5]:
        bn = (r.get("brand_name") or "").replace(" ", "")
        if bn and bn not in brands:
            brands.append(bn)
    # 品牌话题优先；去重不足 5 个车型时用车系话题补齐，保证话题数够
    if len(brands) >= 3:
        brand_tags = ["#%s" % x for x in brands]
    else:
        brand_tags = []
    for r in rows[:5]:
        if len(brand_tags) >= 5:
            break
        tag = "#%s" % r["series_name"].replace(" ", "")
        if tag not in brand_tags:
            brand_tags.append(tag)

    if len(brands) >= 3:
        tail = "前五名%s同台，" % "、".join(brands[:5])
    else:
        tail = "前五被%s一家包揽，" % (brands[0] if brands else "同一品牌")

    closing = "看全年走势，累计榜比单月榜诚实得多。" if ytd else "拉长到半年，比单月榜更能看出真实口碑。"
    body = "%s%s：%s卖了%s台排第一，%s、%s分列二三。%s%s" % (
        win, kind, a["series_name"], cn(a["count"]),
        b["series_name"], c["series_name"], tail, closing)

    kind_tag = "#新能源车" if slot["energy"] in ("pure_ev", "phev", "erev") else "#燃油车"
    if slot["energy"] == "all":
        kind_tag = "#汽车销量"
    tags = [topic_of(slot["kind"]), kind_tag, "#购车指南", "#汽车榜单"] + brand_tags[:5]
    return body + "\n" + " ".join(tags)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rename", action="store_true")
    a = ap.parse_args()

    slots = json.load(open(PLAN, encoding="utf-8"))["slots"]
    items, problems = [], []

    for idx, slot in enumerate(slots, 1):
        name = slot["file"]
        rows = json.load(open(os.path.join(DATA, "%s.json" % name), encoding="utf-8"))
        hhmm = PUB[slot["publish"]]
        # 文件名去掉空格和括号，避免手动复制到命令行时被 shell 当特殊字符
        short = slot["kind"].replace(" ", "").replace("(", "").replace(")", "") + "榜"
        new = "%s_%s_%s_9s.mp4" % (slot["date"], hhmm, short)
        title = TITLES[name]
        ok, why = check_title(title)
        if not ok:
            problems.append("%02d %s → %s（%s）" % (idx, name, title, why))
        items.append({
            "idx": idx, "date": slot["date"], "pub": PUB_CN[slot["publish"]],
            "topic": slot["kind"], "file": new, "old": name,
            "title": title, "title_len": len(title), "desc": make_desc(slot, rows),
            "dur": "9.00s",
        })
        if a.rename:
            src = os.path.join(FIN, "%s_9s.mp4" % name)
            dst = os.path.join(FIN, new)
            if os.path.exists(src) and not os.path.exists(dst):
                shutil.move(src, dst)
            elif not os.path.exists(src) and not os.path.exists(dst):
                problems.append("%02d 缺成片 %s" % (idx, src))

    # ---- 生成 md ----
    L = []
    L.append("# 2026-W46 发布文案（11-09 ~ 11-15・14 条・可手动发布版）\n")
    L.append("> 本文件按铁律 12 组织：每条都给「视频文件 / 短标题 / 视频描述」，")
    L.append("> 自动发布失败时，照这个顺序复制到视频号后台即可逐条手动发布。\n")
    L.append("## 0. 本周口径\n")
    L.append("| 项 | 内容 |")
    L.append("| --- | --- |")
    L.append("| 数据口径 | **年度累计（2026 年 1~9 月）/ 近半年（6M）**，非月度榜 |")
    L.append("| 为什么不用 9 月 | 铁律 9：11 月禁发上上月（202609）月度内容 |")
    L.append("| 为什么不用 10 月 | 铁律 10：上月榜当月 15 号后才可发；11-07 实测 `month=202610/202611/202609` 返回同一批 9 月数据 → 判定未发布 |")
    L.append("| 10 月榜归属 | 不在本周。排 **W47（11-16~11-22，当月第三周）** 时跑 `probe_month.py` 指纹校验 |")
    L.append("| 查重 | 已对照台账 #1~#45：`2026累计总榜`#3、`2026纯电年度`#18、`近半年总榜`#33 已用，本周避开 |")
    L.append("| 合集 | **不加合集**（用户 2026-11-07 明确：以后都不用加） |")
    L.append("| 发布规格 | 早 08:00 / 晚 18:00・声明原创 + 含 AI 生成 必勾・9s（0.5s 完整榜单定格 + 8.5s 动画）・带配音 + BGM |")
    L.append("| 封面 | 取动画末帧（10 行全部弹完）定格 0.5s，上传后默认封面即可用，无需另选 |\n")

    L.append("## 1. 排期总表\n")
    L.append("> 成片目录（本机绝对路径，直接打开就能找到全部 14 个文件）：")
    L.append("> ```")
    L.append("> %s" % FIN)
    L.append("> ```\n")
    L.append("| # | 日期 | 时段 | 视频文件 | 主题 | 时间窗 | 能源 | 级别 | 价位 |")
    L.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    en_cn = {"all": "全部", "fuel": "燃油", "pure_ev": "纯电", "phev": "插混", "erev": "增程"}
    for it, slot in zip(items, slots):
        L.append("| %d | %s | %s | `%s` | %s | %s | %s | %s | %s |" % (
            it["idx"], it["date"][5:], it["pub"], it["file"], slot["kind"],
            "ytd" if slot["time"] == "ytd" else "6M", en_cn[slot["energy"]],
            slot.get("level") or "—", slot.get("price_band") or "—"))

    L.append("\n## 2. 逐条文案（直接复制粘贴）\n")
    for it in items:
        L.append("### %d・%s %s・%s\n" % (it["idx"], it["date"], it["pub"], it["topic"]))
        L.append("**视频文件**（1080×1920・9.00s・配音+BGM）")
        L.append("```")
        L.append(it["file"])
        L.append("```")
        L.append("路径：`流水线\\02_图片生成\\anim_demo\\成片9s\\`\n")
        L.append("**短标题**（%d 字符，合规）\n" % it["title_len"])
        L.append("```")
        L.append(it["title"])
        L.append("```\n")
        L.append("**视频描述**（含 %d 个话题）\n" % it["desc"].count("#"))
        L.append("```")
        L.append(it["desc"])
        L.append("```\n")

    L.append("## 3. 出片前自检清单\n")
    L.append("- [ ] **数据月份**：跑 `01_数据拉取/probe_month.py`，`month=202610` 头部与 9 月一致 → 判定未发布，禁止标 10 月")
    L.append("- [ ] **条数**：每主题有效数据 ≥5 条，不足则从备选池换题（铁律 3）")
    L.append("- [ ] **分类**：逐行核对 `outter_detail_type`（轿车 0~5 / SUV 10~14 / MPV 20~24），服务端过滤取数（铁律 7）")
    L.append("- [ ] **条数上限**：每榜 top10（铁律 1）")
    L.append("- [ ] **版式**：安全区 0~280 禁放 / 280~1380 核心 / 1380~1920 禁放；四列（排名 / 车型・品牌 / 销量 / 占比 或 较上月）")
    L.append("- [ ] **成片**：9s = 0.5s 完整榜单定格 + 8.5s 动画；配音 ≤8.2s（含 0.3s 延迟后不超 8.5s）")
    L.append("- [ ] **查重**：14 条与台账零撞车；同能源同级别 ≤2 条且间隔 ≥3 天（铁律 11）")
    L.append("- [ ] **短标题**：7~16 字符 + 字符合规（脚本 `gen_publish_w46.py` 自动校验）")
    L.append("- [ ] **发布**：声明原创 + 含 AI 生成 必勾；**不加合集**\n")
    L.append("## 4. 备选池（数据不足时按序替换）\n")
    L.append("2026 纯电 SUV (20-30 万) 累计・2026 插混 SUV 累计・2026 燃油轿车 (15-20 万) 累计・2026 轿车 (15-20 万) 累计・近半年 纯电 SUV 榜・近半年 MPV 榜・2026 吉利 累计・2026 大众 累计\n")

    open(MD, "w", encoding="utf-8", newline="\n").write("\n".join(L))
    print("md → %s" % MD)
    for it in items:
        print("  %02d %-46s %d字  %s" % (it["idx"], it["file"], it["title_len"], it["title"]))
    if problems:
        print("\n⚠️ 问题：")
        for p in problems:
            print("  " + p)
    else:
        print("\n全部合规")


if __name__ == "__main__":
    main()
