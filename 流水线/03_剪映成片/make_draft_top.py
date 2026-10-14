# -*- coding: utf-8 -*-
"""
AI评车 · 自动化草稿 top-样片：2026年8月 SUV 销量 TOP15
- 素材：懂车帝 rank_data API → HTML → Chrome 无头截图（top_series_poc/out/top_table_202608.jpg）
- 版式：全屏榜单图 + 顶部标题 + 底部互动引导
- 配音：edge-tts 男声 +15%（客观播报：时间+榜单主题+第一名数据+互动引导）
数据来源：懂车帝销量排行（零售量口径）2026-08
"""
import os
import sys

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
SKILL_ROOT = os.getenv("JY_SKILL_ROOT", "").strip()
if not SKILL_ROOT or not os.path.exists(os.path.join(SKILL_ROOT, "scripts", "jy_wrapper.py")):
    cands = [
        os.path.expanduser("~/Library/Application Support/Doubao/Profile 1/.doubao/agent_mode/workspace/.user_skills/jianying-editor"),
        os.path.join(CURRENT_DIR, ".user_skills", "jianying-editor"),
    ]
    SKILL_ROOT = next((p for p in cands if os.path.exists(os.path.join(p, "scripts", "jy_wrapper.py"))), "")
if not SKILL_ROOT:
    raise ImportError("找不到 jianying-editor skill root")
sys.path.insert(0, os.path.join(SKILL_ROOT, "scripts"))

from jy_wrapper import JyProject
from pyJianYingDraft.segment import ClipSettings

ASSETS = os.path.join(CURRENT_DIR, "assets")
os.makedirs(ASSETS, exist_ok=True)

# top 榜图片（已生成：2026-08 SUV TOP15）
TOP_IMG = os.path.join(CURRENT_DIR, "..", "top_series_poc", "out", "top_table_202608.jpg")
TOP_IMG = os.path.abspath(TOP_IMG)

TOTAL = "10s"
# 配音文案：客观、无废话、基于数据（精简版，目标 <10s）
NARRATION = "八月SUV销量榜出炉，卡罗拉锐放第一，博越L、荣放紧随其后。你关注的车排第几？"
TTS_RATE = "+15%"

# 文字布局
TITLE_FONT = 13.0
TITLE_Y = -0.86
TITLE_TEXT = "8月SUV销量 TOP15"
BOTTOM_FONT = 11.0
BOTTOM_Y = 0.90
BOTTOM_TEXT = "你关注的车排第几？"


def make_draft():
    print("==> 创建竖屏工程 1080x1920")
    project = JyProject("AI评车_8月SUV销量TOP15", width=1080, height=1920, overwrite=True)

    # 1) top 榜图片全屏铺底
    print("==> TOP榜图片")
    if os.path.exists(TOP_IMG):
        seg = project.add_media_safe(TOP_IMG, start_time="0s", duration=TOTAL, track_name="TopChart")
        if seg is not None:
            # 1080x1920 竖屏，图片为 1080x1920，直接铺满
            seg.clip_settings = ClipSettings(
                scale_x=1.0, scale_y=1.0, transform_y=0.0
            )
    else:
        print(f"   [warn] 缺 TOP 榜图片: {TOP_IMG}")

    # 2) 顶部标题 + 底部互动引导
    print("==> 顶部标题")
    project.add_text_simple(
        text=TITLE_TEXT,
        start_time="0s", duration=TOTAL,
        font_size=TITLE_FONT, color_rgb=(1.0, 1.0, 1.0),
        clip_settings=ClipSettings(transform_y=TITLE_Y),
        track_name="TitleTop",
    )
    print("==> 底部互动引导")
    project.add_text_simple(
        text=BOTTOM_TEXT,
        start_time="0s", duration=TOTAL,
        font_size=BOTTOM_FONT, color_rgb=(1.0, 0.85, 0.1),
        clip_settings=ClipSettings(transform_y=BOTTOM_Y),
        track_name="CTA",
    )

    # 3) 配音
    print("==> 配音（edge-tts +15%）")
    import asyncio
    import edge_tts
    voice_path = os.path.join(ASSETS, "voiceover_top.mp3")
    async def _gen():
        c = edge_tts.Communicate(NARRATION, "zh-CN-YunxiNeural", rate=TTS_RATE)
        await c.save(voice_path)
    asyncio.run(_gen())
    if os.path.exists(voice_path):
        project.add_audio_safe(voice_path, start_time="0s", track_name="VoiceOver")

    # 4) 保存
    print("==> 保存草稿")
    project.save()
    print("Done. 剪映草稿：AI评车_8月SUV销量TOP15")


if __name__ == "__main__":
    make_draft()
