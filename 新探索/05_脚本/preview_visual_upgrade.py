# -*- coding: utf-8 -*-
"""Generate an isolated visual-upgrade preview for one three-car comparison.

This script is opt-in: it never writes to the production image/video directories.
It reuses the project's own schedule, trim selection, vehicle master data and car photos.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import week_config as C  # noqa: E402
from api import image as image_api  # noqa: E402
import make_vs_modes as m  # noqa: E402
from forms.compare import render as compare  # noqa: E402
from PIL import Image, ImageDraw, ImageFont, ImageOps  # noqa: E402

W, H = 1080, 1920
INK = (18, 28, 43)
MUTED = (100, 116, 139)
PAPER = (246, 248, 251)
WHITE = (255, 255, 255)
RED = (190, 54, 48)
GOLD = (176, 130, 55)
LINE = (226, 232, 240)
NAVY = (13, 31, 55)
BLUE = (47, 103, 145)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def font(size, bold=False):
    windir = os.environ.get("WINDIR", r"C:\Windows")
    candidates = [
        os.path.join(windir, "Fonts", "msyhbd.ttc" if bold else "msyh.ttc"),
        os.path.join(windir, "Fonts", "simhei.ttf"),
        os.path.join(windir, "Fonts", "simsun.ttc"),
    ]
    for p in candidates:
        if os.path.isfile(p):
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                pass
    return ImageFont.load_default()


def centered(draw, xy, text, fnt, fill, anchor="mm"):
    draw.text(xy, str(text), font=fnt, fill=fill, anchor=anchor)


def fit_font(draw, text, max_width, size, bold=False, minimum=14):
    for s in range(size, minimum - 1, -1):
        f = font(s, bold)
        box = draw.textbbox((0, 0), str(text), font=f)
        if box[2] - box[0] <= max_width:
            return f
    return font(minimum, bold)


def rounded(draw, box, radius, fill, outline=None, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def value_text(value):
    return str(value).strip() if value is not None else ""


def find_source_video(rec, explicit):
    if explicit:
        p = os.path.abspath(explicit)
        if not os.path.isfile(p):
            raise FileNotFoundError("指定的原视频不存在：" + p)
        return p
    name = value_text(rec.get("视频文件名"))
    if not name:
        return None
    root = os.path.join(C.BASE, "04_成片")
    if not os.path.isdir(root):
        return None
    for current, dirs, files in os.walk(root):
        # Never search inside the preview output tree.
        dirs[:] = [d for d in dirs if d != "视觉改版预览"]
        if name in files:
            return os.path.join(current, name)
    return None


def draw_preview(rec, idx, out_png):
    # Redirect the legacy module's machine-specific defaults to this checkout.
    m.BASE = C.BASE
    m.MASTER = os.path.join(C.BASE, "02_参数库", "车型配置总表.csv")
    m.IMGS = os.path.join(C.BASE, "01_素材库", "车图")
    m.OUT = os.path.join(C.BASE, "03_对比方案")
    m.load()

    cars = [rec.get("车A"), rec.get("车B"), rec.get("车C")]
    if not all(cars):
        raise ValueError("目标台账行不是完整的三车横评（车A/车B/车C 必须都有值）")
    trims, anchor = compare.trio_pick(cars)
    trio = [compare.item_of(car, trim) for car, trim in zip(cars, trims)]

    for item in trio:
        filename = value_text(item.get("file"))
        photo = os.path.join(m.IMGS, filename)
        if not filename or not os.path.isfile(photo):
            raise FileNotFoundError("缺少准确匹配的车型图片，拒绝使用其他车型兜底：" + photo)
        item["_photo"] = photo

    # Reuse the production comparison's own metric definitions and scoring rules.
    spec = compare.E_SPEC if idx % 2 == 0 else compare.E_SPEC_ALT
    rows = []
    energy_classes = [compare._ecat(t["raw"]) for t in trio]
    same_energy = len(set(energy_classes)) == 1
    for label, fn, score_fn, mode in spec:
        vals = [fn(t["raw"]) for t in trio]
        scores = [score_fn(t["raw"]) if score_fn else None for t in trio]
        if sum(1 for v in vals if value_text(v) not in ("", "-", "—", "暂无")) < 2:
            continue
        comparable = label not in ("动力", "续航/油耗") or same_energy
        best = None
        if comparable and mode and all(s is not None for s in scores):
            if len({round(float(s), 2) for s in scores}) > 1:
                best = max(scores) if mode == "max" else min(scores)
        winners = [best is not None and s is not None and abs(float(s) - float(best)) < 1e-8
                   and value_text(v) not in ("", "-", "—", "暂无")
                   for v, s in zip(vals, scores)]
        rows.append((label, vals, winners))
    rows = rows[:5]

    im = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(im)

    # Header: a clear title hierarchy with fewer competing labels.
    d.rectangle((0, 0, W, 300), fill=NAVY)
    d.rectangle((0, 286, W, 300), fill=GOLD)
    centered(d, (W // 2, 62), "AI 评车  /  三车横评", font(25, True), (192, 210, 229))
    title = value_text(rec.get("标题")) or "三台车，放在一起比"
    centered(d, (W // 2, 142), title, fit_font(d, title, 980, 54, True, 32), WHITE)
    prices = [m.num(t["raw"].get("price")) for t in trio]
    prices = [p for p in prices if p is not None]
    subtitle = ("%g万—%g万价位 · 同场对比" % (min(prices), max(prices))) if prices else "同价位车型 · 同场对比"
    centered(d, (W // 2, 220), subtitle, font(25), (190, 204, 220))

    # Hero cards: use exact local vehicle photos at a much larger visual scale.
    x_positions = [24, 369, 714]
    card_top, card_bottom = 340, 790
    for i, (item, x) in enumerate(zip(trio, x_positions)):
        rounded(d, (x, card_top, x + 342, card_bottom), 24, WHITE, LINE, 2)
        rounded(d, (x + 18, card_top + 18, x + 324, card_top + 270), 18, (241, 245, 249))
        photo = Image.open(item["_photo"]).convert("RGBA")
        photo.thumbnail((300, 245), getattr(Image, "Resampling", Image).LANCZOS)
        px = x + (342 - photo.width) // 2
        py = card_top + 28 + (235 - photo.height) // 2
        im.paste(photo, (px, py), photo)
        centered(d, (x + 171, card_top + 306), "%d号位" % (i + 1), font(18, True), BLUE)
        name = value_text(item["name"])
        centered(d, (x + 171, card_top + 345), name, fit_font(d, name, 310, 26, True, 17), INK)
        cfg = value_text(item.get("cfg"))
        energy = compare._es_short(item["raw"])
        cfg_line = (cfg + " · " if cfg else "") + energy
        centered(d, (x + 171, card_top + 380), cfg_line, fit_font(d, cfg_line, 310, 16, False, 12), MUTED)
        price = value_text(item.get("price")) or "价格待核"
        centered(d, (x + 171, card_top + 420), price, font(31, True), GOLD)

    # Comparison table: strong row spacing, large values, one restrained winner accent.
    centered(d, (W // 2, 850), "关键参数对照", font(36, True), INK)
    centered(d, (W // 2, 900),
             "同能源类别才比较动力与能耗；不同能源只并列展示",
             font(18), MUTED)
    table_left, table_right = 28, 1052
    row_top, row_h = 950, 104
    for ri, (label, vals, winners) in enumerate(rows):
        y = row_top + ri * row_h
        rounded(d, (table_left, y, table_right, y + row_h - 8), 16,
                WHITE if ri % 2 == 0 else (239, 243, 247), LINE, 1)
        d.text((52, y + 34), label, font=font(20, True), fill=MUTED, anchor="lm")
        for j, (val, win) in enumerate(zip(vals, winners)):
            cx = [475, 730, 970][j]
            shown = value_text(val) or "未公布"
            f = fit_font(d, shown, 225, 24, win, 15)
            centered(d, (cx, y + 43), shown, f, RED if win else INK)
            if win:
                rounded(d, (cx - 31, y + 72, cx + 31, y + 94), 9, (253, 235, 232))
                centered(d, (cx, y + 83), "领先", font(12, True), RED)

    # Bottom verdict / call-to-action area.
    footer_y = row_top + len(rows) * row_h + 12
    rounded(d, (28, footer_y, 1052, 1740), 24, NAVY)
    centered(d, (W // 2, footer_y + 62), "别只看品牌，先看真实配置", font(31, True), WHITE)
    verdict = value_text(rec.get("配音")) or "三台车摆在一起，你会选哪一台？"
    verdict = verdict.replace("\n", " ").strip()
    if len(verdict) > 48:
        verdict = verdict[:46] + "…"
    centered(d, (W // 2, footer_y + 126), verdict,
             fit_font(d, verdict, 930, 23, False, 17), (204, 216, 230))
    centered(d, (W // 2, footer_y + 205), "评论区打 1 / 2 / 3，说说你的选择",
             font(25, True), (245, 199, 111))
    centered(d, (W // 2, 1810), "数据与车型图片取自本地项目素材；具体配置以官方信息为准",
             font(15), MUTED)
    centered(d, (W - 80, 1868), "AI评车", font(20, True), (140, 153, 169))

    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    im.save(out_png, format="PNG", optimize=True)
    return {"cars": cars, "trims": [t["cfg"] for t in trio],
            "photos": [os.path.relpath(t["_photo"], C.BASE) for t in trio],
            "metric_rows": [r[0] for r in rows],
            "energy_classes": energy_classes, "same_energy": same_energy}


def _ease01(value):
    value = max(0.0, min(1.0, value))
    return 1.0 - (1.0 - value) ** 3


def _story_frame(base, frame_index, fps=30):
    """Build one staged-reveal frame from the real rendered comparison card.

    Timeline: headline (0.0-0.9s), three vehicle cards in sequence
    (0.9-3.0s), comparison rows (3.0-5.8s), verdict/CTA (5.8-7.0s),
    then a clean full-card hold. No synthetic vehicle imagery or altered copy.
    """
    w, h = base.size
    t = frame_index / float(fps)
    bg = base.getpixel((4, 4))
    mask = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(mask)

    # Headline block: reveal downward.
    p = _ease01(t / 0.9)
    md.rectangle((0, 0, w, int(300 * p)), fill=255)

    # Vehicle cards: reveal one at a time, left-to-right.
    card_start, card_end = 0.9, 3.0
    card_span = (card_end - card_start) / 3.0
    for i, (x0, x1) in enumerate(((20, 360), (365, 705), (710, 1060))):
        p = _ease01((t - (card_start + i * card_span)) / (card_span * 0.88))
        if p > 0:
            md.rectangle((x0, 320, int(x0 + (x1 - x0) * p), 805), fill=255)

    # Comparison table: wipe each row in sequence; preserve the actual values.
    table_start, table_end = 3.0, 5.8
    table_p = _ease01((t - table_start) / (table_end - table_start))
    table_bottom = int(1450 * table_p)
    if table_bottom > 805:
        md.rectangle((0, 805, w, table_bottom), fill=255)

    # Verdict and CTA enter last.
    footer_p = _ease01((t - 5.8) / 1.2)
    if footer_p > 0:
        md.rectangle((0, 1450, w, int(1450 + (h - 1450) * footer_p)), fill=255)

    frame = Image.new("RGB", (w, h), bg)
    frame.paste(base, (0, 0), mask)
    return frame


def render_video(still, source_video, out_mp4):
    ffmpeg = C.FF
    if not (os.path.isfile(ffmpeg) or shutil.which(ffmpeg)):
        ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("找不到 FFmpeg。请设置 FFMPEG 或把 ffmpeg 加入 PATH。")
    if not source_video:
        raise RuntimeError("未找到台账对应的原成片，无法复用原配音；请用 --source-video 指定。")
    ffprobe = C.FP if os.path.isfile(C.FP) else shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("找不到 FFprobe，无法验证输出视频规格。")

    duration, fps = 8.0, 30
    cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H),
           "-framerate", str(fps), "-i", "-", "-i", source_video,
           "-map", "0:v:0", "-map", "1:a:0", "-af", "apad",
           "-t", str(duration), "-r", str(fps),
           "-c:v", "libx264", "-preset", "medium", "-crf", "20",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
           "-movflags", "+faststart", out_mp4]
    os.makedirs(os.path.dirname(out_mp4), exist_ok=True)
    base = Image.open(still).convert("RGB")
    if base.size != (W, H):
        raise RuntimeError("静态成图尺寸异常：%s；要求 %sx%s" % (base.size, W, H))

    # Stream frames directly to FFmpeg; memory remains bounded to a few frames.
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                         stderr=subprocess.PIPE)
    try:
        for i in range(int(duration * fps)):
            p.stdin.write(_story_frame(base, i, fps).tobytes())
        p.stdin.close()
        stderr = p.stderr.read().decode("utf-8", "ignore")
        code = p.wait(timeout=240)
    except Exception:
        p.kill()
        raise
    if code:
        raise RuntimeError("FFmpeg 合成失败（%s）：%s" % (code, stderr[-1200:]))

    check = subprocess.run(
        [ffprobe, "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height,r_frame_rate,nb_frames",
         "-show_entries", "format=duration", "-of", "json", out_mp4],
        capture_output=True, text=True, timeout=30)
    if check.returncode:
        raise RuntimeError("FFprobe 无法验证输出 MP4：" + (check.stderr or "")[-800:])
    try:
        meta = json.loads(check.stdout)
        stream = meta["streams"][0]
        actual_duration = float(meta["format"]["duration"])
        num, den = stream["r_frame_rate"].split("/")
        actual_fps = float(num) / float(den)
    except (KeyError, IndexError, ValueError, ZeroDivisionError) as exc:
        raise RuntimeError("输出 MP4 的探测信息不完整：" + str(exc))
    if (stream.get("width") != W or stream.get("height") != H
            or abs(actual_fps - fps) > 0.01 or abs(actual_duration - duration) > 0.15):
        raise RuntimeError(
            "输出 MP4 未达到验收规格：%sx%s, %.3ffps, %.3fs；要求 1080x1920、30fps、%.1fs"
            % (stream.get("width"), stream.get("height"), actual_fps, actual_duration, duration))
    return {"command": cmd, "duration_seconds": actual_duration,
            "width": stream["width"], "height": stream["height"], "fps": actual_fps,
            "frames": int(stream.get("nb_frames") or duration * fps),
            "audio_padding": "apad：原配音播放完毕后补静音至8秒",
            "visual_timeline": [
                {"start": 0.0, "end": 0.9, "action": "标题区向下揭示"},
                {"start": 0.9, "end": 3.0, "action": "三辆车卡片依次从左至右出现"},
                {"start": 3.0, "end": 5.8, "action": "参数对照区逐步揭示"},
                {"start": 5.8, "end": 7.0, "action": "结论与评论CTA揭示"},
                {"start": 7.0, "end": 8.0, "action": "完整画面停留"}
            ]}

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--key", default="2026-12-19_1900", help="台账 key，默认 2026-12-19_1900")
    ap.add_argument("--sched", default=None, help="可选：指定台账 CSV 绝对/相对路径")
    ap.add_argument("--outdir", default=None, help="可选：独立预览输出目录")
    ap.add_argument("--source-video", default=None, help="可选：指定原成片，用于保留原配音")
    ap.add_argument("--skip-video", action="store_true", help="只生成 PNG")
    args = ap.parse_args()

    rows = image_api.load_rows(args.sched)
    found = [(i, r) for i, r in enumerate(rows) if image_api.key_of(r) == args.key]
    if len(found) != 1:
        raise SystemExit("目标 key 必须在台账中唯一命中；%s 命中 %d 条。当前台账：%s" %
                         (args.key, len(found), args.sched or C.SCHED))
    idx, rec = found[0]
    outdir = args.outdir or os.path.join(C.BASE, "04_成片", "视觉改版预览", args.key)
    outdir = os.path.abspath(outdir)
    os.makedirs(outdir, exist_ok=True)
    png = os.path.join(outdir, "visual_upgrade.png")
    mp4 = os.path.join(outdir, "visual_upgrade.mp4")
    if os.path.exists(png) or os.path.exists(mp4):
        raise SystemExit("预览输出已存在，为防止覆盖请换 --outdir：" + outdir)

    details = draw_preview(rec, idx, png)
    source_video = find_source_video(rec, args.source_video)
    video_command = None
    video_error = None
    if not args.skip_video:
        try:
            video_command = render_video(png, source_video, mp4)
        except Exception as exc:
            video_error = "%s: %s" % (type(exc).__name__, exc)

    report = {
        "key": args.key,
        "generated_at": datetime.now().astimezone().isoformat(),
        "repository_base": C.BASE,
        "schedule": os.path.abspath(args.sched or C.SCHED),
        "source_video": source_video,
        "record": {k: rec.get(k) for k in ("日期", "时点", "标题", "车A", "车B", "车C", "视频文件名")},
        "render": details,
        "outputs": {"png": png, "png_sha256": sha256(png),
                    "mp4": mp4 if os.path.isfile(mp4) else None,
                    "mp4_sha256": sha256(mp4) if os.path.isfile(mp4) else None},
        "video_result": video_command,
        "video_error": video_error,
        "python": sys.version,
        "ffmpeg": shutil.which("ffmpeg") or C.FF,
    }
    report_path = os.path.join(outdir, "preview_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if video_error:
        raise SystemExit(3)


if __name__ == "__main__":
    main()
