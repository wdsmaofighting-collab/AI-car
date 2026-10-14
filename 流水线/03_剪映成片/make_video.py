#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI评车流水线 · 阶段3：榜单图 → 剪映草稿（竖屏 1080x1920，9秒）
================================================================
用法：
  python3 make_video.py --image ../02_图片生成/output/T12_202609.png \
                        --name "AI评车_9月燃油榜" \
                        --title "9月燃油车销量排行榜" \
                        --narration "九月燃油车销量榜出炉，卡罗拉锐放第一，卖出16865台。你关注的车排第几？"

依赖：剪映专业版 + jianying-editor skill（自动探测）
产出：剪映草稿（打开剪映专业版即可看到，导出成片 MP4）
"""
import argparse
import os
import sys

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
SKILL_CANDS = [
    os.getenv("JY_SKILL_ROOT", "").strip(),
    os.path.expanduser("~/Library/Application Support/Doubao/Profile 1/.doubao/agent_mode/workspace/.user_skills/jianying-editor"),
    os.path.expanduser("~/.doubao/agent_mode/workspace/.user_skills/jianying-editor"),
    os.path.expanduser(r"~\.doubao\agent_mode\workspace\.user_skills\jianying-editor"),
    os.path.join(CURRENT_DIR, "..", "jianying-editor"),
    os.path.join(CURRENT_DIR, ".user_skills", "jianying-editor"),
]
SKILL_ROOT = next((p for p in SKILL_CANDS if p and os.path.exists(os.path.join(p, "scripts", "jy_wrapper.py"))), "")
if not SKILL_ROOT:
    raise ImportError("找不到 jianying-editor skill root，请检查剪映自动化 skill 安装位置")
sys.path.insert(0, os.path.join(SKILL_ROOT, "scripts"))
sys.path.insert(0, os.path.join(SKILL_ROOT, "scripts", "vendor"))

from jy_wrapper import JyProject  # noqa: E402

TOTAL = "9s"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", required=True, help="榜单图路径")
    ap.add_argument("--name", required=True, help="剪映草稿名")
    ap.add_argument("--title", default="销量排行榜", help="顶部标题文字")
    ap.add_argument("--bottom", default="你关注的车排第几？", help="底部互动引导")
    ap.add_argument("--narration", default="", help="配音文案（可选，留空不配音）")
    ap.add_argument("--duration", default="8s", help="画面时长（秒，默认8s，统一不超过8s）")
    ap.add_argument("--bgm-id", default="", help="剪映云端音乐 music_id（用收藏的免费音乐）")
    ap.add_argument("--bgm-pool", default="", help="音乐池：逗号分隔多个 music_id，随机选一首（如 --bgm-pool \"id1,id2\"）")
    ap.add_argument("--bgm-file", default="", help="本地 BGM 文件路径（备用，与 --bgm-id/--bgm-pool 二选一）")
    a = ap.parse_args()

    if not os.path.exists(a.image):
        raise FileNotFoundError(f"榜单图不存在: {a.image}")

    print(f"==> 创建竖屏工程 1080x1920: {a.name}（时长 {a.duration}）")
    project = JyProject(a.name, width=1080, height=1920, overwrite=True)

    # 1. 榜单图铺满时间线（时长 a.duration）
    seg = project.add_media_safe(a.image, start_time="0s", duration=a.duration, track_name="VideoTrack")
    if seg is None:
        print("❌ 图片导入失败"); return 1
    print("   [1/4] 榜单图已入轨")

    # 2. 顶部标题
    project.add_text_simple(a.title, start_time="0.3s", duration="4s", anim_in="复古打字机")
    print("   [2/4] 标题已添加")

    # 3. 底部互动引导
    if a.bottom:
        project.add_text_simple(a.bottom, start_time="5s", duration="3.5s", anim_in="向右滑动")
        print("   [3/4] 互动引导已添加")

    # 4. 配音（可选）
    if a.narration.strip():
        try:
            seg_tts = project.add_tts_intelligent(a.narration.strip(), speaker="zh_male_huoli", start_time="0.5s")
            print(f"   [4/4] 配音已添加: {'成功' if seg_tts else '失败(跳过)'}")
        except Exception as e:
            print(f"   [4/4] 配音失败(跳过): {str(e)[:100]}")
    else:
        print("   [4/4] 未指定配音，跳过")

    # 5. 背景音乐（收藏的免费音乐，支持音乐池随机）
    bgm_ok = False
    try:
        bgm_id = ""
        if a.bgm_pool.strip():
            pool = [x.strip() for x in a.bgm_pool.split(",") if x.strip()]
            if pool:
                bgm_id = __import__("random").choice(pool)
                print(f"   [5/4] 音乐池随机选中: {bgm_id}")
        elif a.bgm_id.strip():
            bgm_id = a.bgm_id.strip()
        if bgm_id:
            bgm = project.add_cloud_music(bgm_id, start_time="0s", duration=a.duration, track_name="BGM_Track")
            if bgm:
                bgm.volume = 0.8
                bgm_ok = True
                print(f"   [5/4] 云端BGM已添加: music_id={bgm_id}")
        elif a.bgm_file and os.path.exists(a.bgm_file):
            project.add_audio_safe(a.bgm_file, start_time="0s", duration=a.duration, track_name="BGM_Track")
            bgm_ok = True
            print(f"   [5/4] 本地BGM已添加: {a.bgm_file}")
    except Exception as e:
        print(f"   [5/4] BGM添加失败: {str(e)[:120]}")
    if not bgm_ok:
        print("   [5/4] 未添加BGM")

    project.save()
    print(f"\n✅ 草稿已生成: {a.name}")
    print(f"   草稿目录: {project.draft_dir}")
    print("   打开剪映专业版 → 草稿列表 → 导出成片 (MP4/H.264/1080x1920)")


if __name__ == "__main__":
    main()
