# -*- coding: utf-8 -*-
"""
AI评车 · 自动化草稿 v3-AI：豪越L vs 瑞虎8 PRO
- 素材：AI 参考真实截图生成的整车图（assets/haoyueL_ai_gen.png / ruihu8pro_ai_gen.png），浅灰摄影棚背景
- 背景：深色渐变（白车对比明显）
- 信息卡：价格 + 懂车分（剪映文字功能，自动加）
- 配音：edge-tts 男声 +15%，8.4s（文案 B）
数据来源：懂车帝详情页截图 2026-10-10；AI 图依据真实车型截图生成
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
BG = os.path.join(ASSETS, "bg_v3_dark.jpg")

# AI 参考真实截图生成的整车图（深色背景版，与视频背景自然融合）
CAR_A = os.path.join(ASSETS, "haoyueL_ai_dark.png")      # 豪越L
CAR_B = os.path.join(ASSETS, "ruihu8pro_ai_dark.png")    # 瑞虎8 PRO

TOTAL = "9s"
# 配音文案 B（实测 8.4s）
NARRATION = "九到十三万怎么选？瑞虎8PRO懂车分3.76，豪越L空间更大、价格更低。你选哪台？"
TTS_RATE = "+15%"

# 信息卡内容（价格区间 + 懂车分）
INFO_A = ["豪越L", "8.99万起", "懂车分 3.73"]
INFO_B = ["瑞虎8 PRO", "9.19万起", "懂车分 3.76"]

# 布局参数（画布 1080x1920；transform_y 单位=半个画布高=960px，transform_x 单位=半个画布宽=540px）
CAR_SCALE = 0.34          # AI 图 2364x1773，显示约 804x603px
CAR_A_Y = -0.48           # 豪越L 上排（更靠上，给中缝留空间）
CAR_B_Y = 0.48            # 瑞虎8PRO 下排
INFO_FONT = 9.0
INFO_A_X = -0.30          # 信息卡A 中缝左侧
INFO_A_Y = 0.0
INFO_B_X = 0.30           # 信息卡B 中缝右侧
INFO_B_Y = 0.0
TITLE_FONT = 13.0         # 顶部互动引导字号（复刻示例：顶部"你选哪台？"）
TITLE_Y = -0.86
TITLE_TEXT = "你选哪台？"
BOTTOM_FONT = 11.0        # 底部主题字号（复刻示例：底部"9-13万 中型SUV怎么选？"）
BOTTOM_Y = 0.90
BOTTOM_TEXT = "9-13万 中型SUV怎么选？"


def make_draft():
    print("==> 创建竖屏工程 1080x1920")
    project = JyProject("AI评车_豪越Lvs瑞虎8PRO_v3_AI", width=1080, height=1920, overwrite=True)

    # 1) 深色渐变背景
    print("==> 背景")
    project.add_media_safe(BG, start_time="0s", duration=TOTAL, track_name="Background")

    # 2) 两车 AI 生成图（上/下排列）
    print("==> 豪越L AI图（上半）")
    if os.path.exists(CAR_A):
        seg_a = project.add_media_safe(CAR_A, start_time="0s", duration=TOTAL, track_name="Cars")
        if seg_a is not None:
            seg_a.clip_settings = ClipSettings(
                scale_x=CAR_SCALE, scale_y=CAR_SCALE, transform_y=CAR_A_Y
            )
    else:
        print(f"   [warn] 缺豪越L AI图: {CAR_A}")

    print("==> 瑞虎8 PRO AI图（下半）")
    if os.path.exists(CAR_B):
        seg_b = project.add_media_safe(CAR_B, start_time="0s", duration=TOTAL, track_name="Cars2")
        if seg_b is not None:
            seg_b.clip_settings = ClipSettings(
                scale_x=CAR_SCALE, scale_y=CAR_SCALE, transform_y=CAR_B_Y
            )
    else:
        print(f"   [warn] 缺瑞虎8PRO AI图: {CAR_B}")

    # 3) 顶部互动引导 + 信息卡 + 底部主题（复刻示例视频构图）
    print("==> 顶部互动引导")
    project.add_text_simple(
        text=TITLE_TEXT,
        start_time="0s", duration=TOTAL,
        font_size=TITLE_FONT, color_rgb=(1.0, 1.0, 1.0),
        clip_settings=ClipSettings(transform_y=TITLE_Y),
        track_name="TitleTop",
    )
    print("==> 信息卡（豪越L）")
    project.add_text_simple(
        text="\n".join(INFO_A),
        start_time="0s", duration=TOTAL,
        font_size=INFO_FONT, color_rgb=(1.0, 0.85, 0.1),
        clip_settings=ClipSettings(transform_x=INFO_A_X, transform_y=INFO_A_Y),
    )
    print("==> 信息卡（瑞虎8 PRO）")
    project.add_text_simple(
        text="\n".join(INFO_B),
        start_time="0s", duration=TOTAL,
        font_size=INFO_FONT, color_rgb=(1.0, 0.85, 0.1),
        clip_settings=ClipSettings(transform_x=INFO_B_X, transform_y=INFO_B_Y),
        track_name="InfoB",
    )
    print("==> 底部主题")
    project.add_text_simple(
        text=BOTTOM_TEXT,
        start_time="0s", duration=TOTAL,
        font_size=BOTTOM_FONT, color_rgb=(1.0, 1.0, 1.0),
        clip_settings=ClipSettings(transform_y=BOTTOM_Y),
        track_name="CTA",
    )

    # 4) 配音
    print("==> 配音（edge-tts +15%）")
    import asyncio
    import edge_tts
    voice_path = os.path.join(ASSETS, "voiceover_v3.mp3")
    async def _gen():
        c = edge_tts.Communicate(NARRATION, "zh-CN-YunxiNeural", rate=TTS_RATE)
        await c.save(voice_path)
    asyncio.run(_gen())
    if os.path.exists(voice_path):
        project.add_audio_safe(voice_path, start_time="0s", track_name="VoiceOver")

    # 5) 保存
    print("==> 保存草稿")
    project.save()
    print("Done. 剪映草稿：AI评车_豪越Lvs瑞虎8PRO_v3_AI")


if __name__ == "__main__":
    make_draft()
