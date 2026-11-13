# -*- coding: utf-8 -*-
"""配音能力：一段文字 → 一个音频文件。

    from api import speak
    path, backend = speak("十万块 两台车怎么选", "out.mp3", speaker="zh_male_huoli")
"""
import asyncio
import os
import sys

_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)

import week_config as C  # noqa: E402


def _ensure_tts_path():
    """把 jianying-editor 的 scripts 目录挂上 sys.path（TTS 实现在这里）"""
    p = os.path.join(C.JIANYING_SKILL, "scripts")
    if os.path.isdir(p) and p not in sys.path:
        sys.path.insert(0, p)
    return p


def voices():
    """可用音色清单（week_config.SPEAKERS）。加音色只改这一处。"""
    return list(C.SPEAKERS)


def speak(text, out, speaker=None, backend=None, allow_fallback=True):
    """生成配音，返回 (音频路径, 实际使用的后端)。

    text            : 配音稿，建议 ≤30 字，禁小数价格
    out             : 输出音频路径（.mp3）
    speaker         : 音色；None 用清单第一个
    backend         : "sami" 强制智能配音 / "edge" 强制备选 / None 自动（先 sami 再 edge）
    allow_fallback  : sami 失败时是否允许退到 edge
    返回 (None, None) 表示两路都失败。
    """
    _ensure_tts_path()
    from universal_tts import generate_voice_with_meta  # noqa: WPS433

    speaker = speaker or (C.SPEAKERS[0] if C.SPEAKERS else "zh_male_huoli")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    path, used = asyncio.run(generate_voice_with_meta(
        text, out, speaker, backend=backend, allow_fallback=allow_fallback))
    if path and os.path.exists(path) and os.path.getsize(path) > 1000:
        return path, used
    return None, None
