#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI评车流水线 · 周交付物汇总器（吸收 榜单图生成器/weeks/2026-W42_汇总 的组织优点）
====================================================================================
把「懂车帝数据 → 榜单图 → 视频 → 视频号发布」一周的**成品与中间产物**，
按阶段归集到一个目录，方便一次性取用发布。

输出结构（对齐 W42_汇总 模板）：
  <out>/<周ID>_汇总/
  ├── 1_数据计划/      plan.json（周计划+数据快照，可审计、重算文案时复用）
  ├── 2_榜单图片/      N 张榜单图 PNG（数据真相源）
  ├── 3_视频/
  │   ├── 直接发布版/   N 个 .mov（ffmpeg 合成，立即可发，推荐）
  │   └── 剪映草稿/     N 个软链 → 剪映草稿箱（需手动打开导出，可选）
  └── 4_发布物料/
      ├── <周ID>_发布文案.md    母版：标题/描述(含话题)/视频标题(≤16字)
      └── <周ID>_发布物料包.md  可执行清单：按天排列+勾选框+每条视频全路径

用法：
  python3 build_week.py --week-dir ../榜单图生成器/weeks/2026-W43   # 用周目录里的 plan.json
  python3 build_week.py --week-dir <周目录> --bgm bgm.mp3           # 合成视频时配乐
  python3 build_week.py --week-dir <周目录> --reuse-videos          # 已有 .mov 则直接复用不重合成
  python3 build_week.py --week-dir <周目录> --drafts                # 额外生成剪映草稿软链
  python3 build_week.py --list                                      # 列出已存在的周目录

数据铁律：销量数字全部来自懂车帝接口（generate.py 内置抓取），本脚本只归集产物，不触碰数据。
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
WEEKS_HOME = os.path.join(ROOT, "..", "榜单图生成器", "weeks")  # 默认源周目录的父目录
OUT_HOME = os.path.join(ROOT, "周交付物")                          # 默认输出根
os.makedirs(OUT_HOME, exist_ok=True)

_ffmpeg = shutil.which("ffmpeg")
if not _ffmpeg:
    if sys.platform == "win32":
        _ffmpeg = r"C:\ffmpeg\bin\ffmpeg.exe"  # 常见安装位置，也可用 winget install ffmpeg
    else:
        _ffmpeg = "/usr/local/bin/ffmpeg"      # brew 默认
FFMPEG = _ffmpeg if os.path.exists(_ffmpeg) else None
DURATION = 9  # 每张图 9 秒（2026-10-17 起铁律口径：视频统一 ≤9s 带配音；旧 8s 口径作废）
W = 1080
H = 1920


def find_week_dirs():
    pats = [os.path.join(WEEKS_HOME, "2026-W*"), os.path.join(WEEKS_HOME, "20*-W*")]
    hits = set()
    for p in pats:
        hits |= {d for d in glob.glob(p) if os.path.isdir(d) and "_汇总" not in d}
    return sorted(hits)


def load_plan(week_dir):
    p = os.path.join(week_dir, "plan.json")
    if not os.path.exists(p):
        raise FileNotFoundError(f"未找到 plan.json: {p}（先运行 02_图片生成/planner.py 生成周计划）")
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def copy_dir(src, dst):
    os.makedirs(dst, exist_ok=True)
    for name in os.listdir(src):
        s = os.path.join(src, name)
        if os.path.isfile(s):
            shutil.copy2(s, os.path.join(dst, name))


def collect_images(week_dir, plan, dst):
    """榜单图：优先复用周目录 images/，缺失的用 generate.py 补"""
    os.makedirs(dst, exist_ok=True)
    src_img_dir = os.path.join(week_dir, "images")
    ok = 0
    for slot in plan["slots"]:
        slug = slot["file"]
        target = os.path.join(dst, slug + ".png")
        if os.path.exists(target):
            ok += 1
            continue
        src = os.path.join(src_img_dir, slug + ".png")
        if os.path.exists(src):
            shutil.copy2(src, target)
            ok += 1
    return ok


def ensure_videos(week_dir, plan, dst, reuse_videos, bgm):
    """视频：复用周目录已有 .mov，否则 ffmpeg 从榜单图合成（9s，1080x1920）"""
    os.makedirs(dst, exist_ok=True)
    images = os.path.join(dst, "..", "..", "2_榜单图片")
    made = 0
    for slot in plan["slots"]:
        slug = slot["file"]
        target = os.path.join(dst, slug + ".mov")
        if os.path.exists(target):
            made += 1
            continue
        src_mov = os.path.join(week_dir, slug + ".mov")
        if reuse_videos and os.path.exists(src_mov):
            shutil.copy2(src_mov, target)
            made += 1
            continue
        img = os.path.join(images, slug + ".png")
        if not os.path.exists(img):
            print(f"  ✗ 缺图，跳过: {slug}")
            continue
        if not os.path.exists(FFMPEG):
            print(f"  ✗ 无 ffmpeg，跳过合成: {slug}")
            continue
        cmd = [FFMPEG, "-y", "-loop", "1", "-i", img]
        if bgm and os.path.exists(bgm):
            cmd += ["-i", bgm, "-c:a", "aac", "-b:a", "128k", "-shortest"]
        else:
            cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-c:a", "aac", "-b:a", "128k", "-shortest"]
        cmd += ["-c:v", "libx264", "-t", str(DURATION), "-pix_fmt", "yuv420p",
                "-vf", f"scale={W}:{H}", target]
        r = subprocess.run(cmd, capture_output=True)
        if r.returncode == 0:
            made += 1
        else:
            print(f"  ✗ ffmpeg 失败 {slug}: {r.stderr[-200:]}")
    return made


def make_draft_links(plan, videos_dst, draft_links_dst):
    """剪映草稿软链：指向 ~/Movies/JianyingPro/User Data/Projects/com.lveditor.draft/<同名草稿>"""
    os.makedirs(draft_links_dst, exist_ok=True)
    home = os.path.expanduser("~")
    drafts_root = os.path.join(home, "Movies", "JianyingPro", "User Data", "Projects", "com.lveditor.draft")
    n = 0
    if not os.path.isdir(drafts_root):
        print("  ⚠ 未找到剪映草稿箱，跳过软链:", drafts_root)
        return n
    # 用周目录里已有的剪映草稿名（Dxx_xxx）匹配
    for slot in plan["slots"]:
        slug = slot["file"]
        # 尝试 周ID_文件名 或 文件名 两种草稿名
        for cand in [slug, slug.replace("W", "", 1) if slug.startswith("W") else slug]:
            src = os.path.join(drafts_root, cand)
            if os.path.isdir(src):
                link = os.path.join(draft_links_dst, cand)
                if not os.path.exists(link):
                    os.symlink(src, link)
                n += 1
                break
    return n


def parse_posts_md(posts_md):
    """把 发布文案.md 解析成结构化条目列表（字段名对齐视频号后台表单）"""
    with open(posts_md, encoding="utf-8") as f:
        text = f.read()
    items = []
    # 按 "## N. <文件名>.png" 分块
    blocks = re.split(r"\n## \d+\.\s*", text)
    # 兼容新旧标签：新=短标题/描述/图文标题，旧=视频标题（6–16字）/正文/标题（图文）
    labels = [
        ("video_title", ["短标题", "视频标题（6–16字）", "视频标题(6-16)"]),
        ("post_title", ["图文标题", "标题（图文）", "发布标题"]),
        ("post_body", ["描述", "正文"]),
        ("tags", ["标签"]),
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
        if "tags" in m:
            m["tags"] = re.findall(r"#(\S+)", m["tags"])
        items.append(m)
    return items


def build_material_pack(plan, posts_md, videos_dst, pack_path, collection="9月汽车销售榜单"):
    """发布物料包：按天排列 + 勾选框 + 每条与视频号后台表单字段一一对齐"""
    items = parse_posts_md(posts_md)
    by_file = {i["file"]: i for i in items}
    L = []
    week = plan["week"]
    L.append(f"# {week} 视频号发布物料包（共 {len(plan['slots'])} 条）\n")
    L.append("> 数据：网络公开销量数据（零售量），单位：辆。视频为各槽位对应 `.mov`（位于 `3_视频/直接发布版/`）。")
    L.append("> 每条目字段与视频号后台发布表单**一一对应**：视频文件→上传 / 短标题→短标题 / 描述→视频描述 / 合集→添加到合集 / 定时→定时发表 / 原创+AI标注→勾选。\n")
    L.append("## 发布流程（网页版）\n")
    L.append("打开 https://channels.weixin.qq.com/platform/ 登录视频号后台：")
    L.append("1. 左侧「内容管理」→「视频」→ 点「发布视频」。")
    L.append("2. 上传视频：点虚线框内「+」上传对应 `.mov`（即下方「视频文件」路径）。")
    L.append("3. 视频描述：整段粘贴下方「描述」（含 #话题）。")
    L.append(f"4. 短标题：粘贴下方「短标题」——仅支持《》\"\"：+？%℃，逗号用空格代替。")
    L.append("5. 位置：默认北京市（不改）。")
    L.append(f"6. 添加到合集：下拉选「{collection}」。")
    L.append("7. 链接：不填。活动：选「不参与活动」。")
    L.append("8. 定时发表：早 → 7:00–8:00 之间；晚 → 18:00–19:00 之间。")
    L.append("9. 声明原创：勾选。视频标注：勾选「含AI生成内容」。")
    L.append("")
    L.append("> 勾选框用来标记已发。")
    L.append("")
    # 按 date 分组
    by_date = {}
    for slot in plan["slots"]:
        by_date.setdefault(slot["date"], []).append(slot)
    for date in sorted(by_date):
        slots = sorted(by_date[date], key=lambda s: 0 if s.get("publish") == "morning" else 1)
        wd = slots[0].get("weekday", "")
        L.append(f"## {date} {wd}")
        for slot in slots:
            slug = slot["file"]
            pub = "早" if slot.get("publish") == "morning" else "晚"
            mov_path = os.path.join(videos_dst, slug + ".mov")
            it = by_file.get(slug, {})
            L.append(f"- [ ] **{pub}**｜视频：`{os.path.basename(mov_path)}`")
            L.append(f"  - 视频文件：`{mov_path}`")
            L.append(f"  - 短标题：`{it.get('video_title','')}`")
            L.append(f"  - 描述：{it.get('post_body','')}")
            L.append(f"  - 添加到合集：`{collection}`　|　定时发表：{date} {'08:00' if slot.get('publish')=='morning' else '18:00'}　|　声明原创：☑ 含AI生成内容：☑")
        L.append("")
    with open(pack_path, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    return pack_path


def write_readme(plan, out_dir, counts):
    week = plan["week"]
    L = [f"# {week} 视频号发布交付汇总\n",
         "> 本目录把「懂车帝数据 → 榜单图 → 视频 → 视频号发布」四个阶段的**产出物**按阶段归集，方便一次性取用发布。",
         "> 源生成代码在 `流水线/`（02_图片生成 generate.py / planner.py），本目录只放**成品与中间产物**。\n",
         "## 目录结构\n",
         "```",
         f"{week}_汇总/",
         "├── 1_数据计划/        阶段1：周计划（含已抓取的懂车帝数据快照）",
         "│   └── plan.json",
         "├── 2_榜单图片/        阶段2：榜单图（PNG，数据真相源）",
         "├── 3_视频/            阶段3：视频成品",
         "│   ├── 直接发布版/     .mov（ffmpeg 合成，图片+BGM，可直接发）",
         "│   └── 剪映草稿/       .draft 软链 → 剪映草稿箱（需手动导出）",
         "└── 4_发布物料/        阶段4：发布用的文案",
         "    ├── 发布文案.md    母版：标题/描述(含话题)/视频标题(≤16字)",
         "    └── 发布物料包.md  可执行清单：按天排列+勾选框+每条视频全路径",
         "```\n",
         f"## 本次产出（{week}，数据月份 {plan.get('month','')}，类型 {plan.get('type','')}）\n",
         f"- 榜单图：{counts.get('images',0)} 张",
         f"- 视频：{counts.get('videos',0)} 个（直接发布版）",
         f"- 草稿软链：{counts.get('drafts',0)} 个",
         f"- 发布物料：{counts.get('packs',0)} 份（文案 + 物料包）\n",
         f"## 发布前提",
         "- 账号需**已实名 + 近 30 天发过 3 条原创**；定时仅支持**未来 7 天**内。",
         "- 超过发布日的槽位（如 D01/D02）建议顺延排期。\n",
         "## 说明",
         "- 直接发布版 `.mov` 与 `2_榜单图片` 为**实拷贝**，独立于源目录，可单独打包外发。",
         "- 剪映草稿为**软链接**，原件位于 `~/Movies/JianyingPro/User Data/Projects/com.lveditor.draft/`，剪映读写的是原件；",
         "  移动本汇总目录不会导致草稿失效，但原草稿箱里的文件请勿删除。\n",
         "## 换电脑复现",
         "- 整个 `流水线/` 目录 + 本汇总目录一起拷走即可；",
         "- 数据铁律：销量全部来自懂车帝接口，图片底部带数据来源标注。"]
    with open(os.path.join(out_dir, "README.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--week-dir", help="源周目录（含 plan.json/images/），默认自动列出")
    ap.add_argument("--out", default=OUT_HOME, help="输出根目录（默认 流水线/周交付物/）")
    ap.add_argument("--bgm", default="", help="配乐路径（可选，合成视频时混入）")
    ap.add_argument("--collection", default="9月汽车销售榜单", help="视频号合集名（添加到合集）")
    ap.add_argument("--reuse-videos", action="store_true", help="周目录已有 .mov 则直接复用")
    ap.add_argument("--drafts", action="store_true", help="额外生成剪映草稿软链")
    ap.add_argument("--list", action="store_true", help="列出已有周目录")
    a = ap.parse_args()

    if a.list:
        for d in find_week_dirs():
            print(os.path.basename(d))
        return

    if not a.week_dir:
        print("请指定 --week-dir，可用周目录：")
        for d in find_week_dirs():
            print("  ", d)
        return

    week_dir = os.path.abspath(a.week_dir)
    plan = load_plan(week_dir)
    week = plan["week"]
    out_dir = os.path.join(a.out, f"{week}_汇总")
    os.makedirs(out_dir, exist_ok=True)

    print(f"==> 汇总 {week}（数据月份 {plan.get('month','')}）→ {out_dir}")

    # 1. 数据计划
    d1 = os.path.join(out_dir, "1_数据计划")
    os.makedirs(d1, exist_ok=True)
    shutil.copy2(os.path.join(week_dir, "plan.json"), os.path.join(d1, "plan.json"))
    print("  [1/5] 数据计划 plan.json ✓")

    # 2. 榜单图片
    d2 = os.path.join(out_dir, "2_榜单图片")
    n_img = collect_images(week_dir, plan, d2)
    print(f"  [2/5] 榜单图片 {n_img} 张 ✓")

    # 3. 视频
    d3 = os.path.join(out_dir, "3_视频")
    d3v = os.path.join(d3, "直接发布版")
    n_vid = ensure_videos(week_dir, plan, d3v, a.reuse_videos, a.bgm)
    print(f"  [3/5] 直接发布版视频 {n_vid} 个 ✓")
    n_draft = 0
    if a.drafts:
        n_draft = make_draft_links(plan, d3v, os.path.join(d3, "剪映草稿"))
        print(f"  [3/5] 剪映草稿软链 {n_draft} 个 ✓")

    # 4. 发布物料
    d4 = os.path.join(out_dir, "4_发布物料")
    os.makedirs(d4, exist_ok=True)
    # 文案：优先复用周目录 posts/ 已生成的母版；没有则从 plan 生成占位
    posts_src = os.path.join(week_dir, "posts")
    posts_md = os.path.join(d4, f"{week}_发布文案.md")
    if os.path.isdir(posts_src):
        src_md = glob.glob(os.path.join(posts_src, "*发布文案*.md"))
        if src_md:
            shutil.copy2(src_md[0], posts_md)
    elif not os.path.exists(posts_md):
        with open(posts_md, "w", encoding="utf-8") as f:
            f.write(f"# {week} 发布文案\n> 未在源周目录找到已生成的文案，请先运行 02_图片生成/generate.py --plan <plan.json>\n")
    pack = build_material_pack(plan, posts_md, d3v, os.path.join(d4, f"{week}_发布物料包.md"),
                               collection=a.collection)
    print(f"  [4/5] 发布物料：文案 + 物料包 ✓")

    # README
    write_readme(plan, out_dir, {"images": n_img, "videos": n_vid, "drafts": n_draft, "packs": 2})
    print(f"  [5/5] README ✓\n")
    print(f"✅ 完成 → {out_dir}")


if __name__ == "__main__":
    main()
