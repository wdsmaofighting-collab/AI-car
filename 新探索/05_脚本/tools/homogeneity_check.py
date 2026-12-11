# -*- coding: utf-8 -*-
"""同质化自检：把 13 条片子放在一起量一遍，看还像不像"同一条视频换了数字"。

视频号给过"同质化严重"的优化建议，改完文案/动效/BGM 之后必须能证明有效，
也要防止以后加形态时悄悄退回旧模板。所以这里不看主观感受，只算六个数：

  1. 口播相似度  两两 difflib 比对，最大/均值；同时用旧模板算一条基线做对照
  2. 开头撞车    前 6 个字相同的条数
  3. 动效分布    用了几种、最大一种占几条
  4. BGM 分布    用了几首、最大一首占几条
  5. 标签集合    完全相同的 hashtag 组合有几组
  6. 片长区间    min/max，硬上限 10 秒

退出码：全部达标 0，有超标 1。用法：
    python tools/homogeneity_check.py [--json]
"""
import difflib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import forms  # noqa: E402
from forms._kit import voice, video_kit  # noqa: E402

# 阈值
MAX_SIM = 0.60          # 任意两条口播相似度上限
MAX_SAME_HEAD = 2       # 前 6 字相同的条数上限
MIN_MODES = 4           # 至少几种动效
MAX_ONE_MODE = 5        # 单一动效最多几条
MIN_BGMS = 8            # 至少几首 BGM
MAX_ONE_BGM = 2         # 单一 BGM 最多几条
MAX_SAME_TAGS = 2       # 完全相同的标签组合上限

# 旧模板基线：改造前每条都是这个骨架（用来证明改完了确实不一样）
OLD = "召回最多的不是新势力，是斯巴鲁，一次就 19.6万辆。小鹏、奔驰紧随其后。"
OLD_FMT = "%s。%s。第1，%s，%s。第2，%s，%s。第3，%s，%s。完整榜单见图。"


def _pairs(a, b):
    return difflib.SequenceMatcher(None, a, b).ratio()


def _bgm_name(form_id, idx):
    kw = video_kit.BGM_BY_IDX.get(form_id, {}).get(idx) or video_kit.BGM_BY_FORM.get(form_id, "?")
    if isinstance(kw, (list, tuple)):
        return kw[idx % len(kw)] if kw else "?"
    return kw


def collect_legacy():
    """日更三槽（老形态）那一批：直接读本周台账，按对比方式归到形态。

    老形态不注册专题，pick_week 只返回空骨架，所以这里从台账行取真实 rec。
    """
    try:
        from api import image
        recs = image.load_rows()
    except Exception:      # noqa: BLE001
        return []
    out = []
    for i, rec in enumerate(recs):
        mode = (rec.get("对比方式") or "").strip().upper()
        fid = "compare" if mode in ("A", "C", "D", "E", "G") else "single"
        body = voice.speak(fid, rec)
        out.append({
            "form": fid + "·日更",
            "idx": i,
            "voice": body,
            "len": len(body),
            "head6": body[:6],
            "mode": video_kit.pick_mode(fid, i),
            "bgm": _bgm_name(fid, i),
            "tags": tuple([t for t in (rec.get("品牌A"), rec.get("品牌B"), rec.get("品牌C")) if t]
                          or [rec.get("车A") or ""]),
            "desc": voice.caption(body, [], ""),
            "title": rec.get("标题", ""),
        })
    return out


def collect():
    """跑一遍注册表，拿 13 条真实文案、动效、BGM、标签。"""
    out = []
    for f in forms.topic_forms():
        try:
            _label, recs = f.pick_week({}, set())
        except Exception as e:  # noqa: BLE001
            out.append({"form": f.form_id, "err": str(e)})
            continue
        for i, rec in enumerate(recs):
            body = voice.speak(f.form_id, rec)
            out.append({
                "form": f.form_id,
                "idx": i,
                "voice": body,
                "len": len(body),
                "head6": body[:6],
                "mode": video_kit.pick_mode(f.form_id, i),
                "bgm": _bgm_name(f.form_id, i),
                "tags": tuple(voice.TAGS.get(f.form_id, [])),
                "desc": voice.describe(f.form_id, rec),
                "title": rec.get("标题", ""),
            })
    return [x for x in out if "err" not in x]


def main():
    rows = collect() + collect_legacy()
    n = len(rows)
    issues = []
    # 阈值随条数放大：动效 5 种、BGM 12 首，单一模式/单曲的合理上限是"平均 + 2 条"
    max_mode = max(MAX_ONE_MODE, (n + len(video_kit.MODES) - 1) // len(video_kit.MODES) + 2)
    max_bgm = max(MAX_ONE_BGM, (n + 11) // 12 + 2)

    # 1) 口播相似度：两两比对，抓最像的一对
    sims = []
    worst = (0.0, "", "")
    for i in range(n):
        for j in range(i + 1, n):
            r = _pairs(rows[i]["voice"], rows[j]["voice"])
            sims.append(r)
            if r > worst[0]:
                worst = (r, "%s#%d" % (rows[i]["form"], rows[i]["idx"]),
                         "%s#%d" % (rows[j]["form"], rows[j]["idx"]))
    max_sim = max(sims) if sims else 0
    avg_sim = sum(sims) / len(sims) if sims else 0

    # 基线：旧模板第 1 条 vs 旧模板第 2 条（同一个骨架，只换数字）
    o1 = OLD_FMT % ("11 月品牌销量榜", "第三方零售口径", "比亚迪", "14.2万", "丰田", "9.1万", "吉利", "6.9万")
    o2 = OLD_FMT % ("召回避坑榜", "2026 年公告", "斯巴鲁", "19.6万", "小鹏", "13.5万", "奔驰", "13.0万")
    base_sim = _pairs(o1, o2)

    # 2) 开头撞车
    heads = {}
    for r in rows:
        heads.setdefault(r["head6"], []).append("%s#%d" % (r["form"], r["idx"]))
    dup_heads = {k: v for k, v in heads.items() if len(v) > 1}

    # 3/4) 分布
    modes = {}
    for r in rows:
        modes[r["mode"]] = modes.get(r["mode"], 0) + 1
    bgms = {}
    for r in rows:
        bgms[r["bgm"]] = bgms.get(r["bgm"], 0) + 1
    # 5) 标签组合
    tagsets = {}
    for r in rows:
        tagsets[r["tags"]] = tagsets.get(r["tags"], 0) + 1
    dup_tags = {k: v for k, v in tagsets.items() if v > 1 and k}

    # 6) 片长（用配音时长换算，实际 mp4 以 ffprobe 为准）
    lo = min(r["len"] for r in rows)
    hi = max(r["len"] for r in rows)

    print("=" * 68)
    print(" 同质化自检  %d 条" % n)
    print("=" * 68)
    print(" 1 口播相似度   最大 %.2f（%s ↔ %s） 均值 %.2f"
          % (max_sim, worst[1] or "-", worst[2] or "-", avg_sim))
    print("   基线对照     旧模板两条之间 %.2f —— 改造前就是这个水平" % base_sim)
    print(" 2 开头 6 字撞车 %d 组" % len(dup_heads))
    for k, v in dup_heads.items():
        print("      「%s」→ %s" % (k, "、".join(v)))
    print(" 3 动效         %d 种 %s" % (len(modes), dict(sorted(modes.items()))))
    print(" 4 BGM          %d 首 %s" % (len(bgms), dict(sorted(bgms.items()))))
    print(" 5 标签组合     完全相同 %d 组" % len(dup_tags))
    print(" 6 口播字数     %d~%d 字（10 秒上限对应 ≤40 字）" % (lo, hi))
    print("-" * 68)

    if max_sim > MAX_SIM:
        issues.append("口播相似度 %.2f > %.2f（%s ↔ %s）" % (max_sim, MAX_SIM, worst[1], worst[2]))
    if len(dup_heads) > MAX_SAME_HEAD:
        issues.append("开头撞车 %d 组 > %d" % (len(dup_heads), MAX_SAME_HEAD))
    if len(modes) < MIN_MODES:
        issues.append("动效只用 %d 种 < %d" % (len(modes), MIN_MODES))
    if modes and max(modes.values()) > max_mode:
        issues.append("单一动效 %d 条 > %d" % (max(modes.values()), max_mode))
    if len(bgms) < MIN_BGMS:
        issues.append("BGM 只用 %d 首 < %d" % (len(bgms), MIN_BGMS))
    if bgms and max(bgms.values()) > max_bgm:
        issues.append("单一 BGM %d 条 > %d" % (max(bgms.values()), max_bgm))
    if len(dup_tags) > MAX_SAME_TAGS:
        issues.append("标签组合重复 %d 组 > %d" % (len(dup_tags), MAX_SAME_TAGS))
    if hi > 40:
        issues.append("最长口播 %d 字 > 40，10 秒放不下" % hi)

    if issues:
        print(" 超标 %d 项：" % len(issues))
        for s in issues:
            print("   - " + s)
    else:
        print(" 全部达标：口播骨架、开头、动效、BGM、标签五项均已分化")

    print("\n 逐条清单")
    print(" %-16s %-3s %-8s %-14s %-5s %s" % ("形态", "#", "动效", "BGM", "字数", "开头"))
    for r in rows:
        print(" %-16s #%-2d %-8s %-14s %-5d %s" % (
            r["form"], r["idx"], r["mode"], r["bgm"], r["len"], r["head6"]))

    if "--json" in sys.argv:
        out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "homogeneity_report.json")
        with open(out, "w", encoding="utf-8") as fh:
            json.dump({
                "count": n, "max_sim": round(max_sim, 3), "avg_sim": round(avg_sim, 3),
                "baseline_sim": round(base_sim, 3), "worst_pair": worst[1:],
                "dup_heads": {k: v for k, v in dup_heads.items()},
                "modes": modes, "bgms": bgms, "dup_tags": len(dup_tags),
                "len_range": [lo, hi], "issues": issues, "rows": rows,
            }, fh, ensure_ascii=False, indent=1)
        print("\n 明细已写：tools/homogeneity_report.json")

    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())