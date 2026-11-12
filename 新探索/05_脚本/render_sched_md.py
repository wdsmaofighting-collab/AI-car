# -*- coding: utf-8 -*-
"""从排期台账渲染本周发布文档（含标题/短标题/配音/描述/成图）"""
import csv
import os

BASE = r"D:\work\副业\ai_-car\新探索"
SCHED = os.path.join(BASE, "02_参数库", "排期台账_本周.csv")
MD = os.path.join(BASE, "06_文档", "排期_本周_2026-11-13至2026-11-15.md")
IMGDIR = "03_对比方案\\本周_2026-11-13至11-15"

HEAD = """# 本周排期 2026-11-13 ~ 11-15（3 天 9 条）

> 每天 08:00 / 11:30 / 18:00 各一条。**11:30 固定为三车同框（E）**，08:00 与 18:00 按热度优先的双车对比，同一天不重方式。
> 成片固定 8 秒｜封面取视频中间帧（4.0s）｜动效随机（逐行揭幕 / 依次弹入）｜BGM 每条随机｜发布必勾「原创」「含 AI 生成」｜永久不加合集｜每张图右下角固定水印「AI评车」

"""

DAY_CN = {"2026-11-13": "周五", "2026-11-14": "周六", "2026-11-15": "周日"}


def theme_of(rec):
    t = (rec.get("短标题") or rec.get("标题") or "").replace(" ", "")
    return t


def render(rows):
    out = [HEAD]
    day = None
    for r in rows:
        if r["日期"] != day:
            day = r["日期"]
            out.append("## %s %s\n" % (day, DAY_CN.get(day, "")))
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
        out.append("| 成图 | `%s\\%s` |" % (IMGDIR, r["成图"] or "（待出）"))
        vname = r.get("视频文件名") or ("%s_%s_%s_8s.mp4"
                                       % (r["日期"], r["时点"].replace(":", ""), theme_of(r)))
        out.append("| 成片命名 | `%s` |" % vname)
        out.append("")
        out.append("**发布描述**\n")
        out.append("```")
        out.append((r["描述"] or "").strip())
        out.append("```\n")

    out.append("## 本周成图清单\n")
    out.append("> 1080×1920，象牙底 `#F4F2ED` + 白面板 `#FFFFFF`，右下角水印「AI评车」\n")
    out.append("| 日期 | 时点 | 方式 | 成图 |\n|---|---|---|---|")
    for r in rows:
        out.append("| %s | %s | %s | `%s` |" % (r["日期"][5:], r["时点"], r["对比方式"], r["成图"] or "—"))
    return "\n".join(out) + "\n"


rows = list(csv.DictReader(open(SCHED, encoding="utf-8-sig")))
open(MD, "w", encoding="utf-8").write(render(rows))
print("写入", MD, len(rows), "条")
for r in rows:
    print(" ", r["日期"], r["时点"], r["对比方式"], "|", r["标题"], "| 描述", len((r["描述"] or "").split("\n")[-1].split("#")), "话题")
