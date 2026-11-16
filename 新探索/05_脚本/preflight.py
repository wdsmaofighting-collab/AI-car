# -*- coding: utf-8 -*-
r"""上传前置闸门（preflight）：把「发布之后才发现的坑」挪到发布之前。

用法：
  python preflight.py                              # 自动找台账与成片目录
  python preflight.py --sched 02_参数库\排期台账_下周.csv --outdir 04_成片\下周_2026-11-16至11-22
  python preflight.py --key 2026-11-16_0700        # 只查一条
  python preflight.py --no-frame                   # 跳过 ffmpeg 抽帧（文案/数据/文件仍查）
  python preflight.py --quiet                      # 只打红项与汇总

检查项（每条 12 项）：
   1 成片存在、命名合规、以 _8s.mp4 结尾
   2 帧数 = 240（8s×30fps）
   3 时长 = 8.0±0.1s
   4 首帧不是空白/纯色（灰度标准差 < 15 判红，铁律 55）
   5 封面 *_封面.png 存在，且与首帧画面一致（32×32 灰度平均差 > 10 判红）
   6 标题 ≤20 字无标点；短标题 6~16 无标点
   7 配音 ≤30 字无小数价格；描述话题 8~10
   8 时点 ∈ 07:00 / 11:00 / 19:00
   9 参与车型能耗字段齐全（铁律 52/58）：纯油要油耗、纯电要 CLTC 续航、插混要纯电续航+亏电油耗
  10 题材不在禁用清单（后备厢 / 后备箱 / 排行 / Top）
  11 同一天三条车型不重叠、标题不重复
  12 成片文件名在台账内不重复

退出码：0 全绿；1 有红项
产物：<outdir>\_preflight.json —— publish_lib.do_one() 读它，红条直接拒绝上传
"""
import argparse
import collections
import csv
import datetime
import json
import os
import re
import subprocess
import sys
import tempfile

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import week_config as C  # noqa: E402
from check_schedule import allowed_chars  # noqa: E402  文案字面校验与 check_schedule 同源

BASE = C.BASE
TITLE_MAX = 20
SHORT_MIN, SHORT_MAX = 6, 16
VO_MAX = 30
DESC_MIN, DESC_MAX = 8, 10
SLOTS = ("07:00", "11:00", "19:00")

# 首帧判据（全尺寸统计，缩图会把文字平均掉导致误判）：
#   纯色空白帧：std 0.0、暗像素 0%；完整对比卡：std 30~50、暗像素 2.6%~7.4%
FIRST_FRAME_STD_MIN = 8.0
DARK_RATIO_MIN = 0.005
# 封面与首帧平均绝对差上限（32×32 灰度，0~255）——同一画面应接近 0
COVER_DIFF_MAX = 10.0

# 铁律 56：比较后备箱这种题材不再做
BANNED = ("后备厢", "后备箱", "排行", "top5", "Top5", "销量榜")

# 铁律 52 能耗口径：哪类能源看哪几列
E_OIL = ("WLTC综合油耗(L/100km)", "NEDC综合油耗(L/100km)", "CLTC综合油耗(L/100km)")
E_EV = ("CLTC纯电续航里程(km)", "WLTC纯电续航里程(km)", "NEDC纯电续航里程(km)")
E_PHV_LOSS = ("最低荷电状态油耗(L/100km)", "最低荷电状态油耗(L/100km)WLTC",
              "最低荷电状态油耗(L/100km)CLTC", "最低荷电状态油耗(L/100km)NEDC")


def eclass(raw):
    """能源类型 -> 纯电 / 插混 / 油混 / 纯油"""
    e = (raw or "").strip()
    if not e:
        return ""
    if "纯电" in e:
        return "纯电"
    if "插电" in e or "增程" in e:
        return "插混"
    if "油电" in e or "轻混" in e or "48V" in e:
        return "油混"
    if "汽油" in e or "柴油" in e or "CNG" in e:
        return "纯油"
    return ""


def _valid(v):
    v = (v or "").strip()
    return bool(v) and v != "-" and bool(re.search(r"\d", v))


def car_profiles():
    """车系 -> {能源大类集合, 各能耗列是否有效}"""
    prof = {}
    with open(C.MASTER, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            car = (r.get("car") or "").strip()
            if not car:
                continue
            d = prof.setdefault(car, {"cls": set(), "energy": {}})
            k = eclass(r.get("能源类型"))
            if k:
                d["cls"].add(k)
            for col in E_OIL + E_EV + E_PHV_LOSS:
                if _valid(r.get(col)):
                    d["energy"][col] = r.get(col).strip()
    return prof


def ffprobe(path, args):
    try:
        out = subprocess.run([C.FP, "-v", "error"] + args + [path],
                             capture_output=True, text=True, timeout=60)
        return out.stdout.strip()
    except Exception:
        return ""


def frame_count(path):
    raw = ffprobe(path, ["-select_streams", "v:0", "-count_frames",
                         "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0"])
    try:
        return int((raw or "").split(",")[0])
    except ValueError:
        return -1


def duration(path):
    raw = ffprobe(path, ["-show_entries", "format=duration", "-of", "csv=p=0"])
    try:
        return float(raw.split(",")[0])
    except ValueError:
        return -1.0


def grab_first_frame(mp4, out_png):
    cmd = [C.FF, "-v", "error", "-i", mp4, "-vf", "select=eq(n\\,0)",
           "-frames:v", "1", "-y", out_png]
    try:
        subprocess.run(cmd, capture_output=True, timeout=90)
        return os.path.exists(out_png) and os.path.getsize(out_png) > 0
    except Exception:
        return False


def _gray_small(png, size=32):
    from PIL import Image
    im = Image.open(png).convert("L")
    return im.resize((size, size))


def frame_stats(png):
    """全尺寸灰度统计：返回 (标准差, 暗像素占比)。空白帧 std≈0 且暗像素≈0"""
    try:
        from PIL import Image, ImageStat
        im = Image.open(png).convert("L")
        std = float(ImageStat.Stat(im).stddev[0])
        hist = im.histogram()
        total = float(sum(hist)) or 1.0
        return std, sum(hist[:150]) / total
    except Exception:
        return -1.0, -1.0


def cover_diff(first_png, cover_png):
    """封面与首帧的平均绝对差（0 最好）；尺寸不同先统一缩到 32×32"""
    try:
        a = _gray_small(first_png).tobytes()
        b = _gray_small(cover_png).tobytes()
        if len(a) != len(b):
            return -1.0
        return sum(abs(x - y) for x, y in zip(a, b)) / float(len(a))
    except Exception:
        return -1.0


def energy_check(car, prof):
    """按铁律 52 判断该车能耗字段是否够上卡面；返回 (说明, 缺项列表)"""
    d = prof.get(car)
    if not d:
        return "总表无此车系", ["总表缺车系"]
    classes = d["cls"]
    if not classes:
        return "能源类型未标注", ["能源类型为空"]
    ok_cls, missing_all = None, []
    for cls in ("纯电", "插混", "纯油", "油混"):
        if cls not in classes:
            continue
        if cls == "纯油":
            miss = [] if any(_valid(d["energy"].get(c)) for c in E_OIL) else ["油耗(WLTC/NEDC)"]
        elif cls == "纯电":
            miss = [] if any(_valid(d["energy"].get(c)) for c in E_EV) else ["CLTC续航"]
        elif cls == "插混":
            miss = []
            if not any(_valid(d["energy"].get(c)) for c in E_EV):
                miss.append("纯电续航")
            if not any(_valid(d["energy"].get(c)) for c in E_PHV_LOSS):
                miss.append("亏电油耗")
        else:
            miss = []
        if not miss:
            ok_cls = cls
            break
        missing_all.append("%s 缺 %s" % (cls, "/".join(miss)))
    if ok_cls:
        return "%s 能耗齐全" % ok_cls, []
    return "能耗不全", missing_all


def check_one(rec, outdir, prof, do_frame=True):
    key = "%s_%s" % (rec["日期"], rec["时点"].replace(":", ""))
    fails, metrics = [], {}
    title = (rec.get("标题") or "").strip()
    short = (rec.get("短标题") or "").strip()
    vo = (rec.get("配音") or "").strip()
    desc = (rec.get("描述") or "").strip()
    tm = (rec.get("时点") or "").strip()
    vname = (rec.get("视频文件名") or "").strip()

    # 8 时点
    if tm not in SLOTS:
        fails.append("时点不合规：%s" % tm)
    # 6 文案
    if len(title) > TITLE_MAX:
        fails.append("标题 %d 字超 %d" % (len(title), TITLE_MAX))
    bad = allowed_chars(title)
    if bad:
        fails.append("标题含标点：%s" % "".join(bad))
    if not (SHORT_MIN <= len(short) <= SHORT_MAX):
        fails.append("短标题 %d 字，超 %d~%d" % (len(short), SHORT_MIN, SHORT_MAX))
    bad = allowed_chars(short)
    if bad:
        fails.append("短标题含标点：%s" % "".join(bad))
    if len(vo) > VO_MAX:
        fails.append("配音 %d 字超 %d" % (len(vo), VO_MAX))
    if re.search(r"\d+\.\d+\s*万", vo):
        fails.append("配音含小数价格")
    ntag = len([t for t in desc.split("#")[1:] if t.strip()])
    if not (DESC_MIN <= ntag <= DESC_MAX):
        fails.append("描述话题 %d 个，要求 %d~%d" % (ntag, DESC_MIN, DESC_MAX))
    # 10 禁用题材
    for word in BANNED:
        if word.lower() in (title + short + vname).lower():
            fails.append("题材禁用词：%s（铁律 56）" % word)
            break
    # 9 能耗
    for k in ("车A", "车B", "车C"):
        car = (rec.get(k) or "").strip()
        if not car:
            continue
        note, miss = energy_check(car, prof)
        metrics["能耗_" + k] = note
        if miss:
            fails.append("%s(%s) 能耗不足：%s" % (k, car, "；".join(miss)))

    # 1 文件
    if not vname:
        fails.append("台账缺 视频文件名")
    else:
        if not re.match(r"^\d{4}-\d{2}-\d{2}_\d{4}_[A-Z]+_", vname):
            fails.append("成片命名不合规：%s" % vname)
        if not vname.endswith("_8s.mp4"):
            fails.append("成片名未以 _8s.mp4 结尾")
        vpath = os.path.join(outdir, vname)
        cpath = os.path.join(outdir, "_封面", vname.replace("_8s.mp4", "_封面.png"))
        if not os.path.exists(vpath):
            fails.append("成片缺失")
        else:
            metrics["bytes"] = os.path.getsize(vpath)
            if do_frame:
                # 2 帧数 / 3 时长
                n = frame_count(vpath)
                metrics["frames"] = n
                if n != C.NFRAME:
                    fails.append("帧数 %d，应为 %d" % (n, C.NFRAME))
                d = duration(vpath)
                metrics["duration"] = round(d, 3)
                if not (abs(d - C.TOTAL) <= 0.1):
                    fails.append("时长 %.2fs，应为 %.1fs" % (d, C.TOTAL))
                # 4 首帧
                tmpdir = tempfile.mkdtemp(prefix="pf_")
                first = os.path.join(tmpdir, "first.png")
                if not grab_first_frame(vpath, first):
                    fails.append("首帧抽取失败")
                else:
                    std, dark = frame_stats(first)
                    metrics["first_std"] = round(std, 1)
                    metrics["dark_pct"] = round(dark * 100, 2)
                    if std < 0:
                        fails.append("首帧无法统计（PIL 异常）")
                    elif (std < FIRST_FRAME_STD_MIN) or (dark < DARK_RATIO_MIN):
                        fails.append("首帧无内容（std=%.1f/暗%.2f%%），视频号会取它当缩略图"
                                     % (std, dark * 100))
                    # 5 封面一致性
                    if not os.path.exists(cpath):
                        fails.append("封面缺失：%s" % os.path.basename(cpath))
                    else:
                        diff = cover_diff(first, cpath)
                        metrics["cover_diff"] = round(diff, 1)
                        if diff < 0:
                            fails.append("封面与首帧无法比对")
                        elif diff > COVER_DIFF_MAX:
                            fails.append("封面与首帧不一致（差 %.1f > %.0f）" % (diff, COVER_DIFF_MAX))
                for f in os.listdir(tmpdir):
                    try:
                        os.remove(os.path.join(tmpdir, f))
                    except OSError:
                        pass
                os.rmdir(tmpdir)
        if not os.path.exists(cpath) and not do_frame:
            fails.append("封面缺失：%s" % os.path.basename(cpath))

    return key, {"ok": not fails, "fails": fails, "metrics": metrics}


def dedupe_checks(rows, results):
    """11 同日不撞车 / 12 文件名不重复"""
    by_day = collections.defaultdict(list)
    for r in rows:
        by_day[(r.get("日期") or "").strip()].append(r)
    for day, items in by_day.items():
        cars, titles = [], collections.Counter()
        for r in items:
            key = "%s_%s" % (r["日期"], r["时点"].replace(":", ""))
            cn = [c for c in (r.get("车A"), r.get("车B"), r.get("车C")) if (c or "").strip()]
            for c in cn:
                if c in cars:
                    results[key]["fails"].append("同一天与另一条用了同一台车：%s" % c)
                    results[key]["ok"] = False
                cars.append(c)
            titles[(r.get("标题") or "").strip()] += 1
        for t, n in titles.items():
            if n > 1 and t:
                for r in items:
                    if (r.get("标题") or "").strip() == t:
                        key = "%s_%s" % (r["日期"], r["时点"].replace(":", ""))
                        results[key]["fails"].append("同一天标题重复：%s" % t)
                        results[key]["ok"] = False
    seen = collections.Counter((r.get("视频文件名") or "").strip() for r in rows if (r.get("视频文件名") or "").strip())
    for vname, n in seen.items():
        if n > 1:
            for r in rows:
                if (r.get("视频文件名") or "").strip() == vname:
                    key = "%s_%s" % (r["日期"], r["时点"].replace(":", ""))
                    results[key]["fails"].append("成片文件名重复：%s" % vname)
                    results[key]["ok"] = False


def pick_outdir(explicit, sched):
    """按台账文件名推期次：排期台账_下周.csv -> 04_成片\下周_<NEXT_WEEK>"""
    if explicit:
        return explicit if os.path.isabs(explicit) else os.path.join(BASE, explicit)
    name = os.path.basename(sched)
    m = re.match(r"排期台账_(本周|下周)\.csv", name)
    period = m.group(1) if m else C.PERIOD
    week = C.NEXT_WEEK if period == "下周" else C.WEEK
    p = os.path.join(BASE, "04_成片", "%s_%s" % (period, week))
    if os.path.isdir(p):
        return p
    for cand in ("%s_%s" % (C.PERIOD, C.WEEK), "下周_" + C.NEXT_WEEK, "本周_" + C.WEEK):
        q = os.path.join(BASE, "04_成片", cand)
        if os.path.isdir(q):
            return q
    return p


def pick_sched(explicit):
    if explicit:
        return explicit if os.path.isabs(explicit) else os.path.join(BASE, explicit)
    nxt = os.path.join(BASE, "02_参数库", "排期台账_下周.csv")
    if os.path.exists(nxt):
        return nxt
    return C.SCHED


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sched", default=None)
    ap.add_argument("--outdir", default=None)
    ap.add_argument("--key", default=None, help="只查这一条，如 2026-11-16_0700")
    ap.add_argument("--no-frame", action="store_true", help="跳过 ffmpeg 抽帧")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()

    sched = pick_sched(a.sched)
    outdir = pick_outdir(a.outdir, sched)
    if not os.path.exists(sched):
        print("台账不存在：%s" % sched)
        return 1
    rows = list(csv.DictReader(open(sched, encoding="utf-8-sig")))
    if a.key:
        rows = [r for r in rows if "%s_%s" % (r["日期"], r["时点"].replace(":", "")) == a.key]
        if not rows:
            print("台账里没有 %s" % a.key)
            return 1

    prof = car_profiles()
    results = collections.OrderedDict()
    for r in rows:
        key, res = check_one(r, outdir, prof, do_frame=not a.no_frame)
        results[key] = res
    dedupe_checks(rows, results)

    red = [k for k, v in results.items() if not v["ok"]]
    print("预检 %d 条｜通过 %d｜红 %d｜成片目录 %s" % (len(results), len(results) - len(red), len(red), outdir))
    for k, v in results.items():
        if v["ok"] and a.quiet:
            continue
        m = v["metrics"]
        tail = ""
        if m:
            parts = []
            for f in ("frames", "duration", "first_std", "dark_pct", "cover_diff", "bytes"):
                if f in m:
                    parts.append("%s=%s" % (f, m[f]))
            tail = "  [" + " ".join(parts) + "]" if parts else ""
        print("  %s %s%s" % ("OK " if v["ok"] else "RED", k, tail))
        for f in v["fails"]:
            print("      ! " + f)

    payload = {"week": os.path.basename(outdir),
               "generated": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
               "sched": os.path.basename(sched),
               "items": results}
    os.makedirs(outdir, exist_ok=True)
    jpath = os.path.join(outdir, "_preflight.json")
    with open(jpath, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
    print("写入 %s" % jpath)
    if red:
        print("结论：%d 条红，先修再上传（改完重跑本脚本）" % len(red))
        return 1
    print("结论：全绿，可以进 publish_lib 上传")
    return 0


if __name__ == "__main__":
    sys.exit(main())
