# -*- coding: utf-8 -*-
r"""上传前置闸门（preflight）：把「发布之后才发现的坑」挪到发布之前。

用法：
  python preflight.py                              # 自动找台账与成片目录
  python preflight.py --sched 02_参数库\排期台账_下周.csv --outdir 04_成片\下周_2026-11-16至11-22
  python preflight.py --key 2026-11-16_0700        # 只查一条
  python preflight.py --no-frame                   # 跳过 ffmpeg 抽帧（文案/数据/文件仍查）
  python preflight.py --quiet                      # 只打红项与汇总

检查项（每条 14 项）：
   1 成片存在、命名合规、以 _8s.mp4 结尾
   2 帧数 = 240（8s×30fps）
   3 时长 = 8.0±0.1s；分辨率 1080×1920
   4 有音频流（配音/BGM 没丢，否则是哑片）
   5 首帧有内容（全尺寸灰度 std≥8 且暗像素≥0.5%，铁律 55）
   6 封面 *_封面.png 存在、尺寸与成片一致，且与首帧画面一致（32×32 灰度平均差 > 10 判红）
   7 标题 ≤20 字无标点；短标题 6~16 无标点
   8 配音 ≤30 字无小数价格；描述话题 2~3
   9 时点 ∈ 07:00 / 11:00 / 19:00
  10 参与车型能耗字段齐全（铁律 52/58）：纯油要油耗、纯电要 CLTC 续航、插混要纯电续航+亏电油耗
  11 题材不在禁用清单（后备厢 / 后备箱 / 排行 / Top / 销量榜）
  12 同一天三条车型不重叠、标题不重复（按全量台账算，--key 单条也能查到自己撞不撞）
  13 成片文件名在台账内不重复
  14 台账里没有 None 车名（占位符如「15至20万 按后备厢」会被能耗检查拦下）

退出码：0 全绿；1 有红项；2 环境/参数问题（台账或成片目录不存在，此时不写 json）
产物：<outdir>\_preflight.json —— publish_lib.do_one() 读它，红条直接拒绝上传
注意：--key 单条只更新自己那一项、不覆盖全量；--no-frame 的结果会被闸门拒用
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
DESC_MIN, DESC_MAX = 2, 3
SLOTS = ("07:00", "11:00", "19:00")

# 首帧判据（全尺寸统计，缩图会把文字平均掉导致误判）：
#   纯色空白帧：std 0.0、暗像素 0%；完整对比卡：std 30~50、暗像素 2.6%~7.4%
FIRST_FRAME_STD_MIN = 8.0
DARK_RATIO_MIN = 0.005
# 封面与首帧平均绝对差上限（32×32 灰度，0~255）——同一画面应接近 0
COVER_DIFF_MAX = 10.0

# 铁律 56：比较后备箱这种题材不再做（比较时统一 lower，别重复写大小写变体）
BANNED = ("后备厢", "后备箱", "排行", "top5", "销量榜")

# 成片固定 1080×1920（9:16），封面同尺寸；3:4 版另存 _封面3x4.png 不进闸门
VIDEO_WH = (1080, 1920)

# ---- 新形态链路口径（2026-12-12 起，17 形态插件统一用 --new）----
# 专题/榜单形态按时长自适应 8~10 秒（内容长就延长），封面命名跟着「成图名」走，
# 视频文件名第三段允许中文。旧三形态（对比/单车/销量榜老线）仍按 8.0s 整卡口径，
# 走不带 --new 的默认分支，两套判据互不污染。
NEW_D_MIN, NEW_D_MAX = 7.5, 9.9      # 硬上限 9.8 + 容差
NEW_SHORT_MIN = 4                    # 「级别轿车」这类 4 字短标题属正常
PUB_TITLE_MIN = 6                    # 视频号发布标题（台账标题去「级别」前缀）下限：不足 6 字前端直接置灰
NEW_VO_MAX = 40                      # voice.py 的 _fit 上限就是 40 字
NEW_FPS_TOL = 2                      # 帧数与「时长×30」允许差 2 帧
# 视频号标题只接受：书名号、引号、冒号、加号、问号、百分号、摄氏度。
# 中文逗号/句号/顿号/分号/感叹号都会被判「包含特殊字符」并把发表按钮置灰（2026-12-12 实测）
BAD_CHARS_NEW = set('<>&"\'/\\|:*?#@，。、；！…')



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


def probe_video(path):
    """一次 ffprobe 拿帧数/时长/宽高/有无音频流。
    原来要两次调用（先 -count_frames 数帧、再单独查 duration），全量 21 条白等一轮进程。
    """
    try:
        r = subprocess.run(
            [C.FP, "-v", "error", "-count_frames",
             "-show_entries", "stream=codec_type,nb_read_frames,width,height:format=duration",
             "-of", "json", path],
            capture_output=True, text=True, timeout=60)
        d = json.loads(r.stdout or "{}")
        streams = d.get("streams") or []
        v = next((s for s in streams if s.get("codec_type") == "video"), {})
        return {"frames": int(v.get("nb_read_frames") or -1),
                "w": v.get("width"), "h": v.get("height"),
                "audio": any(s.get("codec_type") == "audio" for s in streams),
                "duration": float((d.get("format") or {}).get("duration") or -1)}
    except Exception:
        return {"frames": -1, "w": None, "h": None, "audio": False, "duration": -1.0}


def grab_first_frame(mp4, out_png):
    cmd = [C.FF, "-v", "error", "-i", mp4, "-vf", "select=eq(n\\,0)",
           "-frames:v", "1", "-y", out_png]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=90)
        return (r.returncode == 0 and os.path.exists(out_png)
                and os.path.getsize(out_png) > 0)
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


def image_size(png):
    try:
        from PIL import Image
        return Image.open(png).size
    except Exception:
        return (-1, -1)


def bad_chars_new(s):
    """新口径：只拦会破坏标题 / 文件名的半角符号，中文标点放行。"""
    return [c for c in s if c in BAD_CHARS_NEW]


def cover_path(outdir, rec, vname):
    """封面定位：先按视频名找 _封面\，再按成图名找 _cover\ / _封面\。

    新形态链路的封面是「<成图>_封面.png」，与视频名不同名（2026-12-12 实测），
    只按视频名找会全数误报「封面缺失」。
    """
    stem = vname.replace("_8s.mp4", "")
    img = (rec.get("成图") or "").strip()
    img_stem = os.path.splitext(img)[0] if img else ""
    cands = []
    if stem:
        cands += [os.path.join(outdir, "_封面", stem + "_封面.png"),
                  os.path.join(outdir, "_cover", stem + "_封面.png")]
    if img_stem:
        cands += [os.path.join(outdir, "_cover", img_stem + "_封面.png"),
                  os.path.join(outdir, "_封面", img_stem + "_封面.png")]
    for p in cands:
        if os.path.exists(p):
            return p
    return cands[0] if cands else os.path.join(outdir, "_封面", "missing.png")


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


def check_one(rec, outdir, prof, do_frame=True, new=False):
    key = "%s_%s" % (rec["日期"], rec["时点"].replace(":", ""))
    fails, metrics = [], {}
    title = (rec.get("标题") or "").strip()
    short = (rec.get("短标题") or "").strip()
    vo = (rec.get("配音") or "").strip()
    desc = (rec.get("描述") or "").strip()
    tm = (rec.get("时点") or "").strip()
    vname = (rec.get("视频文件名") or "").strip()
    s_min = NEW_SHORT_MIN if new else SHORT_MIN
    vo_max = NEW_VO_MAX if new else VO_MAX

    # 8 时点
    if tm not in SLOTS:
        fails.append("时点不合规：%s" % tm)
    # 6 文案
    if len(title) > TITLE_MAX:
        fails.append("标题 %d 字超 %d" % (len(title), TITLE_MAX))
    bad = bad_chars_new(title) if new else allowed_chars(title)
    if bad:
        fails.append("标题含禁用符号：%s" % "".join(bad))
    if not (s_min <= len(short) <= SHORT_MAX):
        fails.append("短标题 %d 字，超 %d~%d" % (len(short), s_min, SHORT_MAX))
    # 发布标题（台账「标题」去掉「级别·」前缀）不足 6 字，视频号前端会置灰发表按钮
    # 并只给一行红字「标题至少6个字」，不弹任何提示（2026-12-12 实测卡了两小时）
    if new:
        pub_title = title.replace("级别·", "").replace("级别", "").strip()
        if len(pub_title) < PUB_TITLE_MIN:
            fails.append("发布标题 %d 字（%s），视频号要求 ≥%d" % (len(pub_title), pub_title, PUB_TITLE_MIN))
    bad = bad_chars_new(short) if new else allowed_chars(short)
    if bad:
        fails.append("短标题含禁用符号：%s" % "".join(bad))
    if len(vo) > vo_max:
        fails.append("配音 %d 字超 %d" % (len(vo), vo_max))
    # 报价只允许一位小数（9.7万 可以，9.7299万 念出来像机器人）
    if (re.search(r"\d+\.\d{2,}\s*万", vo) if new else re.search(r"\d+\.\d+\s*万", vo)):
        fails.append("配音含多位小数价格")

    ntag = len([t for t in desc.split("#")[1:] if t.strip()])
    if not (DESC_MIN <= ntag <= DESC_MAX):
        fails.append("描述话题 %d 个，要求 %d~%d" % (ntag, DESC_MIN, DESC_MAX))
    # 10 禁用题材（命中就不再做能耗检查：题材本身已否，再报两条缺车系只是噪音）
    # 铁律 56 边界：rank 榜单形态标题/短标题/文件名里的「销量榜」属放行词，其余禁用词仍全拦
    form = (rec.get("形态") or "compare").strip().lower()
    # 新口径下「销量榜」已是正式形态（铁律 70），品牌/细分/出口等榜单标题也会带它，
    # 一律放行；后备厢/后备箱/排行/top5 仍全拦。
    banned_allow = {"销量榜"} if (form == "rank" or new) else set()
    banned_hit = False
    for word in BANNED:
        if word in banned_allow:
            continue
        if word.lower() in (title + short + vname).lower():
            fails.append("题材禁用词：%s（铁律 56）" % word)
            banned_hit = True
            break
    # 9 能耗
    if not banned_hit:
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
        # 新口径：第三段允许中文（「级别MPV」「吉利缤越速览」），只拦路径非法字符
        pat = (r'^\d{4}-\d{2}-\d{2}_\d{4}_[^\\/:*?"<>|]+_8s\.mp4$' if new
               else r"^\d{4}-\d{2}-\d{2}_\d{4}_[A-Z]+_")
        if not re.match(pat, vname):
            fails.append("成片命名不合规：%s" % vname)
        if not vname.endswith("_8s.mp4"):
            fails.append("成片名未以 _8s.mp4 结尾")
        vpath = os.path.join(outdir, vname)
        cpath = (cover_path(outdir, rec, vname) if new
                 else os.path.join(outdir, "_封面", vname.replace("_8s.mp4", "_封面.png")))
        if not os.path.exists(vpath):
            fails.append("成片缺失")
        else:
            metrics["bytes"] = os.path.getsize(vpath)
            if do_frame:
                # 2 帧数 / 3 时长 / 分辨率
                info = probe_video(vpath)
                n, d = info["frames"], info["duration"]
                if new:
                    # 专题形态时长自适应 8~10 秒；只验「时长落在窗口内 + 帧率确实是 30fps」
                    metrics["frames"] = n
                    if d <= 0 or not (NEW_D_MIN - 0.05 <= d <= NEW_D_MAX + 0.05):
                        fails.append("时长 %.2fs，应在 %.1f~%.1fs" % (d, NEW_D_MIN, NEW_D_MAX))
                    else:
                        want = int(round(d * C.FPS))
                        if n > 0 and abs(n - want) > NEW_FPS_TOL:
                            fails.append("帧数 %d 与时长 %.2fs 不符（30fps 应约 %d 帧）"
                                         % (n, d, want))
                        metrics["duration"] = round(d, 3)
                else:
                    if n != C.NFRAME:
                        fails.append("帧数 %d，应为 %d" % (n, C.NFRAME))
                    metrics["duration"] = round(d, 3)
                    if not (abs(d - C.TOTAL) <= 0.1):
                        fails.append("时长 %.2fs，应为 %.1fs" % (d, C.TOTAL))
                vw, vh = info["w"], info["h"]
                metrics["size"] = "%dx%d" % (vw or 0, vh or 0)
                if vw and vh and (vw, vh) != VIDEO_WH:
                    fails.append("分辨率 %dx%d，应为 %dx%d"
                                 % (vw, vh, VIDEO_WH[0], VIDEO_WH[1]))
                if not info.get("audio"):
                    fails.append("没有音频流：配音/BGM 丢了，发出去是哑片")
                metrics["audio"] = bool(info.get("audio"))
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
                        cw, ch = image_size(cpath)
                        if vw and vh and (cw, ch) != (vw, vh):
                            fails.append("封面 %dx%d 与成片 %dx%d 尺寸不一致"
                                         % (cw, ch, vw, vh))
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
    """11 同日不撞车 / 12 文件名不重复。

    冲突在全量台账上算、再回填给 results —— 这样 --key 单条检查也能查出
    「自己这条是不是跟当天另一条撞车」，旧写法只拿筛选后的 1 行比对等于没查。
    """
    conflicts = collections.defaultdict(list)

    def keyof(r):
        return "%s_%s" % ((r.get("日期") or "").strip(),
                          (r.get("时点") or "").replace(":", ""))

    by_day = collections.defaultdict(list)
    for r in rows:
        by_day[(r.get("日期") or "").strip()].append(r)
    for day, items in by_day.items():
        cars, titles = collections.defaultdict(list), collections.defaultdict(list)
        for r in items:
            for c in (r.get("车A"), r.get("车B"), r.get("车C")):
                c = (c or "").strip()
                if c:
                    cars[c].append(keyof(r))
            t = (r.get("标题") or "").strip()
            if t:
                titles[t].append(keyof(r))
        for c, ks in cars.items():
            if len(ks) > 1:
                for k in ks:
                    conflicts[k].append("同一天与另一条用了同一台车：%s" % c)
        for t, ks in titles.items():
            if len(ks) > 1:
                for k in ks:
                    conflicts[k].append("同一天标题重复：%s" % t)

    vnames = collections.defaultdict(list)
    for r in rows:
        v = (r.get("视频文件名") or "").strip()
        if v:
            vnames[v].append(keyof(r))
    for v, ks in vnames.items():
        if len(ks) > 1:
            for k in ks:
                conflicts[k].append("成片文件名重复：%s" % v)

    for k, msgs in conflicts.items():
        if k in results:
            results[k]["fails"].extend(msgs)
            results[k]["ok"] = False


def pick_outdir(explicit, sched):
    """按台账文件名推期次：排期台账_下周.csv -> 04_成片\下周_<NEXT_WEEK>。
    推不出来就报错，不许回退到别的期次目录（否则会拿错目录的文件冒充本期）。
    """
    if explicit:
        return explicit if os.path.isabs(explicit) else os.path.join(BASE, explicit)
    name = os.path.basename(sched)
    m = re.match(r"排期台账_(本周|下周)\.csv", name)
    period = m.group(1) if m else C.PERIOD
    week = C.NEXT_WEEK if period == "下周" else C.WEEK
    return os.path.join(BASE, "04_成片", "%s_%s" % (period, week))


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
    ap.add_argument("--new", action="store_true",
                    help="新形态链路口径：时长 7.5~9.9s、帧数按时长推、命名允许中文、封面认成图名")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--report", default=None,
                    help="预检报告写入路径；默认 <outdir>/_preflight.json。"
                         "工作流调用时必须指向仓库外的任务运行时目录，避免覆盖受跟踪文件")
    a = ap.parse_args()

    sched = pick_sched(a.sched)
    outdir = pick_outdir(a.outdir, sched)
    if not os.path.exists(sched):
        print("台账不存在：%s" % sched)
        return 1
    if not os.path.isdir(outdir):
        print("成片目录不存在：%s" % outdir)
        root = os.path.join(BASE, "04_成片")
        if os.path.isdir(root):
            print("现有期次目录：" + "、".join(
                d for d in sorted(os.listdir(root)) if os.path.isdir(os.path.join(root, d))))
        print("用 --outdir 指定；脚本不自己新建目录（防止往错期次写 json 误判）")
        return 2
    rows = list(csv.DictReader(open(sched, encoding="utf-8-sig")))
    all_rows = rows
    if a.key:
        rows = [r for r in rows if "%s_%s" % (r["日期"], r["时点"].replace(":", "")) == a.key]
        if not rows:
            print("台账里没有 %s" % a.key)
            return 1

    prof = car_profiles()
    results = collections.OrderedDict()
    for r in rows:
        key, res = check_one(r, outdir, prof, do_frame=not a.no_frame, new=a.new)
        results[key] = res
    dedupe_checks(all_rows, results)

    red = [k for k, v in results.items() if not v["ok"]]
    print("预检 %d 条｜通过 %d｜红 %d｜成片目录 %s" % (len(results), len(results) - len(red), len(red), outdir))
    for k, v in results.items():
        if v["ok"] and a.quiet:
            continue
        m = v["metrics"]
        tail = ""
        if m:
            parts = []
            for f in ("frames", "duration", "size", "audio", "first_std", "dark_pct",
                      "cover_diff", "bytes"):
                if f in m:
                    parts.append("%s=%s" % (f, m[f]))
            tail = "  [" + " ".join(parts) + "]" if parts else ""
        print("  %s %s%s" % ("OK " if v["ok"] else "RED", k, tail))
        for f in v["fails"]:
            print("      ! " + f)

    payload = {"week": os.path.basename(outdir),
               "generated": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
               "sched": os.path.basename(sched),
               "mode": "new" if a.new else "legacy",
               "partial": bool(a.key),
               "frame_checked": not a.no_frame,
               "items": results}
    os.makedirs(outdir, exist_ok=True)
    jpath = os.path.abspath(a.report) if a.report else os.path.join(outdir, "_preflight.json")
    # --report 指向仓库外运行时目录时只写本次结果，不与旧报告合并；
    # 默认写 <outdir>/_preflight.json 时保留原单条合并语义。
    merge_single = bool(a.key) and not a.report
    # --key 单条检查只更新这一条，绝不能把整份闸门文件覆盖成 1 条
    # （那样其余条目全变成「不在预检清单」，批量发布会被整批拦掉）
    if merge_single:
        try:
            with open(jpath, encoding="utf-8") as f:
                old = json.load(f)
            merged = collections.OrderedDict(old.get("items") or {})
            merged.update(results)
            payload["items"] = merged
            payload["merged_from"] = old.get("generated")
        except Exception:
            pass
    parent = os.path.dirname(jpath)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(jpath, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
    print("写入 %s" % jpath)
    if a.no_frame:
        print("注意：本次跳过了抽帧（--no-frame），闸门里首帧相关项未验，别拿它当放行依据")
    if red:
        print("结论：%d 条红，先修再上传（改完重跑本脚本）" % len(red))
        print("  单条重做：python 05_脚本\\rebuild_one.py --key <上面某个 RED key>")
        print("  重做完要再跑一次全量：--key 只更新单条，不放行整批")
        return 1
    print("结论：全绿，可以进 publish_lib 上传")
    return 0


if __name__ == "__main__":
    sys.exit(main())
