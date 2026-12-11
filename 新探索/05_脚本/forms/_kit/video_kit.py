# -*- coding: utf-8 -*-
"""成片层：一张成图 + 一段口播 → 竖屏 mp4 + 封面。

底层仍用 short-video-kit 的 svk（SAMI 配音为主、edge-tts 兜底、ffmpeg 合成），
但**合成这一段自己接管**，原因有三：

1. 片长硬上限 10 秒。svk 默认 total=8s / max_vo=7.3s 会把长口播 atempo 压快（像快进），
   而平台侧要求「不超过 10 秒」，所以先出配音、量真实时长、再把 total 卡进 10 秒。
2. 动效只有 wipe / drop 两种，13 条片子全一个揭幕方式，视频号判同质化。
   这里补三支：focus（推镜回落）、cascade（横带左右交替）、rise（整图上推）。
3. BGM 永远第一首。这里按形态分派，并用 AI_CAR_BGM_FIXED=1 保留"固定曲"回退。

对外仍是 `compose(img, copy, ...) -> {"ok": bool, "mp4": ..., "cover": ..., "reason": ...}`，
任何环节失败都不抛异常。

输出（跟随 week_config 的期次目录）：
    04_成片/<期次>/新形态/<图名>.mp4
    04_成片/<期次>/新形态/audio/<图名>.mp3
    04_成片/<期次>/新形态/_cover/<图名>_封面.png
"""
import asyncio
import itertools
import os
import subprocess
import sys
from dataclasses import replace

from PIL import Image, ImageDraw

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

# 片长硬上限（平台要求 ≤10 秒，卡 9.8 免得正好擦边被判超）
HARD_MAX = 9.8
# 口播超过这个长度会提示"文案太长"
MAX_ACCEPT_DUR = HARD_MAX - 0.4

DEFAULT_MODE = "wipe"

# 动效：同一批 13 条五种都用上，避免整批一个揭幕方式
MODES = ("wipe", "focus", "cascade", "flush", "rise")
MODES_BY_FORM = {
    "recall_rank": "wipe",          # 榜单：跟着念往下揭
    "energy_compare": "focus",      # 双车：推镜回落到车
    "segment_rank": "flush",        # 三格卡片：整图左推
    "group_compare": "cascade",     # 集团对拍：标题落 + 内容右滑
    "brand_sales": "cascade",
    "export_brand": "wipe",
    "credit_compare": "flush",
    "used_value": "flush",
    "industry_brief": "rise",       # 快讯：整图上推
    "corp_revenue": "rise",
    "group_series": "rise",
    "region_export": "wipe",
    # ---- 日更三槽（老形态）：每天三条、同一形态隔天就出现，所以给候选池按 idx 轮换 ----
    "rank": ("wipe", "focus", "flush"),
    "compare": ("cascade", "rise", "focus"),
    "single": ("focus", "wipe", "rise"),
    "review_rank": ("wipe", "cascade", "flush"),
    "corp_rank": ("rise", "flush", "wipe"),
}
# B4 同形态出两张，第二张换一种动效
MODE_BY_IDX = {"group_compare": {0: "cascade", 1: "wipe"}}

# BGM 按形态分派：一个形态一首，尽量不撞
BGM_BY_FORM = {
    "recall_rank": "气场",
    "energy_compare": "breath",
    "brand_sales": "anothersunrise",
    "segment_rank": "超模",
    "export_brand": "loyal",
    "group_compare": "唯我",
    "credit_compare": "enennn",
    "used_value": "威士忌",
    "industry_brief": "wake",
    "corp_revenue": "myheart",
    "group_series": "青云志",
    "region_export": "雷军",
    # ---- 日更三槽（老形态）：一天三条、周内 9~21 条，池要够大才不会天天同一首 ----
    "rank": ("气场", "wake", "loyal", "anothersunrise"),
    "compare": ("唯我", "超模", "breath", "loyal", "wake"),
    "single": ("breath", "wake", "anothersunrise", "myheart"),
    "review_rank": ("气场", "enennn", "myheart", "唯我"),
    "corp_rank": ("青云志", "雷军", "威士忌", "loyal"),
}
BGM_BY_IDX = {"group_compare": {0: "唯我", 1: "雷军"}}


def _load_svk():
    """导入 svk 的 config / tts / audio / cover，只导一次。"""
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
            _MODS.update({"audio": audio, "config": config, "cover": cover,
                          "tts": tts, "root": root})
            return _MODS
        except Exception as e:  # noqa: BLE001
            errs.append("%s (%s)" % (root, type(e).__name__))
    raise RuntimeError("找不到 short-video-kit 的 svk 包；试过：%s" % (errs or "路径均不存在"))


def video_dir():
    d = os.path.join(C.OUTDIR, "新形态")
    os.makedirs(d, exist_ok=True)
    return d


def pick_mode(form_id, idx=0):
    v = MODE_BY_IDX.get(form_id, {}).get(idx) or MODES_BY_FORM.get(form_id, DEFAULT_MODE)
    # 一个形态可以登记动效池（tuple），按本条序号轮换——日更高频形态靠这个避免天天同一个揭幕
    if isinstance(v, (list, tuple)):
        return v[idx % len(v)] if v else DEFAULT_MODE
    return v


def cfg_for(dur):
    """按配音真实时长造一份临时配置：片长卡进 10 秒，揭幕吃满前半段。"""
    m = _load_svk()
    total = round(min(HARD_MAX, max(7.8, dur + 2.6)), 2)   # 配音念完后留 2.6s 看完整图
    return replace(
        m["config"].CONFIG,
        total=total,
        max_vo=round(max(4.0, total - 0.35), 2),  # 只在极端超长时才微加速
        cover_at=round(total * 0.68, 2),
        # wipe 吃满总长的七成，和口播同步念完
        wipe_sec=min(7.2, max(3.0, total * 0.72)),
        drop_gap=0.16,
        drop_slide=0.36,
        drop_drop=54,
    )


# ---------------- 动效帧 ----------------
def _ease(t):
    t = 0.0 if t < 0 else (1.0 if t > 1 else t)
    return 1 - (1 - t) ** 3


def _frames(img, mode, cfg, card_lead=0.0):
    """逐帧产出 RGB 图：wipe / rise / flush / cascade / focus。

    原语只有两个：整图 copy 后画背景色矩形遮罩（硬边擦除），或 crop+resize 缩放。
    不用 paste 位移——paste 在长序列里出现过残帧，遮罩法最稳。

    边界约定：
      竖直边界只落在 hs（标题区下沿的空白带）或整幅边，不切行；
      水平边擦沿全高走，只在 X 方向推进，不切行。

    card_lead: 片头先给完整图的帧数（发布版缩略图取首帧，必须是一整张卡）。
    """
    W, H = img.size
    bg = img.getpixel((6, 6))
    body = int(cfg.total * cfg.fps)
    hs = int(H * 0.20)                     # 标题区 / 内容区的安全分界线

    for _ in range(max(0, int(card_lead * cfg.fps))):
        yield img.copy()

    if mode == "wipe":                     # 上 → 下 揭（跟着口播念）
        need = max(1, int(cfg.wipe_sec * cfg.fps))
        for i in range(body):
            im = img.copy()
            y = int(H * min(1.0, i / need))
            if y < H:
                ImageDraw.Draw(im).rectangle((0, y, W, H), fill=bg)
            yield im
        return

    if mode == "rise":                     # 下 → 上 揭（遮住上方，露出下方）
        need = max(1, int(cfg.total * 0.50 * cfg.fps))
        for i in range(body):
            im = img.copy()
            y = int(H * (1 - _ease(i / need)))   # 上方未揭示高度
            if y > 0:
                ImageDraw.Draw(im).rectangle((0, 0, W, y), fill=bg)
            yield im
        return

    if mode == "flush":                    # 左 → 右 擦
        need = max(1, int(cfg.total * 0.50 * cfg.fps))
        for i in range(body):
            im = img.copy()
            x = int(W * _ease(i / need))       # 已揭示宽度
            if x < W:
                ImageDraw.Draw(im).rectangle((x, 0, W, H), fill=bg)
            yield im
        return

    if mode == "cascade":                  # 标题上揭 + 内容从右往左揭
        t1 = max(1, int(cfg.total * 0.22 * cfg.fps))
        t2 = max(1, int(cfg.total * 0.48 * cfg.fps))
        gap = int(0.1 * cfg.fps)
        for i in range(body):
            im = img.copy()
            d = ImageDraw.Draw(im)
            y1 = int(hs * (1 - _ease(i / t1)))          # 标题区未揭示部分
            if y1 > 0:
                d.rectangle((0, 0, W, y1), fill=bg)
            x2 = int(W * (1 - _ease((i - gap) / t2)))    # 内容区左侧未揭示宽度
            if x2 > 0:
                d.rectangle((0, hs, x2, H), fill=bg)
            yield im
        return

    # focus：从放大 1.18 倍的中心回落
    need = max(1, int(cfg.total * 0.45 * cfg.fps))
    cx, cy = W * 0.5, H * 0.42
    for i in range(body):
        s = 1.0 + 0.18 * (1 - _ease(i / need))
        cw, ch = W / s, H / s
        box = (max(0, cx - cw / 2), max(0, cy - ch / 2),
               min(W, cx + cw / 2), min(H, cy + ch / 2))
        yield img.crop(tuple(int(v) for v in box)).resize((W, H), Image.BILINEAR)


def _render(image, voice, out, bgm, mode, cfg, card_lead=0.0):
    """自己拼 ffmpeg 命令（filter 结构与 svk.compose 一致），返回 (code, err)。"""
    m = _load_svk()
    from svk.audio import probe_duration

    vd = probe_duration(voice)
    rate = 1.0
    if vd > cfg.max_vo:
        rate = min(1.35, vd / cfg.max_vo)
    atempo = ("atempo=%.3f," % rate) if rate > 1.001 else ""
    # 配音要等完片头全图再开口，否则第一句压在封面卡上
    lead_ms = int((cfg.lead + card_lead) * 1000)

    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    nframe = int(cfg.total * cfg.fps)

    if bgm:
        fc = ("[0:v]format=yuv420p[v];"
              "[1:a]%sadelay=%d|%d,asetpts=N/SR/TB[a1];"
              "[2:a]volume=%.3f,atrim=0:%s,asetpts=N/SR/TB[a2];"
              "[a1][a2]amix=inputs=2:duration=longest:dropout_transition=0,asetpts=N/SR/TB[a]"
              ) % (atempo, lead_ms, lead_ms, cfg.bgm_volume, cfg.total)
        cmd = [m["config"].ffmpeg(), "-y", "-v", "error",
               "-f", "rawvideo", "-pix_fmt", "rgb24",
               "-s", "%dx%d" % (cfg.width, cfg.height), "-r", str(cfg.fps), "-i", "-",
               "-i", voice, "-stream_loop", "-1", "-i", bgm,
               "-filter_complex", fc, "-map", "[v]", "-map", "[a]"]
    else:
        fc = ("[0:v]format=yuv420p[v];"
              "[1:a]%sadelay=%d|%d,asetpts=N/SR/TB[a]") % (atempo, lead_ms, lead_ms)
        cmd = [m["config"].ffmpeg(), "-y", "-v", "error",
               "-f", "rawvideo", "-pix_fmt", "rgb24",
               "-s", "%dx%d" % (cfg.width, cfg.height), "-r", str(cfg.fps), "-i", "-",
               "-i", voice, "-filter_complex", fc, "-map", "[v]", "-map", "[a]"]

    cmd += ["-t", str(cfg.total),
            "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-pix_fmt", "yuv420p", "-r", str(cfg.fps),
            "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
            "-movflags", "+faststart", out]

    img = Image.open(image).convert("RGB")
    if img.size != (cfg.width, cfg.height):
        img = img.resize((cfg.width, cfg.height), Image.LANCZOS)

    logp = out + ".fflog"
    with open(logp, "wb") as lf:
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=lf)
        try:
            for f in itertools.islice(_frames(img, mode, cfg, card_lead), nframe):
                p.stdin.write(f.tobytes())
            p.stdin.close()
        except Exception as e:  # noqa: BLE001
            p.kill()
            return 1, str(e)
        p.wait()
    err = open(logp, "rb").read().decode("utf-8", "ignore")[-400:]
    if p.returncode == 0:
        try:
            os.remove(logp)
        except OSError:
            pass
    return p.returncode, err


def _pick_bgm(pool, form_id, idx):
    """按形态取 BGM；AI_CAR_BGM_FIXED=1 时退回用户原来规范的固定曲。"""
    if not pool:
        return None
    if os.environ.get("AI_CAR_BGM_FIXED") == "1":
        for p in pool:
            if "青云志" in os.path.basename(p):
                return p
        return pool[0]
    keys = BGM_BY_IDX.get(form_id, {})
    kw = keys.get(idx) or BGM_BY_FORM.get(form_id)
    if kw:
        kws = kw if isinstance(kw, (list, tuple)) else (kw,)
        kw = kws[idx % len(kws)]
        for p in pool:
            if kw in os.path.basename(p):
                return p
    return pool[idx % len(pool)]


def compose(img_path, copy, bgm=None, mode=None, force=False, speaker=None,
            form_id=None, idx=0, card_lead=0.0):
    """成图 + 文案 → mp4。

    copy: {"标题", "短标题", "配音", "描述"}，口播取「配音」。
    mode: 不传则按 form_id 分派（见 MODES_BY_FORM）。
    force: 已存在同名 mp4 时是否重做。
    card_lead: 片头全图时长（老形态发布版首帧当缩略图，取 0.3s；专题片不需要）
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

    mode = mode or pick_mode(form_id, idx)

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
    cfg = cfg_for(dur)

    # 2) BGM
    bgm_path = None
    try:
        pool = m["audio"].list_bgm(bgm or C.BGM_DIR)
        bgm_path = _pick_bgm(pool, form_id, idx)
    except Exception:  # noqa: BLE001
        bgm_path = None

    # 3) 合成
    try:
        code, err = _render(img_path, vp, out, bgm_path, mode, cfg, card_lead)
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "reason": "合成异常 %s: %s" % (type(e).__name__, e)}

    if code != 0 or not os.path.exists(out):
        return {"ok": False, "reason": "ffmpeg 失败（code=%s）%s" % (code, (err or "")[:160])}

    # 4) 封面
    cov = os.path.join(out_dir, "_cover", stem + "_封面.png")
    os.makedirs(os.path.dirname(cov), exist_ok=True)
    cover_ok = False
    try:
        cover_ok, _cerr = m["cover"].extract_frame(out, cov, cfg=cfg)
    except Exception:  # noqa: BLE001
        cover_ok = False

    res = {
        "ok": True, "mp4": out, "voice": vp, "dur": round(dur, 1),
        "total": cfg.total, "mode": mode, "backend": used,
        "bgm": os.path.basename(bgm_path) if bgm_path else None,
        "size": os.path.getsize(out),
        "cover": cov if cover_ok else None,
    }
    if cfg.total >= HARD_MAX and dur > cfg.max_vo:
        res["warn"] = "口播 %.1fs 已顶到 10 秒上限，配音被微加速 %.2f 倍" % (dur, dur / cfg.max_vo)
    elif dur > MAX_ACCEPT_DUR:
        res["warn"] = "口播 %.1fs 偏长，建议压到 %d 字以内" % (dur, int(MAX_ACCEPT_DUR * 4.6))
    return res


def compose_by_rec(form_id, rec, idx=0, force=False, bgm=None, mode=None, imgdir=None,
                   card_lead=None):
    """老形态（日更三槽）用：成图由各自 render 出好，只接管文案与合成。

    与 recipes.video 的区别：不走 recipes.render（老形态有自己的版式与渲染模块），
    只接上两件事——口播走 voice、时长/动效/BGM 走 video_kit。
    card_lead 默认给 0.3s：发布版首帧当视频号缩略图，必须是一整张卡。
    """
    from . import voice

    name = (rec.get("成图") or "").strip()
    if not name:
        return {"ok": False, "reason": "rec 缺「成图」字段"}
    img = name if os.path.isabs(name) else os.path.join(imgdir or C.IMGDIR, name)
    if card_lead is None:
        card_lead = getattr(C, "CARD_LEAD", 0.3)
    res = compose(img, {"配音": voice.speak(form_id, rec)}, bgm=bgm, mode=mode,
                  force=force, form_id=form_id, idx=idx, card_lead=card_lead)
    # 老流水线（api/pipeline）按 r["out"] 取产物名，这里对齐
    if isinstance(res, dict) and res.get("ok"):
        res["out"] = res.get("mp4")
    return res


def batch(form_id, recs, force=False):
    """一个形态的多张图批量出片，返回结果列表。"""
    from . import recipes

    out = []
    for i, rec in enumerate(recs):
        img = recipes.render(form_id, rec)
        out.append(compose(img, recipes.copy(form_id, rec), force=force,
                           form_id=form_id, idx=i))
    return out