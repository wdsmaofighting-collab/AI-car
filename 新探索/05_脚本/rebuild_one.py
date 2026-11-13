# -*- coding: utf-8 -*-
r"""单条重做入口（唯一入口，不用再读各脚本源码）

用法：
  python rebuild_one.py --list                       # 列出本周台账里所有可选 key
  python rebuild_one.py --key 2026-11-15_0700        # 重做这一条全套（图→成片→封面→发布版→自检）
  python rebuild_one.py --date 2026-11-15 --time 07:00
  python rebuild_one.py --key 2026-11-15_0700 --what img,cover
  python rebuild_one.py --key 2026-11-15_0700 --no-backup    # 不做旧物料备份（默认备份）
  python rebuild_one.py --key 2026-11-15_0700 --dry          # 只打印计划

设计原则（铁律 47）：
- 台账的「成图」「视频文件名」两列是文件名唯一真源，脚本产出名与它不一致时以台账为准改名
- 任何一步失败立即停止，不留下半套物料
- 旧物料先移入 04_成片\_重做备份_<周>，可回溯
"""
import argparse
import csv
import os
import shutil
import subprocess
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import week_config as C  # noqa: E402

PY = sys.executable
STEPS = ["img", "video", "cover", "pub", "check"]


def load_rows():
    if not os.path.exists(C.SCHED):
        raise SystemExit("台账不存在：%s" % C.SCHED)
    with open(C.SCHED, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def key_of(rec):
    return "%s_%s" % (rec["日期"], (rec["时点"] or "").replace(":", ""))


def find(rows, key=None, date=None, tm=None):
    for r in rows:
        if key and key_of(r) == key:
            return r
        if date and tm and r["日期"] == date and r["时点"] == tm:
            return r
    return None


def backup(path, tag=""):
    """把旧文件移入备份目录，返回新路径。不存在则返回 None。"""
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


def settle(produced, target, do_backup=True, label=""):
    """把脚本产出的文件对齐到台账记录的文件名（唯一真源）。"""
    if not produced or not os.path.exists(produced):
        return None
    if os.path.abspath(produced) == os.path.abspath(target):
        return target
    if os.path.exists(target) and do_backup:
        b = backup(target, "旧_")
        print("    备份 %s → %s" % (os.path.basename(target), b))
    os.makedirs(os.path.dirname(target), exist_ok=True)
    os.replace(produced, target)
    print("    对齐台账名：%s%s" % (os.path.basename(target), (" (%s)" % label) if label else ""))
    return target


# ---------------- 各步骤 ----------------

def step_img(rec, do_backup):
    import gen_schedule_images as G
    mode = (rec.get("对比方式") or "").strip().upper()
    if mode == "D":
        res = G.draw_D(rec)
    elif mode == "E":
        res = G.draw_E(rec)
    elif mode in ("A", "C", "G"):
        res = G.draw_pair(rec, mode)
    else:
        raise SystemExit("不支持的对比方式：%s" % mode)
    produced = res[0] if isinstance(res, (tuple, list)) else res
    target = os.path.join(C.IMGDIR, rec["成图"])
    return settle(produced, target, do_backup, "图")


def step_video(rows, rec, do_backup):
    idx = rows.index(rec)
    target = os.path.join(C.OUTDIR, rec["视频文件名"])
    if os.path.exists(target) and do_backup:
        b = backup(target, "旧_")
        print("    备份旧成片 → %s" % b)
    elif os.path.exists(target):
        raise SystemExit("成片已存在且未允许备份，终止（避免 script 的『存在即跳过』静默不做事）：%s" % target)

    cmd = [PY, os.path.join(C.BASE, "05_脚本", "make_week_videos.py"),
           "--start=%d" % idx, "--limit=1"]
    print("    $ %s" % " ".join(cmd[-2:]))
    p = subprocess.run(cmd, cwd=os.path.join(C.BASE, "05_脚本"))
    if p.returncode != 0:
        raise SystemExit("成片生成失败 exit=%d" % p.returncode)

    base = "%s_%s" % (rec["日期"], (rec["时点"] or "").replace(":", ""))
    theme = (rec.get("短标题") or rec.get("标题") or "").replace(" ", "")
    produced = os.path.join(C.OUTDIR, "%s_%s_8s.mp4" % (base, theme))
    return settle(produced, target, do_backup, "成片")


def step_cover(rec):
    target = os.path.join(C.OUTDIR, rec["视频文件名"])
    prefix = os.path.splitext(os.path.basename(target))[0]
    prefix = prefix[:-3] if prefix.endswith("_8s") else prefix
    cmd = [PY, os.path.join(C.BASE, "05_脚本", "make_covers.py"),
           "--time=%.1f" % C.COVER_AT, "--only", prefix, "--also-3x4"]
    print("    $ --time=%.1f --only %s --also-3x4" % (C.COVER_AT, prefix))
    p = subprocess.run(cmd, cwd=os.path.join(C.BASE, "05_脚本"))
    if p.returncode != 0:
        raise SystemExit("封面生成失败 exit=%d" % p.returncode)
    return prefix


def step_pub(prefix):
    cmd = [PY, os.path.join(C.BASE, "05_脚本", "make_video_cover.py"), "--only", prefix, "--skip-dates="]
    print("    $ --only %s" % prefix)
    p = subprocess.run(cmd, cwd=os.path.join(C.BASE, "05_脚本"))
    if p.returncode != 0:
        raise SystemExit("发布版生成失败 exit=%d" % p.returncode)


def probe(path):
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


def step_check(rec, prefix):
    from PIL import Image
    problems = []
    vid = os.path.join(C.OUTDIR, rec["视频文件名"])
    pub = os.path.join(C.PUBDIR, rec["视频文件名"])
    cov = os.path.join(C.COVDIR, prefix + "_封面.png")
    c34 = os.path.join(C.COVDIR, prefix + "_封面3x4.png")
    for label, p in (("成片", vid), ("发布版", pub), ("6.0s封面", cov), ("3:4封面", c34)):
        if not os.path.exists(p):
            problems.append("缺文件：%s %s" % (label, p))

    if os.path.exists(vid):
        info = probe(vid)
        if info.get("width") != "1080" or info.get("height") != "1920":
            problems.append("成片尺寸 %sx%s ≠ 1080x1920" % (info.get("width"), info.get("height")))
        if info.get("nb_frames") != str(C.NFRAME):
            problems.append("成片帧数 %s ≠ %d" % (info.get("nb_frames"), C.NFRAME))
        try:
            if abs(float(info.get("duration", 0)) - C.TOTAL) > 0.05:
                problems.append("成片时长 %s ≠ %.1f" % (info.get("duration"), C.TOTAL))
        except ValueError:
            pass
    for label, p, want in (("6.0s封面", cov, (1080, 1920)), ("3:4封面", c34, (1080, 1440))):
        if os.path.exists(p):
            w, h = Image.open(p).size
            if (w, h) != want:
                problems.append("%s 尺寸 %dx%d ≠ %dx%d" % (label, w, h, want[0], want[1]))
    return problems


# ---------------- 主流程 ----------------

def main():
    ap = argparse.ArgumentParser(description="单条重做：按台账 key 一键出全套")
    ap.add_argument("--list", action="store_true", help="列出本周所有可选 key")
    ap.add_argument("--key", default="", help="形如 2026-11-15_0700")
    ap.add_argument("--date", default="")
    ap.add_argument("--time", default="")
    ap.add_argument("--what", default=",".join(STEPS), help="逗号分隔：img,video,cover,pub,check")
    ap.add_argument("--no-backup", action="store_true", help="不备份旧物料（默认备份）")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()

    rows = load_rows()
    if a.list:
        print("本周可选 key（台账 %d 条）：" % len(rows))
        for r in rows:
            print("  %-18s %s  %s" % (key_of(r), r.get("对比方式"), r.get("短标题")))
        return

    if not a.key and not (a.date and a.time):
        raise SystemExit("需给 --key 或 --date + --time；--list 可查看")

    rec = find(rows, a.key, a.date, a.time)
    if not rec:
        raise SystemExit("台账里找不到该条：%s" % (a.key or (a.date + " " + a.time)))

    steps = [s.strip().lower() for s in a.what.split(",") if s.strip()]
    bad = [s for s in steps if s not in STEPS]
    if bad:
        raise SystemExit("不支持的步骤：%s（可选 %s）" % (",".join(bad), ",".join(STEPS)))

    do_backup = not a.no_backup
    print("=" * 64)
    print("重做：%s | 方式%s | %s vs %s" % (key_of(rec), rec.get("对比方式"), rec.get("车A"), rec.get("车B")))
    print("成图：%s" % rec.get("成图"))
    print("成片：%s" % rec.get("视频文件名"))
    print("步骤：%s | 备份旧物料：%s" % ("→".join(steps), "是" if do_backup else "否"))

    if a.dry:
        print("[dry] 不执行")
        return

    C.ensure_dirs()
    prefix = None
    for s in steps:
        print("--- %s ---" % s)
        if s == "img":
            step_img(rec, do_backup)
        elif s == "video":
            step_video(rows, rec, do_backup)
        elif s == "cover":
            prefix = prefix or (os.path.splitext(rec["视频文件名"])[0].replace("_8s", ""))
            step_cover(rec)
        elif s == "pub":
            prefix = prefix or (os.path.splitext(rec["视频文件名"])[0].replace("_8s", ""))
            step_pub(prefix)
        elif s == "check":
            prefix = prefix or (os.path.splitext(rec["视频文件名"])[0].replace("_8s", ""))
            problems = step_check(rec, prefix)
            if problems:
                print("自检未通过：")
                for p in problems:
                    print("  ✗ %s" % p)
                raise SystemExit(2)
            print("  自检通过：1080x1920 / %d 帧 / %.0fs / 封面两种尺寸齐全" % (C.NFRAME, C.TOTAL))

    print("=" * 64)
    print("完成：%s" % key_of(rec))
    print("成片  %s" % os.path.join(C.OUTDIR, rec["视频文件名"]))
    print("发布版 %s" % os.path.join(C.PUBDIR, rec["视频文件名"]))


if __name__ == "__main__":
    main()
