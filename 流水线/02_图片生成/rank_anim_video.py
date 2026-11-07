# -*- coding: utf-8 -*-
"""榜单行弹入动画 Demo · 混合渲染（对齐 图片版式规范.md 视频号竖屏安全区）
1) Chromium 渲染底图(bg) + 全图(full)（深紫金 1080x1920，内容 280-1380 安全带）
2) PIL 逐帧合成：每行按 0.5s 间隔弹入（scale 0.65->1 + 上移 + 淡入，ease-out 0.45s）
3) ffmpeg 合成 8.5s@30fps mp4（可选叠加 BGM）
铁律 8（2026-10-25）：动画时长 8.5s（默认 --seconds 8.5），另加 0.5s 中间帧定格封面
前置拼接 = 9s 成片（add_cover_lead.py）；封面帧=动画 50% 时长帧（extract_cover.py）。
用法: python3 rank_anim_video.py [--json 路径] [--title 标题] [--subtitle 副标题] [--rows 8]
"""
import argparse, glob, json, os, re, subprocess, sys, urllib.request, hashlib, random

ROOT = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(ROOT, "anim_demo")
os.makedirs(WORK, exist_ok=True)
os.makedirs(os.path.join(WORK, "assets"), exist_ok=True)

UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/126.0 Safari/537.36",
      "Referer": "https://www.dongchedi.com/"}

# 安全区布局常量（与 rank_anim.html 模板一致）
Y0 = 570      # 第一行顶部
FLOOR = 1330  # 最后一行底部上限（数据来源 1340）

# ---- 品牌小图标素材库（铁律：每行必须带品牌小图标）----
LOGO_DIR = os.path.join(ROOT, "assets", "brand_logos")
# 品牌名归一化：数据中的 brand_name → 素材库文件名（素材缺的留空走首字圆徽兜底）
BRAND_ALIAS = {
    "吉利汽车": "吉利", "零跑汽车": "零跑", "小鹏汽车": "小鹏", "理想汽车": "理想",
    "五菱汽车": "五菱", "深蓝汽车": "深蓝", "AITO问界": "问界", "小米汽车": "小米",
    "奇瑞QQ": "奇瑞QQ", "名爵": "MG", "MG汽车": "MG", "特斯拉汽车": "特斯拉",
    "长安汽车": "长安", "哈弗汽车": "哈弗", "比亚迪汽车": "比亚迪", "丰田汽车": "丰田",
    "大众汽车": "大众", "本田汽车": "本田", "宝马汽车": "宝马", "奥迪汽车": "奥迪",
    "奔驰汽车": "奔驰", "红旗汽车": "红旗", "蔚来汽车": "蔚来", "极氪汽车": "极氪",
    "领克汽车": "领克", "别克汽车": "别克", "福特汽车": "福特", "捷途汽车": "捷途",
    "方程豹汽车": "方程豹", "埃安汽车": "埃安", "坦克汽车": "坦克", "奔腾汽车": "奔腾",
    "长安启源汽车": "长安启源", "吉利银河汽车": "吉利银河", "华境汽车": "华境",
    "firefly萤火虫": "firefly萤火虫",
}

def brand_logo_path(brand_name):
    """按品牌名匹配本地 logo 素材，返回 file:// 路径；无素材返回 ''（渲染端用首字圆徽兜底）"""
    if not brand_name:
        return ""
    key = (BRAND_ALIAS.get(brand_name) or brand_name).strip()
    for cand in (key, key.replace("汽车", ""), key.replace("汽车", "").replace("品牌", "")):
        p = os.path.join(LOGO_DIR, cand + ".png")
        if os.path.exists(p):
            return "file://" + p
    return ""

def brand_logo_html(brand_name, size=34):
    """生成品牌小图标 HTML：有素材用 logo 图（白底圆形容器内嵌），无素材用首字圆徽兜底。绝不留白。"""
    p = brand_logo_path(brand_name)
    if p:
        return (f'<div class="bl"><img src="{p}" alt=""></div>')
    ch = (brand_name or "车")[0]
    return f'<div class="bl bl-fallback">{ch}</div>'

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
            os.path.expanduser(r"~\AppData\Local\ms-playwright\*\chrome-win64\headless_shell.exe"),
            os.path.expanduser(r"~\AppData\Local\ms-playwright\*\chrome-win64\chrome.exe"),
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
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=12) as r, open(p, "wb") as f:
                f.write(r.read())
        except Exception:
            return ""
    return p if os.path.exists(p) else ""

def rank_change(r):
    c = r.get("climb")
    if c is True:
        return "↑", "#4ade80"
    if isinstance(c, (int, float)) and c:
        return f"↑{c}", "#4ade80"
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
    if r.get("share") is not None:
        # 累计类榜单：第 5 列显示「占前10合计的百分比」（累计榜没有月度环比，硬写"较上月"是假数据）
        ch, chc = f"{r['share']:.1f}%", "rgba(255,255,255,.72)"
    else:
        ch, chc = rank_change(r)
    img = download_img(r.get("image"))
    img_tag = f'<img src="file://{img}">' if img else ""
    logo = brand_logo_html(r.get("brand_name"))
    if compact:
        return (f'<div class="row"><div class="rank">{n}</div>'
                f'<div class="ic"><img src="file://{img}"></div>'
                f'<div class="meta"><div class="nm" style="font-size:{max(15,int(rh_*0.5))}px">{r["series_name"]}</div>'
                f'<div class="br" style="font-size:{max(11,int(rh_*0.32))}px">{logo}<span>{r["brand_name"]}</span></div></div>'
                f'<div class="val" style="font-size:{max(16,int(rh_*0.53))}px">{r["count"]:,}</div>'
                f'<div class="ch" style="font-size:{max(14,int(rh_*0.45))}px;color:{chc}">{ch}</div></div>')
    return (f'<div class="row"><div class="rank {badge(n)}">{n}</div>'
            f'<div class="ic">{img_tag}</div>'
            f'<div class="meta"><div class="nm">{r["series_name"]}</div><div class="br">{logo}<span>{r["brand_name"]}</span></div></div>'
            f'<div class="val">{r["count"]:,}</div>'
            f'<div class="ch" style="color:{chc}">{ch}</div></div>')

FOOT_DIV = '<div class="foot">数据来源：懂车帝公开销量数据（零售量） · <b>AI评车</b>出品</div>'
FOOT_Y0, FOOT_Y1 = 1320, 1395  # 数据来源行裁剪区（模板 top:1340px + 字号20px）

# ---- 多配色主题（body 背景渐变 + CSS 变量）----
THEMES = {
    # 深紫金（默认）：经典版式
    "purple": dict(
        bg="radial-gradient(130% 100% at 18% 0%,#2e2150 0%,#221843 42%,#120d22 100%)",
        accent="#ffd76a", accent2="#ffb84d", rowa="rgba(255,255,255,.14)", rowb="rgba(255,255,255,.08)",
        line="rgba(255,255,255,.16)", sub="rgba(255,255,255,.55)", faint="rgba(255,255,255,.42)",
        gold="#ffe08a", gold2="#f5a623", goldtxt="#3a2400", normtxt="#cbb8ff"),
    # 曜石黑金：黑底金边，冷峻高级
    "blackgold": dict(
        bg="radial-gradient(130% 100% at 18% 0%,#1f1f24 0%,#141419 45%,#07070a 100%)",
        accent="#ffd76a", accent2="#e8a33d", rowa="rgba(255,255,255,.12)", rowb="rgba(255,255,255,.05)",
        line="rgba(255,215,106,.22)", sub="rgba(255,255,255,.52)", faint="rgba(255,255,255,.40)",
        gold="#ffe08a", gold2="#f5a623", goldtxt="#2a1b05", normtxt="#cbb8ff"),
    # 深海蓝金：科技商务
    "ocean": dict(
        bg="radial-gradient(130% 100% at 18% 0%,#0e2a4a 0%,#0a1e38 45%,#04101f 100%)",
        accent="#7fd0ff", accent2="#4aa8e8", rowa="rgba(127,208,255,.14)", rowb="rgba(127,208,255,.06)",
        line="rgba(127,208,255,.22)", sub="rgba(255,255,255,.55)", faint="rgba(255,255,255,.42)",
        gold="#ffe08a", gold2="#f5a623", goldtxt="#3a2400", normtxt="#a8d8ff"),
    # 翡翠绿金：沉稳质感
    "jade": dict(
        bg="radial-gradient(130% 100% at 18% 0%,#0f3d2e 0%,#0b2b20 45%,#041710 100%)",
        accent="#ffd76a", accent2="#e8a33d", rowa="rgba(255,255,255,.12)", rowb="rgba(255,255,255,.05)",
        line="rgba(255,215,106,.22)", sub="rgba(255,255,255,.52)", faint="rgba(255,255,255,.40)",
        gold="#ffe08a", gold2="#f5a623", goldtxt="#2a1b05", normtxt="#cbb8ff"),
    # 酒红鎏金：节日/喜庆
    "wine": dict(
        bg="radial-gradient(130% 100% at 18% 0%,#4a1424 0%,#330c18 45%,#190409 100%)",
        accent="#ffd76a", accent2="#e8a33d", rowa="rgba(255,255,255,.12)", rowb="rgba(255,255,255,.05)",
        line="rgba(255,215,106,.20)", sub="rgba(255,255,255,.52)", faint="rgba(255,255,255,.40)",
        gold="#ffe08a", gold2="#f5a623", goldtxt="#2a1b05", normtxt="#cbb8ff"),
}

def theme_css(name):
    """返回 body 上 CSS 变量 + 背景渐变的注入片段；未知主题回退默认。"""
    t = THEMES.get(name or "purple", THEMES["purple"])
    return (f'background:{t["bg"]};'
            f'--accent:{t["accent"]};--accent2:{t["accent2"]};'
            f'--rowa:{t["rowa"]};--rowb:{t["rowb"]};'
            f'--line:{t["line"]};--sub:{t["sub"]};--faint:{t["faint"]};'
            f'--gold:{t["gold"]};--gold2:{t["gold2"]};--goldtxt:{t["goldtxt"]};'
            f'--normtxt:{t["normtxt"]};')

def smart_br(t):
    """标题智能断行：≤15 字一行；超长优先在「X万档」前断，其次在「累计榜/战报」前断"""
    if len(t) <= 15:
        return t
    m = re.search(r"\d+万档", t)
    if m and m.start() >= 6:
        return t[:m.start()] + "<br/>" + t[m.start():]
    for kw in ["累计榜", "销量榜", "累计战报", "战报", "总榜", "榜"]:
        j = t.rfind(kw)
        if j >= 6 and len(t) - j >= 3:
            return t[:j] + "<br/>" + t[j:]
    return t

def build_html(rows, title, subtitle, show_rows, include_foot=True, theme="purple", col5=None, legend=None):
    tpl = open(os.path.join(WORK, "rank_anim.html"), encoding="utf-8").read()
    # 表头第 5 列与图例说明可按主题改写（累计榜用「占比」，不写"较上月"）；不传则保持模板原文
    if col5:
        tpl = tpl.replace('<span class="h5">较上月</span>', '<span class="h5">%s</span>' % col5)
    if legend:
        tpl = tpl.replace("↑↓＝名次较上月升/降 · 持平＝相同 · 新＝上月未上榜", legend)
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
    tpl = tpl.replace("{THEME_BG}", theme_css(theme))
    return (tpl.replace("{title}", smart_br(title))
               .replace("{subtitle}", subtitle)
               .replace("{rows}", rows_html))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=os.path.join(ROOT, "../01_数据拉取/data/202609_fuel_suv_top15.json"))
    ap.add_argument("--title", default="9月燃油SUV销量榜")
    ap.add_argument("--subtitle", default="2026年9月 · 全国零售量")
    ap.add_argument("--rows", type=int, default=8)
    ap.add_argument("--seconds", type=float, default=8.5, help="动画时长秒数（铁律8：8.5s 动画 + 0.5s 封面定格 = 9s 成片）")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--bgm", default="")
    ap.add_argument("--theme", default="random",
                    help="配色主题：purple/blackgold/ocean/jade/wine/random（默认 random：5 套模板随机；铁律：出图配色从 5 套模板随机选用）")
    ap.add_argument("--out", default="rank_anim_demo.mp4")
    ap.add_argument("--col5", default="", help="表头第5列文案；累计榜传「占比」，留空则保持「较上月」")
    ap.add_argument("--legend", default="", help="图例说明行；留空则保持模板原文")
    args = ap.parse_args()
    # 铁律：配色从 5 套模板（purple/blackgold/ocean/jade/wine）随机选用其一；未指定或指定 random 时随机
    if args.theme == "random":
        args.theme = random.choice(list(THEMES.keys()))
        print(f"配色随机 → {args.theme}")

    data = json.load(open(args.json, encoding="utf-8"))
    rows = data[:min(args.rows, 10)]   # 铁律：榜单最多只保留 top10
    print(f"数据 {len(data)} 行 → 取 top{len(rows)}，标题 {args.title}")

    full_html = os.path.join(WORK, "full.html")
    bg_html = os.path.join(WORK, "bg.html")
    open(full_html, "w", encoding="utf-8").write(
        build_html(rows, args.title, args.subtitle, True, theme=args.theme, col5=args.col5, legend=args.legend))
    open(bg_html, "w", encoding="utf-8").write(
        build_html(rows, args.title, args.subtitle, False, include_foot=False, theme=args.theme, col5=args.col5, legend=args.legend))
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
