# -*- coding: utf-8 -*-
"""编排能力：按台账一条，把图 → 成片 → 封面 → 发布版 → 自检串起来。

    from api import pipeline
    pipeline.rebuild("2026-11-15_0700")
    pipeline.rebuild("2026-11-15_0700", what=("img", "cover"), backup=False, dry=True)

这一步只做「编排与落位」，真正的出图/合成/封面能力分别来自
image / video / cover 三个模块，改渲染逻辑请改那里，不要改这里。
"""
import os
import shutil
import subprocess

import week_config as C
from . import image, video, cover

STEPS = ("img", "video", "cover", "pub", "check")


def _probe(path):
    cmd = [C.FP, "-v", "error", "-select_streams", "v:0",
           "-show_entries", "stream=width,height,nb_frames,duration",
           "-show_entries", "format=duration", "-of", "default=nw=1", path]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    out = {}
    for line in r.stdout.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def _backup(path, tag="旧_"):
    """旧物料移入备份目录（可回溯），返回备份路径；不存在返回 None"""
    if not os.path.exists(path):
        return None
    os.makedirs(C.BAKDIR, exist_ok=True)
    name = os.path.basename(path)
    stem, ext = os.path.splitext(name)
    dst = os.path.join(C.BAKDIR, "%s%s%s" % (tag, stem, ext))
    n = 2
    while os.path.exists(dst):
        dst = os.path.join(C.BAKDIR, "%s%s_%d%s" % (tag, stem, n, ext))
        n += 1
    shutil.move(path, dst)
    return dst


def _settle(produced, target, do_backup=True, label="", log=print):
    """把能力模块产出的名字对齐到台账记录的名字（台账是唯一真源）"""
    if not produced or not os.path.exists(produced):
        return None
    if os.path.abspath(produced) == os.path.abspath(target):
        return target
    if os.path.exists(target) and do_backup:
        log("    备份 %s → %s" % (os.path.basename(target), os.path.basename(_backup(target))))
    os.makedirs(os.path.dirname(target), exist_ok=True)
    os.replace(produced, target)
    # 行动效 sidecar（<成图>.rows.json）跟着一起改名，否则逐行揭幕找不到行坐标
    side_src = os.path.splitext(produced)[0] + ".rows.json"
    side_dst = os.path.splitext(target)[0] + ".rows.json"
    if os.path.exists(side_src) and os.path.abspath(side_src) != os.path.abspath(side_dst):
        os.replace(side_src, side_dst)
    log("    对齐台账名：%s%s" % (os.path.basename(target), (" (%s)" % label) if label else ""))
    return target


def _prefix_of(rec):
    return os.path.splitext(rec["视频文件名"])[0].replace("_8s", "")


def _targets(rec):
    # 成片统一由 forms/_kit/video_kit 产出，落在 OUTDIR\新形态（日更与专题同一出口），
    # 文件名 = 成图名换 .mp4；台账里显式写了「视频文件名」时以台账为准
    stem = os.path.splitext(rec.get("成图") or "x.png")[0]
    vname = (rec.get("视频文件名") or "").strip() or (stem + ".mp4")
    return {
        "img": os.path.join(C.IMGDIR, rec["成图"]),
        "video": os.path.join(C.OUTDIR, "新形态", vname),
        "pub": os.path.join(C.PUBDIR, vname),
        "cover": os.path.join(C.COVDIR, _prefix_of(rec) + "_封面.png"),
        "cover34": os.path.join(C.COVDIR, _prefix_of(rec) + "_封面3x4.png"),
        "card": os.path.join(C.COVDIR, _prefix_of(rec) + "_卡片.png"),
    }


def find(key=None, date=None, tm=None, sched=None):
    for r in image.load_rows(sched):
        if key and image.key_of(r) == key:
            return r
        if date and tm and r["日期"] == date and r["时点"] == tm:
            return r
    return None


def rebuild(key=None, date=None, tm=None, what=STEPS, backup=True, dry=False, log=print):
    """按台账一条重做。返回结果 dict；失败抛 SystemExit（和 CLI 行为一致）。

    what   : 子集，可选 img/video/cover/pub/check
    backup : 旧物料先移入 04_成片\\_重做备份_<周>
    dry    : 只打印计划，不动任何文件
    """
    rec = find(key, date, tm)
    if not rec:
        raise SystemExit("台账里找不到该条：%s" % (key or ("%s %s" % (date, tm))))
    steps = [s.strip().lower() for s in what if s.strip()]
    bad = [s for s in steps if s not in STEPS]
    if bad:
        raise SystemExit("不支持的步骤：%s（可选 %s）" % (",".join(bad), ",".join(STEPS)))

    key = image.key_of(rec)
    paths = _targets(rec)
    log("=" * 64)
    log("重做：%s | 方式%s | %s vs %s" % (key, rec.get("对比方式"), rec.get("车A"), rec.get("车B")))
    log("成图：%s" % rec.get("成图"))
    log("成片：%s" % rec.get("视频文件名"))
    log("步骤：%s | 备份旧物料：%s" % ("→".join(steps), "是" if backup else "否"))
    if dry:
        log("[dry] 不执行")
        return {"ok": True, "dry": True, "key": key, "steps": steps, "paths": paths}

    C.ensure_dirs()
    done = []

    if "img" in steps:
        log("--- img ---")
        if backup:
            _backup(paths["img"])
        _settle(image.render(rec), paths["img"], backup, "图", log)
        done.append("img")

    if "video" in steps:
        log("--- video ---")
        if os.path.exists(paths["video"]):
            if not backup:
                raise SystemExit("成片已存在且未允许备份，终止：%s" % paths["video"])
            log("    备份旧成片 → %s" % os.path.basename(_backup(paths["video"])))
        r = video.compose_by_key(key, force=True)
        if not r.get("ok"):
            raise SystemExit("成片失败：%s %s" % (r.get("reason"), r.get("err") or ""))
        _settle(r["out"], paths["video"], backup, "成片", log)
        done.append("video")

    if "cover" in steps:
        log("--- cover ---")
        for p in (paths["cover"], paths["cover34"], paths["card"]):
            if backup:
                _backup(p)
        ok, err = cover.frame(paths["video"], paths["cover"])
        if not ok:
            raise SystemExit("封面抽帧失败：%s" % err)
        cover.to_3x4(paths["cover"], paths["cover34"])
        log("    6.0s 封面 + 3:4 封面已生成")
        done.append("cover")

    if "pub" in steps:
        log("--- pub ---")
        # 正片 _8s.mp4 开头已内嵌 CARD_LEAD 秒完整封面帧（make_week_videos.gen_frames），
        # 视频号列表缩略图取首帧即为对比卡；旧的「3:4 → 白底卡片」实现首帧是空的，已废弃
        if backup:
            _backup(paths["pub"])
        os.makedirs(os.path.dirname(paths["pub"]), exist_ok=True)
        shutil.copyfile(paths["video"], paths["pub"])
        log("    发布版 = 正片（已内嵌 %.2fs 封面帧）" % C.CARD_LEAD)
        done.append("pub")

    problems = []
    if "check" in steps:
        log("--- check ---")
        for label, p in (("成图", paths["img"]), ("成片", paths["video"]),
                         ("发布版", paths["pub"]), ("6.0s封面", paths["cover"]),
                         ("3:4封面", paths["cover34"])):
            if not os.path.exists(p):
                problems.append("缺文件：%s %s" % (label, p))
        if os.path.exists(paths["video"]):
            info = _probe(paths["video"])
            if info.get("width") != "1080" or info.get("height") != "1920":
                problems.append("成片尺寸 %sx%s ≠ 1080x1920" % (info.get("width"), info.get("height")))
            # 片长按配音真实时长走（8.4~9.8 秒），不再固定 8 秒 / 240 帧；只卡 10 秒上限
            try:
                dur = float(info.get("duration", 0) or 0)
                if dur > 10.0:
                    problems.append("成片时长 %.2fs 超 10 秒上限" % dur)
                elif dur < 6.5:
                    problems.append("成片时长 %.2fs 过短，配音可能没念完" % dur)
                nb = float(info.get("nb_frames", 0) or 0)
                if nb and dur and abs(nb / dur - C.FPS) > 1.5:
                    problems.append("成片帧率 %.1f ≠ %d" % (nb / dur, C.FPS))
            except ValueError:
                pass
        try:
            from PIL import Image
            for label, p, want in (("6.0s封面", paths["cover"], (1080, 1920)),
                                   ("3:4封面", paths["cover34"], (1080, 1440))):
                if os.path.exists(p) and Image.open(p).size != want:
                    problems.append("%s 尺寸不是 %dx%d" % (label, want[0], want[1]))
        except ImportError:
            pass
        if problems:
            log("自检未通过：")
            for p in problems:
                log("  ✗ %s" % p)
            return {"ok": False, "key": key, "problems": problems, "paths": paths}
        log("  自检通过：1080x1920 / %ss（≤10s） / 封面两种尺寸齐全" % info.get("duration", "?"))
        done.append("check")

    log("=" * 64)
    log("完成：%s" % key)
    return {"ok": True, "key": key, "steps": done, "paths": paths, "problems": []}
