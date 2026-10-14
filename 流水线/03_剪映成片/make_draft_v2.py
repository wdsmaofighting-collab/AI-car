# -*- coding: utf-8 -*-
"""
AI评车 · 自动化草稿 v2：豪越L vs 瑞虎8（抠图版 + 配音，无字幕）
- 两车均为懂车帝全景图抠图、等身高、车牌已替换为"AI评车"
- 配音走 edge-tts（无字幕，避免遮挡图片文字）
数据来源：懂车帝车系页 2026-10-10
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
from pyJianYingDraft.text_segment import TextStyle, TextBorder

ASSETS = os.path.join(CURRENT_DIR, "assets")
BG = os.path.join(ASSETS, "bg_gradient.jpg")
CAR_A = os.path.join(ASSETS, "haoyueL_norm.png")   # 豪越L 抠图 等高560
CAR_B = os.path.join(ASSETS, "ruihu8_norm.png")    # 瑞虎8 抠图 等高560

TOTAL = "9s"

# 配音文案（客观、简洁，9 秒内；edge-tts 云希男声 +15% 语速实测 8.1s）
NARRATION = (
    "八到十二万中型SUV怎么选？瑞虎8懂车分3.75，豪越L空间更大。你选哪台？"
)
TTS_RATE = "+15%"

# 画面文字（不放字幕轨道，仅作为信息参考，实际不加字幕）
TITLE_A = "吉利 豪越L"
TITLE_B = "奇瑞 瑞虎8"


def make_draft():
    print("==> 创建竖屏工程 1080x1920")
    project = JyProject("AI评车_豪越Lvs瑞虎8_v2", width=1080, height=1920, overwrite=True)

    # 1) 背景
    print("==> 背景图")
    project.add_media_safe(BG, start_time="0s", duration=TOTAL, track_name="Background")

    # 2) 两车抠图：豪越L 上、瑞虎8 下（等高 560，画布内缩放铺半屏）
    print("==> 豪越L 抠图（上半）")
    seg_a = project.add_media_safe(CAR_A, start_time="0s", duration=TOTAL, track_name="Cars")
    if seg_a is not None:
        # 1508x580 -> 铺到 ~1000 宽：scale 0.66，中心上移
        seg_a.clip_settings = ClipSettings(scale_x=0.66, scale_y=0.66, transform_y=-0.36)

    print("==> 瑞虎8 抠图（下半）")
    seg_b = project.add_media_safe(CAR_B, start_time="0s", duration=TOTAL, track_name="Cars2")
    if seg_b is not None:
        # 1662x580 -> scale 0.6，中心下移
        seg_b.clip_settings = ClipSettings(scale_x=0.6, scale_y=0.6, transform_y=0.36)

    # 3) 配音（无字幕）：edge-tts +15% 语速生成 mp3，再导入音频轨
    print("==> TTS 配音（edge-tts 男声 +15%）")
    import asyncio
    import edge_tts
    voice_path = os.path.join(ASSETS, "voiceover.mp3")
    async def _gen():
        c = edge_tts.Communicate(NARRATION, "zh-CN-YunxiNeural", rate=TTS_RATE)
        await c.save(voice_path)
    asyncio.run(_gen())
    if os.path.exists(voice_path):
        seg_voice = project.add_audio_safe(voice_path, start_time="0s", track_name="VoiceOver")
        if seg_voice is not None:
            print("   配音已添加:", voice_path)
        else:
            print("   [warn] 配音导入失败")
    else:
        print("   [warn] TTS 生成失败")

    # 4) 保存
    print("==> 保存草稿")
    project.save()
    print("Done. 剪映草稿：AI评车_豪越Lvs瑞虎8_v2")


if __name__ == "__main__":
    make_draft()
