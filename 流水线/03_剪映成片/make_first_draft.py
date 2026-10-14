# -*- coding: utf-8 -*-
"""
AI评车 · 第一条自动化草稿：豪越L vs 瑞虎8（竖屏 9s 对比卡）
数据来源：懂车帝车系页（2026-10-10 抓取）
版式复刻账号示例视频：浅灰渐变底 + 上下两车图 + 黄色优点文字卡
"""
import os
import sys

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
SKILL_ROOT = os.getenv("JY_SKILL_ROOT", "").strip()
if not SKILL_ROOT or not os.path.exists(os.path.join(SKILL_ROOT, "scripts", "jy_wrapper.py")):
    # 兜底探测
    cands = [
        os.path.expanduser("~/Library/Application Support/Doubao/Profile 1/.doubao/agent_mode/workspace/.user_skills/jianying-editor"),
        os.path.join(CURRENT_DIR, ".user_skills", "jianying-editor"),
    ]
    SKILL_ROOT = next((p for p in cands if os.path.exists(os.path.join(p, "scripts", "jy_wrapper.py"))), "")
if not SKILL_ROOT:
    raise ImportError("找不到 jianying-editor skill root，请设置 JY_SKILL_ROOT 环境变量")
sys.path.insert(0, os.path.join(SKILL_ROOT, "scripts"))

from jy_wrapper import JyProject
from pyJianYingDraft import trange
from pyJianYingDraft.segment import ClipSettings
from pyJianYingDraft.text_segment import TextStyle, TextBorder

ASSETS = os.path.join(CURRENT_DIR, "assets")
BG = os.path.join(ASSETS, "bg_gradient.jpg")          # 浅灰渐变 1080x1920
CAR_A = os.path.join(ASSETS, "haoyueL_2.jpg")          # 豪越L 黑车侧前 1200x807
CAR_B = os.path.join(ASSETS, "ruihu8_1.jpg")           # 瑞虎8 白车 懂车帝实拍 2508x1672

TOTAL = "9s"   # 总时长 9 秒

# ---------- 数据（懂车帝 2026-10-10） ----------
# 豪越L：经销商报价 8.99-13.59万 / 懂车分 3.73 / 热门榜 No.56 / 4865x1910x1770 轴距2825
# 瑞虎8：经销商报价 7.99-11.99万 / 懂车分 3.75 / 热门榜 No.7 / 4749x1880x1710 轴距2825

def make_draft():
    print("==> 创建竖屏工程 1080x1920")
    project = JyProject("AI评车_豪越Lvs瑞虎8", width=1080, height=1920, overwrite=True)

    # 1) 背景：浅灰渐变，铺满 9s
    print("==> 背景图")
    project.add_media_safe(BG, start_time="0s", duration=TOTAL, track_name="Background")

    # 2) 两车图：上 = 豪越L，下 = 瑞虎8（各自缩放铺半屏）
    print("==> 豪越L 图（上半）")
    seg_a = project.add_media_safe(CAR_A, start_time="0s", duration=TOTAL, track_name="Cars")
    if seg_a is not None:
        # 1200x807 → 半屏区 1080x~950，scale 让宽度铺满 1080（0.9），中心上移
        seg_a.clip_settings = ClipSettings(scale_x=0.92, scale_y=0.92, transform_y=-0.36)

    print("==> 瑞虎8 图（下半）")
    seg_b = project.add_media_safe(CAR_B, start_time="0s", duration=TOTAL, track_name="Cars2")
    if seg_b is not None:
        # 2508x1672 → 半屏，scale 让宽度铺满 1080（0.43），中心下移
        seg_b.clip_settings = ClipSettings(scale_x=0.44, scale_y=0.44, transform_y=0.36)

    # 3) 文字卡（黄字 + 黑描边，复刻示例视频风格）
    yellow = TextStyle(size=7.5, bold=True, color=(1.0, 0.78, 0.0), align=1)
    white_big = TextStyle(size=9.5, bold=True, color=(1.0, 1.0, 1.0), align=1)
    border = TextBorder(color=(0.0, 0.0, 0.0), alpha=1.0, width=35.0)

    def text(txt, start, dur, style, ty, track="Text"):
        seg = project.add_text_simple(
            txt, start_time=start, duration=dur, track_name=track,
            style=style, border=border,
            clip_settings=ClipSettings(transform_y=ty, transform_x=0.0),
        )
        return seg

    # 标题（0-3s 顶部）
    text("豪越L vs 瑞虎8", "0s", "3s", white_big, -0.62, track="Title")
    text("8-12万 中型SUV 怎么选？", "3s", "3s", yellow, -0.62, track="Title")

    # 豪越L 卡片（上半，图下方）
    text("吉利 豪越L", "6s", "3s", white_big, -0.10, track="CardA1")
    text("8.99万起 · 懂车分3.73", "6.6s", "2.4s", yellow, -0.02, track="CardA2")

    # 瑞虎8 卡片（下半，图下方）
    text("奇瑞 瑞虎8", "6s", "3s", white_big, 0.74, track="CardB1")
    text("7.99万起 · 懂车分3.75", "6.6s", "2.4s", yellow, 0.82, track="CardB2")

    # 4) 保存
    print("==> 保存草稿")
    project.save()
    print("Done. 剪映草稿：AI评车_豪越Lvs瑞虎8")


if __name__ == "__main__":
    make_draft()
