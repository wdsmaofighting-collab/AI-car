# -*- coding: utf-8 -*-
"""从排期台账渲染发布文档（标题/短标题/配音/描述/成图/成片命名）

用法：
    python render_sched_md.py                # 默认渲染本周
    python render_sched_md.py --week next    # 渲染下周

产物：06_文档\排期_本周_*.md / 排期_下周_*.md
"""
import argparse
import csv
import os

BASE = r"D:\work\副业\ai_-car\新探索"

WEEKS = {
    "this": {
        "sched": os.path.join(BASE, "02_参数库", "排期台账_本周.csv"),
        "md": os.path.join(BASE, "06_文档", "排期_本周_2026-11-13至2026-11-15.md"),
        "imgdir": "03_对比方案\\本周_2026-11-13至11-15",
        "title": "本周排期 2026-11-13 ~ 11-15（3 天 9 条）",
        "days": {"2026-11-13": "周五", "2026-11-14": "周六", "2026-11-15": "周日"},
        "lead": "每天 07:00 / 11:00 / 19:00 各一条。**三车同框（E）固定 11:00**，07:00 与 19:00 按热度优先的双车对比，同一天不重方式。",
    },
    "next": {
        "sched": os.path.join(BASE, "02_参数库", "排期台账_下周.csv"),
        "md": os.path.join(BASE, "06_文档", "排期_下周_2026-11-16至2026-11-22.md"),
        "imgdir": "03_对比方案\\下周_2026-11-16至11-22",
        "title": "下周排期 2026-11-16 ~ 11-22（7 天 21 条）",
        "days": {},
        "lead": "每天 07:00 / 11:00 / 19:00 各一条。**三车同框（E）固定 11:00**，其余按级别覆盖与方式配比选条，并避开本周已用过的车。",
    },
}

RULE_LINE = ("> 成片固定 8 秒｜封面统一取第 6.0 秒帧（`make_covers.py --time 6.0`）｜动效只用两种（逐行揭幕 / 三车依次弹入，每条随机，"
             "三车版面固定弹入）｜BGM 每条随机（从曲库 0s 起取）｜发布必勾「原创」「含 AI 生成」｜永久不加合集｜"
             "每张图右下角固定水印「AI评车」｜每条产出发布清单文档")


def theme_of(rec):
    return (rec.get("短标题") or rec.get("标题") or "").replace(" ", "")


def render(rows, cfg):
    head = "# %s\n\n> %s\n\n%s\n\n" % (cfg["title"], cfg["lead"], RULE_LINE)
    out = [head]
    day = None
    for r in rows:
        if r["日期"] != day:
            day = r["日期"]
            out.append("## %s %s\n" % (day, cfg["days"].get(day, "")))
        mode = r["对比方式"]
        cars = "  vs  ".join([r["车A"], r["车B"]] + ([r["车C"]] if r.get("车C") else []))
        zh = " / ".join([r["品牌A"], r["品牌B"]])
        out.append("### %s ｜%s ｜%s\n" % (r["时点"], mode, r["标题"]))
        out.append("| 项 | 内容 |\n|---|---|")
        out.append("| 车 | %s |" % cars)
        out.append("| 品牌 | %s |" % zh)
        out.append("| 级别 / 价差 | %s / %s |" % (r["级别"], r["价差"]))
        out.append("| 热度参考 | %s |" % (r["热度"] or "—"))
        out.append("| 短标题 | %s |" % (r["短标题"] or "—"))
        out.append("| 配音稿 | %s |" % (r["配音"] or "—"))
        out.append("| 成图 | `%s\\%s` |" % (cfg["imgdir"], r["成图"] or "（待出）"))
        vname = r.get("视频文件名") or ("%s_%s_%s_%s_8s.mp4"
                                       % (r["日期"], r["时点"].replace(":", ""), mode, theme_of(r)))
        out.append("| 成片命名 | `%s` |" % vname)
        out.append("")
        out.append("**发布描述**\n")
        out.append("```")
        out.append((r["描述"] or "").strip())
        out.append("```\n")

    out.append("## 成图清单\n")
    out.append("> 1080×1920，象牙底 `#F4F2ED` + 白面板 `#FFFFFF`，右下角水印「AI评车」\n")
    out.append("| 日期 | 时点 | 方式 | 成图 |\n|---|---|---|---|")
    for r in rows:
        out.append("| %s | %s | %s | `%s` |" % (r["日期"][5:], r["时点"], r["对比方式"], r["成图"] or "—"))
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--week", choices=["this", "next"], default="this")
    a = ap.parse_args()
    cfg = WEEKS[a.week]
    rows = list(csv.DictReader(open(cfg["sched"], encoding="utf-8-sig")))
    open(cfg["md"], "w", encoding="utf-8").write(render(rows, cfg))
    print("写入 %s %d 条" % (cfg["md"], len(rows)))
    for r in rows:
        print("  %s %s %s | %s | 描述 %d 话题"
              % (r["日期"], r["时点"], r["对比方式"], r["标题"],
                 len([t for t in (r["描述"] or "").split("#") if t.strip()]) + 0))


if __name__ == "__main__":
    main()
