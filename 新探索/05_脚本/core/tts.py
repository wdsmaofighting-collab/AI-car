# -*- coding: utf-8 -*-
"""配音封装：一段文字 → 一个音频文件。

后端：SAMI 主路 + edge-tts 兜底（复用 jianying-editor 的 universal_tts）。
离线专属人声备选 CosyVoice2（Apache-2.0），属后续增强（铁律 71）。
"""
import asyncio
import os

from core import config as C


def _ensure_tts_path():
    p = os.path.join(C.JIANYING_SKILL, "scripts")
    if os.path.isdir(p) and p not in __import__("sys").path:
        __import__("sys").path.insert(0, p)
    return p


def voices():
    """可用音色清单。"""
    return list(C.SPEAKERS)


def speak(text, out, speaker=None, backend=None, allow_fallback=True):
    """生成配音，返回 (音频路径, 实际后端)；两路都失败返回 (None, None)。

    text            : 配音稿，≤30 字，禁小数价格
    out             : 输出音频路径（.mp3）
    speaker         : 音色；None 用清单第一个
    backend         : "sami" / "edge" / None 自动
    allow_fallback : sami 失败是否允许退 edge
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
