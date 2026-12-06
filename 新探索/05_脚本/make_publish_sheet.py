# -*- coding: utf-8 -*-
"""从排期台账生成「发布清单」：一份给人看、一份给自动上传脚本读

铁律项全部落到清单里：标题 / 短标题 / 描述 / 视频全路径 / 封面 / 原创声明 /
含 AI 生成声明 / 不加合集 / 发布时点
"""
import csv
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import week_config as C  # noqa: E402  统一配置

BASE = C.BASE
SCHED = C.SCHED
OUT = C.OUTDIR
COV = C.COVDIR
MD = os.path.join(BASE, "06_文档", "发布清单_%s_%s.md" % (C.PERIOD, C.WEEK))
CSV_OUT = os.path.join(BASE, "02_参数库", "发布清单_%s_%s.csv" % (C.PERIOD, C.WEEK))

FIELDS = ["日期", "时点", "方式", "标题", "短标题", "描述", "视频路径", "封面路径",
          "封面卡", "原创声明", "AI声明", "合集", "话题数", "文件存在"]


def topic_count(desc):
    return desc.count("#")


def main():
    rows = list(csv.DictReader(open(SCHED, encoding="utf-8-sig")))
    items, problems = [], []

    for r in rows:
        vname = (r.get("视频文件名") or "").strip()
        theme = vname.split("_")[3] if len(vname.split("_")) > 3 else ""
        rawpath = os.path.join(OUT, vname) if vname else ""
        pubpath = os.path.join(OUT, "_发布版", vname) if vname else ""
        has_cover = bool(pubpath) and os.path.exists(pubpath)
        # 铁律 28：优先用带片头封面卡的 _发布版，否则平台会截出空白封面
        vpath = pubpath if has_cover else rawpath
        cpath = os.path.join(COV, vname.replace("_8s.mp4", "_封面.png")) if vname else ""
        ok = bool(vpath) and os.path.exists(vpath) and os.path.exists(cpath)
        if not ok:
            problems.append("%s %s 文件缺失" % (r["日期"], r["时点"]))
        desc = (r.get("描述") or "").strip()
        items.append({
            "日期": r["日期"],
            "时点": r["时点"],
            "方式": r.get("对比方式") or "",
            "标题": (r.get("标题") or "").strip(),
            "短标题": (r.get("短标题") or "").strip(),
            "描述": desc,
            "视频路径": vpath,
            "封面路径": cpath,
            "封面卡": "是" if has_cover else "否（先跑 make_video_cover.py）",
            "原创声明": "必勾",
            "AI声明": "必勾（含 AI 生成）",
            "合集": "禁止添加",
            "话题数": str(topic_count(desc)),
            "文件存在": "是" if ok else "否",
        })

    wk = C.WEEK
    if "至" in wk:
        _a, _b = wk.split("至")
        title_date = "%s ~ %s" % (_a, _b)
    else:
        title_date = wk
    out = []
    out.append("# 发布清单 · %s\n" % title_date)
    out.append("> 共 %d 条，每天 3 条，发布时点固定 **07:00 / 11:00 / 19:00**。" % len(items))
    out.append("> 每条都必须勾「原创声明」和「含 AI 生成」标注；**永久不加合集**；描述话题 2~3 个精准标签。")
    out.append("> 视频全路径可直接喂给自动上传脚本；文件名已含发布日期、时点、对比方式与内容主题。\n")

    for it in items:
        out.append("## %s %s · %s · %s\n" % (it["日期"], it["时点"], it["方式"], it["短标题"]))
        out.append("| 项 | 内容 |")
        out.append("|---|---|")
        out.append("| 标题 | %s |" % it["标题"])
        out.append("| 短标题 | %s |" % it["短标题"])
        out.append("| 视频文件（全路径） | `%s` |" % it["视频路径"])
        out.append("| 封面文件（全路径） | `%s` |" % it["封面路径"])
        out.append("| 片头封面卡 | %s |" % it["封面卡"])
        out.append("| 原创声明 | %s |" % it["原创声明"])
        out.append("| AI 标注 | %s |" % it["AI声明"])
        out.append("| 合集 | %s |" % it["合集"])
        out.append("| 话题数 | %s 个 |" % it["话题数"])
        out.append("")
        out.append("**描述（整段复制）**\n")
        out.append("```")
        out.append(it["描述"])
        out.append("```")
        out.append("")

    open(MD, "w", encoding="utf-8-sig").write("\n".join(out))

    w = csv.DictWriter(open(CSV_OUT, "w", encoding="utf-8-sig", newline=""), fieldnames=FIELDS)
    w.writeheader()
    w.writerows(items)

    print("发布清单已生成：%s（%d 条）" % (MD, len(items)))
    print("机读版：%s" % CSV_OUT)
    for it in items:
        print("  %s %s %s | 话题%d | %s" % (it["日期"], it["时点"], it["方式"],
                                            topic_count(it["描述"]), it["视频路径"].split("\\")[-1]))
    if problems:
        print("!! 问题：", problems)


if __name__ == "__main__":
    main()
