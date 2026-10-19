# -*- coding: utf-8 -*-
"""榜单行弹入动画 Demo · 混合渲染（对齐 图片版式规范.md 视频号竖屏安全区）
1) Chromium 渲染底图(bg) + 全图(full)（深紫金 1080x1920，内容 280-1380 安全带）
2) PIL 逐帧合成：每行按 0.8s 间隔弹入（scale 0.65->1 + 上移 + 淡入，ease-out 0.45s）
3) ffmpeg 合成 9s@30fps mp4（可选叠加 BGM）
用法: python3 rank_anim_video.py [--json 路径] [--title 标题] [--subtitle 副标题] [--rows 8]
"""
import argparse, glob, json, os, subprocess, sys, urllib.request, hashlib

ROOT = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(ROOT, "anim_demo")
os.makedirs(WORK, exist_ok=True)
os.makedirs(os.path.join(WORK, "assets"), exist_ok=True)

UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/126.0 Safari/537.36",
      "Referer": "https://www.dongchedi.com/"}

# 安全区布局常量（与 rank_anim.html 模板一致）
Y0 = 570      # 第一行顶部
FLOOR = 1330  # 最后一行底部上限（数据来源 1340）

def layout_for(n):
    """行高自适应：行多压缩表格。行高=步长（无缝拼接，行间用1px分隔线，杜绝黑缝）。"""
    avail = FLOOR - Y0 - 110   # 预留数据来源区域
    if n <= 5:
        step = min(120, avail // n)
    elif n <= 9:
        step = min(82, avail // n)
    elif n <= 12:
        step = min(76, avail // n)
    else:
        step = min(56, avail // n)
    return step, step

def find_chromium():
    pats = [
        os.path.expanduser("~/Library/Caches/ms-playwright/*/chrome-mac/headless_shell"),
        os.path.expanduser("~/Library/Caches/ms-playwright/*/chrome-mac/chrome"),
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    ]
    if sys.platform == "win32":
        pats = [
            os.path.expanduser(r"~\AppData\Local\ms-playwright\*\chrome-win\headless_shell.exe"),
            os.path.expanduser(r"~\AppData\Local\ms-playwright\*\chrome-win\chrome.exe"),
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        ]
    for p in pats:
        hits = glob.glob(p)
        if hits:
            return sorted(hits)[-1]
    return None

def screenshot(html, png):
    bin_ = find_chromium()
    if not bin_:
        raise SystemExit("未找到 Chromium")
    subprocess.run([bin_, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                    "--window-size=1080,1920", "--screenshot=" + png, "file://" + os.path.abspath(html)],
                   capture_output=True, timeout=90)

def download_img(url):
    if not url:
        return ""
    h = hashlib.md5(url.encode("utf-8")).hexdigest()[:12]
    p = os.path.join(WORK, "assets", f"car_{h}.png")
    if not os.path.exists(p):
        try:
            urllib.request.urlretrieve(url, p)
        except Exception:
            return ""
    return p if os.path.exists(p) else ""

def rank_change(r):
    if r.get("climb"):
        return f"↑{r['climb']}", "#4ade80"
    lr = r.get("last_rank") or 0
    if lr == 0:
        return "新", "#4ade80"
    ch = lr - r["rank"]
    if ch > 0:
        return f"↑{ch}", "#4ade80"
    if ch < 0:
        return f"↓{-ch}", "#f87171"
    return "持平", "rgba(255,255,255,.45)"

def badge(n):
    return "gold" if n == 1 else "silver" if n == 2 else "bronze" if n == 3 else "norm"

def row_html(i, r, compact=False, rh_=46):
    n = i + 1
    ch, chc = rank_change(r)
    img = download_img(r.get("image"))
    img_tag = f'<img src="file://{img}">' if img else ""
    if compact:
        return (f'<div class="row"><div class="rank">{n}</div>'
                f'<div class="ic"><img src="file://{img}"></div>'
                f'<div class="meta"><div class="nm" style="font-size:{max(15,int(rh_*0.5))}px">{r["series_name"]}</div>'
                f'<div class="br" style="font-size:{max(11,int(rh_*0.32))}px">{r["brand_name"]}</div></div>'
                f'<div class="val" style="font-size:{max(16,int(rh_*0.53))}px">{r["count"]:,}</div>'
                f'<div class="ch" style="font-size:{max(14,int(rh_*0.45))}px;color:{chc}">{ch}</div></div>')
    return (f'<div class="row"><div class="rank {badge(n)}">{n}</div>'
            f'<div class="ic">{img_tag}</div>'
            f'<div class="meta"><div class="nm">{r["series_name"]}</div><div class="br">{r["brand_name"]}</div></div>'
            f'<div class="val">{r["count"]:,}</div>'
            f'<div class="ch" style="color:{chc}">{ch}</div></div>')

FOOT_DIV = '<div class="foot">数据来源：懂车帝公开销量数据（零售量） · <b>AI评车</b>出品</div>'
FOOT_Y0, FOOT_Y1 = 1320, 1395  # 数据来源行裁剪区（模板 top:1340px + 字号20px）

def build_html(rows, title, subtitle, show_rows, include_foot=True):
    tpl = open(os.path.join(WORK, "rank_anim.html"), encoding="utf-8").read()
    compact = len(rows) > 12
    step, rh = layout_for(len(rows))
    # 行内元素按行高自适应（去黑缝版式：行高=裁切高，行距=step-rh，无黑色投影）
    rk = max(28, min(46, int(rh * 0.78)))
    rf = max(17, min(24, int(rh * 0.44)))
    nf = max(18, min(27, int(rh * 0.50)))
    bf = max(13, min(18, int(rh * 0.32)))
    vf = max(19, min(28, int(rh * 0.53)))
    cf = max(17, min(23, int(rh * 0.45)))
    ih = max(32, min(56, int(rh * 0.85)))
    iw = 100
    for k, v in [("{rh}", rh), ("{mg}", 0), ("{rk}", rk), ("{rf}", rf),
                 ("{nf}", nf), ("{bf}", bf), ("{vf}", vf), ("{cf}", cf),
                 ("{iw}", iw), ("{ih}", ih)]:
        tpl = tpl.replace(k, str(v))
    rows_html = "".join(row_html(i, r, compact, rh) for i, r in enumerate(rows)) if show_rows else ""
    if not show_rows:
        rows_html = "".join(f'<div class="row" style="opacity:0">{row_html(i, r, compact, rh)}</div>' for i, r in enumerate(rows))
    if not include_foot:
        tpl = tpl.replace(FOOT_DIV, "")
    return (tpl.replace("{title}", title)
               .replace("{subtitle}", subtitle)
               .replace("{rows}", rows_html))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=os.path.join(ROOT, "../01_数据拉取/data/202609_fuel_suv_top15.json"))
    ap.add_argument("--title", default="9月燃油SUV销量榜")
    ap.add_argument("--subtitle", default="2026年9月 · 全国零售量")
    ap.add_argument("--rows", type=int, default=8)
    ap.add_argument("--seconds", type=float, default=9.0)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--bgm", default="")
    ap.add_argument("--out", default="rank_anim_demo.mp4")
    args = ap.parse_args()

    data = json.load(open(args.json, encoding="utf-8"))
    rows = data[:min(args.rows, 10)]   # 铁律：榜单最多只保留 top10
    print(f"数据 {len(data)} 行 → 取 top{len(rows)}，标题 {args.title}")

    full_html = os.path.join(WORK, "full.html")
    bg_html = os.path.join(WORK, "bg.html")
    open(full_html, "w", encoding="utf-8").write(build_html(rows, args.title, args.subtitle, True))
    open(bg_html, "w", encoding="utf-8").write(build_html(rows, args.title, args.subtitle, False, include_foot=False))
    print("渲染 full/bg ...")
    screenshot(full_html, os.path.join(WORK, "full.png"))
    screenshot(bg_html, os.path.join(WORK, "bg.png"))

    # ---- PIL 逐帧合成 ----
    from PIL import Image
    bg = Image.open(os.path.join(WORK, "bg.png")).convert("RGB")
    full = Image.open(os.path.join(WORK, "full.png")).convert("RGB")
    W, H = bg.size
    print("画布", W, H)

    rows_img = []
    STEP, ROW_H = layout_for(len(rows))
    print(f"行数 {len(rows)} → 行高 {ROW_H}px / 步长 {STEP}px")
    for i in range(len(rows)):
        y = Y0 + i * STEP
        rows_img.append(full.crop((0, y, W, y + ROW_H)))
    foot_px = full.crop((0, FOOT_Y0, W, FOOT_Y1))  # 含来源文字的完整块（背景与 bg 同源）
    foot_base = bg.crop((0, FOOT_Y0, W, FOOT_Y1))  # 无来源文字的底块

    total = int(args.seconds * args.fps)
    fps = args.fps
    print(f"生成 {total} 帧 ...")
    os.makedirs(os.path.join(WORK, "frames"), exist_ok=True)
    for f in os.listdir(os.path.join(WORK, "frames")):
        os.remove(os.path.join(WORK, "frames", f))

    def ease_out(p):
        p = min(1.0, max(0.0, p))
        return 1 - (1 - p) ** 3

    for fi in range(total):
        t = fi / fps
        frame = bg.copy()
        n_rows = len(rows_img)
        # 铁律：每条数据弹出间隔固定 0.5s；首行 0.55s 弹入，最后一行弹完后来源淡入，定格到结束
        anim_end = 1.0 + (n_rows - 1) * 0.5
        interval = 0.5
        for i, row in enumerate(rows_img):
            t0 = 0.55 + i * interval    # 弹入起始
            if t < t0:
                continue
            p = ease_out((t - t0) / 0.45)  # 动画时长 0.45s
            if p <= 0:
                continue
            rw, rh = row.size
            sw = max(1, int(rw * (0.65 + 0.35 * p)))
            sh = max(1, int(rh * (0.65 + 0.35 * p)))
            sc = row.resize((sw, sh), Image.LANCZOS)
            if p < 1.0:
                alpha = int(255 * p)
                sc = sc.convert("RGBA")
                sc.putalpha(Image.new("L", sc.size, alpha))
                sc = sc.convert("RGB")
            cx = (W - sw) // 2
            cy = Y0 + i * STEP + (ROW_H - sh) // 2 + int(60 * (1 - p))
            frame.paste(sc, (cx, cy))
        # 数据来源：最后一行弹完后淡入（避免动画期间来源文字悬空）
        foot_t0 = anim_end + 0.3
        if t >= foot_t0:
            fa = min(1.0, (t - foot_t0) / 0.3)
            region = frame.crop((0, FOOT_Y0, W, FOOT_Y1))
            frame.paste(Image.blend(region, foot_px, fa), (0, FOOT_Y0))
        frame.save(os.path.join(WORK, "frames", f"f_{fi:04d}.png"))
        if fi % 60 == 0:
            print(f"  frame {fi}/{total}")

    out_mp4 = os.path.join(WORK, args.out)
    if not out_mp4.endswith(".mp4"):
        out_mp4 += ".mp4"
    cmd = ["ffmpeg", "-y", "-v", "error", "-framerate", str(fps),
           "-i", os.path.join(WORK, "frames", "f_%04d.png"),
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-r", str(fps), out_mp4]
    if args.bgm and os.path.exists(args.bgm):
        cmd = ["ffmpeg", "-y", "-v", "error", "-framerate", str(fps),
               "-i", os.path.join(WORK, "frames", "f_%04d.png"),
               "-i", args.bgm, "-filter_complex",
               f"[1:a]atrim=0:{args.seconds},apad=pad_dur=1,volume=0.14[a];[0:v]format=yuv420p[v]",
               "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "20", "-r", str(fps),
               "-t", str(args.seconds), out_mp4]
    subprocess.run(cmd, check=True)
    print("OK:", out_mp4)

if __name__ == "__main__":
    main()
