# -*- coding: utf-8 -*-
"""W45 单条试跑配音：universal_tts SAMI 后端（zh_male_huoli）"""
import asyncio, os, sys

SKILL_SCRIPTS = r"C:\Users\peace\AppData\Local\Doubao\User Data\Default\.doubao\agent_mode\workspace\.user_skills\jianying-editor\scripts"
sys.path.insert(0, SKILL_SCRIPTS)
from universal_tts import generate_voice

WORK = r"C:\Users\peace\Doubao\chats\2026-10-17\new-chat\ai_-car\流水线\02_图片生成\anim_demo\tts"
os.makedirs(WORK, exist_ok=True)

TEXT = "预算10到15万，9月插混轿车销量榜出炉，领克07GT卖了五千一百台夺冠。想买插混轿车，跟着榜单选准没错。"
OUT = os.path.join(WORK, "W45_D01_插混轿车10-15万榜.wav")

if __name__ == "__main__":
    path = asyncio.run(generate_voice(TEXT, OUT, "zh_male_huoli", backend="sami", allow_fallback=False))
    if path and os.path.exists(path):
        print("OK:", path, os.path.getsize(path))
    else:
        print("TTS FAIL")
