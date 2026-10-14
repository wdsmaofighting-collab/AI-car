#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI评车流水线 · 阶段4 批量发布调度器
====================================================================
读取 build_week.py 生成的「发布物料包.md」，校验后输出可执行的
发布计划 publish_plan.json（字段与视频号后台表单一一对齐），
供浏览器自动化逐条发布（执行路径见 04_视频号发布/发布手册.md）。

设计原则（对齐用户铁律）：
- 不编数据：只读取物料包（源自懂车帝接口的 plan.json + 文案）
- 不重复发：published 状态落盘，已发条目跳过
- 跨平台：纯 Python，Mac/Windows 均可运行
- 字段与视频号后台一一对应：
  video_path→上传 / short_title→短标题 / desc→视频描述 /
  collection→添加到合集 / schedule→定时发表 / original→声明原创 /
  ai_label→视频标注(含AI生成内容)

用法：
  python3 publish_batch.py --pack 周交付物/2026-W43_汇总/4_发布物料/2026-W43_发布物料包.md
  python3 publish_batch.py --pack <物料包> --dry-run          # 只校验+预览
  python3 publish_batch.py --pack <物料包> --mark 2026-10-15  # 标记某日期已发
  python3 publish_batch.py --pack <物料包> --mark-all         # 全部标记已发
  python3 publish_batch.py --list                              # 列出周物料包
"""
import argparse
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.abspath(os.path.join(ROOT, "..", ".."))
DELIVER_HOME = os.path.join(ROOT, "..", "周交付物")
DEFAULT_COLLECTION = "9月汽车销售榜单"
PLAN_SUFFIX = "_publish_plan.json"


def find_packs():
    """列出周交付物下所有 发布物料包.md"""
    pats = [
        os.path.join(DELIVER_HOME, "*_汇总", "4_发布物料", "*发布物料包.md"),
        os.path.join(PROJ, "流水线", "02_图片生成", "weeks", "*", "posts", "*发布文案.md"),
    ]
    hits = set()
    for p in pats:
        hits |= {f for f in glob.glob(p) if os.path.isfile(f)}
    return sorted(hits)


def parse_posts_md(text):
    """把 发布文案.md / 发布物料包.md 解析成结构化条目（兼容两种格式）"""
    items = []
    # 格式A（发布物料包）：每条以 "- [ ] **早|晚**｜视频：`xxx.mov`" 开头
    blocks_a = re.split(r"\n- \[[ x]\] \*\*(早|晚)\*\*｜视频：", text)
    if len(blocks_a) > 1:
        for b in blocks_a[1:]:
            # 块以 视频文件名.mov` 开头（split 后前导反引号）
            if "`" in b:
                fn = b.split("`", 2)[1].strip()
            else:
                fn = b.split("\n", 1)[0].strip()
            if fn.lower().endswith(".mov") or fn.lower().endswith(".mp4"):
                fn = os.path.splitext(fn)[0]
            m = {"file": fn, "video_path": ""}
            sched = re.search(r"定时发表：(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2})", b)
            if sched:
                m["schedule"] = f"{sched.group(1)} {sched.group(2)}"
            coll = re.search(r"添加到合集：`([^`]+)`", b)
            if coll:
                m["collection"] = coll.group(1)
            vp = re.search(r"视频文件：`([^`]+)`", b)
            if vp:
                m["video_path"] = vp.group(1)
            st = re.search(r"短标题：`([^`]+)`", b)
            if st:
                m["short_title"] = st.group(1)
            # 描述 = 从 "描述：" 到 "  - 添加到合集" 之间
            dm = re.search(r"描述：\n?(.*?)(?=\n  - 添加到合集)", b, re.S)
            if dm:
                m["desc"] = dm.group(1).strip()
            if "short_title" in m and "desc" in m:
                items.append(m)
        if items:
            return items
    # 格式B（发布文案）：按 "## N. <file>.png" 分块，字段 **短标题**/**描述**
    blocks = re.split(r"\n## \d+\.\s*", text)
    labels = [
        ("short_title", ["短标题", "视频标题（6–16字）", "视频标题(6-16)", "视频标题"]),
        ("post_title", ["图文标题", "标题（图文）", "发布标题", "标题"]),
        ("desc", ["描述", "正文", "视频描述"]),
    ]
    for b in blocks[1:]:
        fn = b.split("\n", 1)[0].strip()
        if fn.lower().endswith(".png"):
            fn = fn[:-4]
        m = {"file": fn}
        for key, alts in labels:
            for label in alts:
                mm = re.search(rf"\*\*{re.escape(label)}\**：\s*\n?(.*?)(?=\n\*\*|\n\n## |\Z)", b, re.S)
                if mm:
                    m[key] = mm.group(1).strip()
                    break
        sched = re.search(r"定时发表：(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2})", b)
        if sched:
            m["schedule"] = f"{sched.group(1)} {sched.group(2)}"
        coll = re.search(r"添加到合集：`([^`]+)`", b)
        if coll:
            m["collection"] = coll.group(1)
        video = re.search(r"视频文件：`([^`]+)`", b)
        if video:
            m["video_path"] = video.group(1)
        items.append(m)
    return items


def resolve_video(video_path, week_dir=None):
    """视频路径：优先物料包绝对路径；相对路径按周目录/周交付物解析"""
    if not video_path:
        return None
    p = video_path.strip()
    if os.path.isabs(p):
        return p if os.path.exists(p) else None
    # 相对：尝试 周交付物/<week>_汇总/3_视频/直接发布版/、03_剪映成片/
    candidates = [
        os.path.join(PROJ, "流水线", "周交付物", "*_汇总", "3_视频", "直接发布版", os.path.basename(p)),
        os.path.join(PROJ, "流水线", "03_剪映成片", os.path.basename(p)),
        os.path.join(PROJ, "流水线", "02_图片生成", "weeks", "*", os.path.basename(p)),
    ]
    for c in candidates:
        hits = glob.glob(c)
        if hits:
            return hits[0]
    return None


def build_plan(pack_path):
    """解析物料包 → 校验 → 返回 (items, plan_path, issues)"""
    with open(pack_path, encoding="utf-8") as f:
        text = f.read()
    items = parse_posts_md(text)
    plan_path = pack_path.replace("发布物料包.md", PLAN_SUFFIX).replace("发布文案.md", PLAN_SUFFIX)
    issues = []
    plan = []
    for it in items:
        video = resolve_video(it.get("video_path", ""))
        rec = {
            "file": it.get("file", ""),
            "video_path": video,
            "short_title": it.get("short_title", "").strip(),
            "desc": it.get("desc", "").strip(),
            "collection": it.get("collection", DEFAULT_COLLECTION),
            "schedule": it.get("schedule", ""),
            "original": True,      # 声明原创（必须勾）
            "ai_label": True,      # 视频标注：含AI生成内容（必须勾）
            "published": False,
        }
        # 校验
        if not video:
            issues.append(f"[{rec['file']}] 视频文件缺失/不存在: {it.get('video_path','')}")
        if not rec["short_title"]:
            issues.append(f"[{rec['file']}] 短标题缺失")
        elif len(rec["short_title"]) > 16:
            issues.append(f"[{rec['file']}] 短标题超16字({len(rec['short_title'])}): {rec['short_title']}")
        if not rec["desc"]:
            issues.append(f"[{rec['file']}] 描述缺失")
        if not rec["schedule"]:
            issues.append(f"[{rec['file']}] 定时发表缺失")
        # 读取已有 published 状态（幂等）
        if os.path.exists(plan_path):
            try:
                with open(plan_path, encoding="utf-8") as f2:
                    old = json.load(f2)
                by_file = {o["file"]: o for o in old}
                if rec["file"] in by_file:
                    rec["published"] = by_file[rec["file"]].get("published", False)
            except Exception:
                pass
        plan.append(rec)
    return plan, plan_path, issues


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", help="发布物料包.md 或 发布文案.md 路径")
    ap.add_argument("--dry-run", action="store_true", help="只校验+预览，不写计划文件")
    ap.add_argument("--mark", help="把某日期(YYYY-MM-DD)的条目标记为已发布")
    ap.add_argument("--mark-all", action="store_true", help="把全部条目标记为已发布")
    ap.add_argument("--list", action="store_true", help="列出已有周物料包")
    a = ap.parse_args()

    if a.list:
        for f in find_packs():
            print(f)
        return

    if not a.pack:
        print("请指定 --pack，可用物料包：")
        for f in find_packs():
            print("  ", f)
        return

    pack = os.path.abspath(a.pack)
    if not os.path.exists(pack):
        print(f"✗ 物料包不存在: {pack}")
        sys.exit(1)

    plan, plan_path, issues = build_plan(pack)
    print(f"==> 解析 {os.path.basename(pack)}：{len(plan)} 条")
    if issues:
        print("\n⚠ 校验问题（发布前必须解决）：")
        for s in issues:
            print("  -", s)

    pending = [r for r in plan if not r["published"]]
    done = [r for r in plan if r["published"]]
    print(f"    待发布 {len(pending)} 条，已发布 {len(done)} 条\n")

    for i, r in enumerate(plan, 1):
        flag = "✅已发" if r["published"] else "⬜待发"
        print(f"[{i}] {flag} {r['file']}")
        print(f"    视频: {r['video_path'] or '❌缺失'}")
        print(f"    短标题({len(r['short_title'])}字): {r['short_title']}")
        print(f"    定时: {r['schedule']} | 合集: {r['collection']} | 声明原创: {'☑' if r['original'] else '☐'} | 含AI: {'☑' if r['ai_label'] else '☐'}")
        print(f"    描述: {r['desc'][:60]}{'…' if len(r['desc'])>60 else ''}\n")

    # 标记操作
    if a.mark or a.mark_all:
        changed = 0
        for r in plan:
            if a.mark_all or (r["schedule"] and r["schedule"].startswith(a.mark)):
                if not r["published"]:
                    r["published"] = True
                    changed += 1
        with open(plan_path, "w", encoding="utf-8") as f:
            json.dump(plan, f, ensure_ascii=False, indent=2)
        print(f"✔ 已标记 {changed} 条为已发布 → {plan_path}")

    # 写计划（非 dry-run 且非纯标记）
    if not a.dry_run and not a.mark and not a.mark_all:
        with open(plan_path, "w", encoding="utf-8") as f:
            json.dump(plan, f, ensure_ascii=False, indent=2)
        print(f"✔ 发布计划已写入: {plan_path}")
        print(f"  下一步：按 发布手册.md 逐条执行（上传→描述→短标题→合集→标注→声明原创→定时→发表），每条完成后用 --mark 标记。")


if __name__ == "__main__":
    main()
