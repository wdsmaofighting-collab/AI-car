# -*- coding: utf-8 -*-
"""成片层：一张成图 + 一段口播 → 竖屏 mp4 + 封面。

底层是 short-video-kit 的 svk（SAMI 配音为主、edge-tts 兜底，ffmpeg 合成）。
本模块做三件事：定位 svk、接业务口径（目录/音色/BGM 沿用 week_config）、
把结果统一成 `{"ok": bool, "mp4": ..., "cover": ..., "reason": ...}`，任何环节失败都不抛异常。

关键约定：**成片时长跟着配音走，不把配音压快**。
svk 默认 total=8s / max_vo=7.3s，会把 18 秒的榜单口播 atempo 压成 7 秒（听起来像快进），
所以这里先出配音、量出真实时长，再造一个临时 cfg 传下去。榜单类口播本来就要 15~22 秒。

输出（跟随 week_config 的期次目录）：
    04_成片/<期次>/新形态/<图名>.mp4
    04_成片/<期次>/新形态/audio/<图名>.mp3
    04_成片/<期次>/新形态/_cover/<图名>_封面.png
"""
import asyncio
import os
import sys
from dataclasses import replace

import core.config as C

_MODS = {}

# svk 的三条候选路径：环境变量 → Agent 技能库 → 项目内 vendored
_SVK_CANDIDATES = [
    os.environ.get("SVK_SCRIPTS") or "",
    os.path.join(os.environ.get("USERPROFILE", ""),
                 "AppData", "Local", "Doubao", "User Data", "Default", ".doubao",
                 "agent_mode", "workspace", ".user_skills", "short-video-kit", "scripts"),
    os.path.join(C.BASE, "_vendor", "short-video-kit", "scripts"),
]

DEFAULT_MODE = "wipe"      # 深色面板卡片用 wipe 揭幕；drop 弹入在深底上会穿帮
MAX_ACCEPT_DUR = 35.0      # 口播超过这个长度会提示"文案太长"


def _load_svk():
    """导入 svk 的 config / tts / audio / cover / compose，只导一次。"""
    if _MODS:
        return _MODS
    errs = []
    for root in _SVK_CANDIDATES:
        if not root or not os.path.isdir(os.path.join(root, "svk")):
            continue
        if root not in sys.path:
            sys.path.insert(0, root)
        os.environ.setdefault("SVK_FFMPEG", C.FF)
        os.environ.setdefault("SVK_FFPROBE", C.FP)
        try:
            from svk import audio, config, cover, tts  # noqa: E402
            from svk.compose import compose as svk_compose  # noqa: E402
            _MODS.update({"audio": audio, "config": config, "cover": cover,
                          "tts": tts, "compose": svk_compose, "root": root})
            return _MODS
        except Exception as e:  # noqa: BLE001
            errs.append("%s (%s)" % (root, type(e).__name__))
    raise RuntimeError("找不到 short-video-kit 的 svk 包；试过：%s" % (errs or "路径均不存在"))


def video_dir():
    d = os.path.join(C.OUTDIR, "新形态")
    os.makedirs(d, exist_ok=True)
    return d


def cfg_for(dur):
    """按配音真实时长造一份临时配置：不加速、揭幕时间跟着拉长、封面取 7 成处。"""
    m = _load_svk()
    total = max(8.0, round(dur + 1.2, 1))
    return replace(
        m["config"].CONFIG,
        total=total,
        max_vo=max(4.0, total - 0.9),          # 不压缩，只留 0.9s 余量
        cover_at=round(total * 0.72, 1),
        # 揭幕占全片 45%，短片段别揭太快、长片段别揭完就干等
        wipe_sec=min(9.0, max(3.5, total * 0.45)),
    )


def compose(img_path, copy, bgm=None, mode=None, force=False, speaker=None):
    """成图 + 文案 → mp4。

    copy: {"标题", "短标题", "配音", "描述"}，口播取「配音」。
    force: 已存在同名 mp4 时是否重做。
    """
    if not img_path or not os.path.exists(img_path):
        return {"ok": False, "reason": "成图不存在：%s" % img_path}

    try:
        m = _load_svk()
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "reason": str(e)}

    text = ((copy or {}).get("配音") or (copy or {}).get("标题") or "").strip()
    if len(text) < 8:
        return {"ok": False, "reason": "口播文本过短（%d 字）" % len(text)}

    stem = os.path.splitext(os.path.basename(img_path))[0]
    out_dir = video_dir()
    out = os.path.join(out_dir, stem + ".mp4")
    if os.path.exists(out) and not force:
        return {"ok": True, "mp4": out, "skipped": True, "reason": "已存在，跳过（force=True 可重做）"}

    # 1) 先出配音，拿到真实时长
    voice = os.path.join(out_dir, "audio", stem + ".mp3")
    os.makedirs(os.path.dirname(voice), exist_ok=True)
    try:
        vp, used = asyncio.run(m["tts"].generate_voice_with_meta(
            text, voice, speaker=speaker or (C.SPEAKERS[0] if C.SPEAKERS else "zh_male_huoli")))
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "reason": "配音失败 %s: %s" % (type(e).__name__, e)}
    if not (vp and os.path.exists(vp) and os.path.getsize(vp) > 1000):
        return {"ok": False, "reason": "配音文件为空"}

    dur = m["audio"].probe_duration(vp) or 0.0

    # 2) BGM
    bgm_path = None
    try:
        pool = m["audio"].list_bgm(bgm or C.BGM_DIR)
        bgm_path = m["audio"].pick_bgm(pool, index=0)
    except Exception:  # noqa: BLE001
        bgm_path = None

    # 3) 合成（时长按配音走）
    try:
        code, err = m["compose"](img_path, vp, out, bgm=bgm_path,
                                 mode=mode or DEFAULT_MODE, is_e=False, cfg=cfg_for(dur))
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "reason": "合成异常 %s: %s" % (type(e).__name__, e)}

    if code != 0 or not os.path.exists(out):
        return {"ok": False, "reason": "ffmpeg 失败（code=%s）%s" % (code, (err or "")[:160])}

    # 4) 封面
    cov = os.path.join(out_dir, "_cover", stem + "_封面.png")
    os.makedirs(os.path.dirname(cov), exist_ok=True)
    cover_ok = False
    try:
        cover_ok, _cerr = m["cover"].extract_frame(out, cov, cfg=cfg_for(dur))
    except Exception:  # noqa: BLE001
        cover_ok = False

    res = {
        "ok": True, "mp4": out, "voice": vp, "dur": round(dur, 1),
        "backend": used, "bgm": bgm_path,
        "size": os.path.getsize(out),
        "cover": cov if cover_ok else None,
    }
    if dur > MAX_ACCEPT_DUR:
        res["warn"] = "口播 %.1fs 偏长，建议把文案压到 %d 字以内" % (dur, int(MAX_ACCEPT_DUR * 4.6))
    return res


def batch(form_id, recs, force=False):
    """一个形态的多张图批量出片，返回结果列表。"""
    from . import recipes

    out = []
    for rec in recs:
        img = recipes.render(form_id, rec)
        out.append(compose(img, recipes.copy(form_id, rec), force=force))
    return out