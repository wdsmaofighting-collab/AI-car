# -*- coding: utf-8 -*-
"""评审产物：九宫格评审图 + 离线 HTML 评审页。

为什么要有这两样：
- 视频一章一章看着累，九宫格能一眼看出「画面在什么时候讲了什么」；
- HTML 页把分镜、公式、数据来源、预检结果和运行指标放在同一屏里，
  不用翻报告、不用联网（不引任何 CDN），双击就能看。
"""
import html
import json
import os

from PIL import Image, ImageDraw

from core.motion import draw as D
from core.motion import theme as T

# 九宫格采样点（秒）：首帧 / 动画中段 / 关键结论 / 第 6 秒封面 / 末帧等
GRID_TIMES = (0.0, 1.2, 2.4, 3.6, 4.8, 6.0, 7.2, 8.4, 9.5)


def contact_sheet(scene, out_png, times=GRID_TIMES):
    """3×3 九宫格：每格 360×640，合计 1080×1920。"""
    cell_w, cell_h = T.W // 3, T.H // 3
    sheet = Image.new("RGB", (T.W, T.H), T.BG_TOP)
    for i, sec in enumerate(times):
        t = min(1.0, max(0.0, sec / float(T.SECONDS)))
        img = scene.frame(t).resize((cell_w, cell_h), Image.LANCZOS)
        x = (i % 3) * cell_w
        y = (i // 3) * cell_h
        sheet.paste(img, (x, y))
        dd = ImageDraw.Draw(sheet)
        dd.rectangle([x, y, x + 118, y + 40], fill=(0, 0, 0))
        D.text(dd, (x + 10, y + 8), "%.1fs" % sec, 26, color=(255, 255, 255))
    d = ImageDraw.Draw(sheet)
    for k in (1, 2):
        d.line([(cell_w * k, 0), (cell_w * k, T.H)], fill=(12, 16, 24), width=3)
        d.line([(0, cell_h * k), (T.W, cell_h * k)], fill=(12, 16, 24), width=3)
    os.makedirs(os.path.dirname(os.path.abspath(out_png)) or ".", exist_ok=True)
    sheet.save(out_png, format="PNG")
    return out_png


_CSS = """
body{background:#0e1420;color:#eef2f8;font:16px/1.6 "Microsoft YaHei",sans-serif;margin:0;padding:28px}
h1{font-size:26px;margin:0 0 6px}h2{font-size:20px;margin:34px 0 10px;color:#ffa84a}
.meta{color:#a3b2c6;font-size:14px;margin-bottom:18px}
.cards{display:flex;gap:18px;flex-wrap:wrap}
.card{background:#1e293b;border:1px solid #384a63;border-radius:14px;padding:14px;width:320px}
.card video{width:100%;border-radius:8px;background:#000}
.card h3{font-size:16px;margin:8px 0 4px}
.kv{font-size:13px;color:#a3b2c6}.kv b{color:#eef2f8;font-weight:600}
table{border-collapse:collapse;width:100%;font-size:13px;margin-top:8px}
th,td{border:1px solid #384a63;padding:6px 8px;text-align:left;vertical-align:top}
th{background:#17253a;color:#ffa84a;font-weight:600}
code{background:#17253a;padding:1px 5px;border-radius:4px;color:#9fd0ff}
img{max-width:100%;border-radius:10px;border:1px solid #384a63}
.ok{color:#6edc96}.bad{color:#f0645c}.warn{color:#ffcf6a}
.note{color:#a3b2c6;font-size:13px;margin-top:6px}
"""


def _kv(rows):
    return "".join("<div class='kv'>%s：<b>%s</b></div>" % (
        html.escape(str(k)), html.escape(str(v))) for k, v in rows)


def build_html(run_dir, items, out_html, title="AI评车 009-R1 实验样片评审"):
    """离线评审页：播放三支样片 + 分镜 + 公式 + 来源 + 预检 + 运行指标。"""
    cards = []
    for it in items:
        if not it.get("video"):
            cards.append("<div class='card'><h3>%s</h3><div class='bad'>%s</div>"
                         "<div class='note'>%s</div></div>"
                         % (html.escape(it.get("name", it.get("id", ""))),
                            html.escape(it.get("status", "failed")),
                            html.escape(it.get("error", ""))))
            continue
        rel = os.path.relpath(it.get("video", ""), run_dir).replace("\\", "/")
        cover = os.path.relpath(it.get("contact_sheet", ""), run_dir).replace("\\", "/")
        probe = it.get("probe") or {}
        status = it.get("status", "?")
        cls = "ok" if status == "complete" else "warn"
        rows = [
            ("状态", status),
            ("时长/帧数", "%s s / %s" % (probe.get("duration"), probe.get("frames"))),
            ("编码", "%s + %s" % (probe.get("vcodec"), probe.get("acodec"))),
            ("体积", "%s KB" % (round((probe.get("bytes") or 0) / 1024.0, 0))),
            ("渲染耗时", "%s s" % it.get("elapsed_s")),
            ("内存峰值", "%s MB" % (it.get("rss_peak_mb"))),
            ("封面差", it.get("cover_diff")),
            ("配音", "%s / %s 字" % (it.get("vo_backend"), it.get("voice_chars"))),
        ]
        cards.append(
            "<div class='card'><video controls preload='metadata' src='%s'></video>"
            "<h3>%s</h3><div class='%s'>%s</div>%s"
            "<div class='note'>九宫格：<a href='%s'>%s</a></div></div>"
            % (rel, html.escape(it.get("name", "")), cls, status, _kv(rows),
               cover, os.path.basename(cover)))

    story_rows = []
    for it in items:
        for seg in it.get("storyboard") or []:
            story_rows.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>"
                              % (html.escape(it.get("name", "")), html.escape(seg["时间"]),
                                 html.escape(seg["画面"]), html.escape(seg["口播/结论"])))

    src_rows = []
    for it in items:
        for r in it.get("rows") or []:
            src_rows.append(
                "<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td>"
                "<td>%s</td><td>%s</td></tr>"
                % (html.escape(it.get("name", "")), html.escape(str(r.get("car"))),
                   html.escape(str(r.get("year"))), html.escape(str(r.get("trim"))),
                   html.escape(str(r.get("csv_row_no"))),
                   html.escape(str(r.get("price_wan"))),
                   html.escape(str(r.get("energy")))))

    pre = items[0].get("preflight") if items else None
    pre_html = "<p class='note'>未运行 preflight</p>"
    if pre:
        pre_html = ("<p class='note'>预检行数 %s，红灯 %s，报告：<code>%s</code></p>"
                    % (pre.get("rows"), pre.get("red"), html.escape(pre.get("report", ""))))

    body = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>%s</title><style>%s</style></head><body>
<h1>%s</h1>
<div class="meta">仓库外隔离目录：<code>%s</code> ｜ 离线页面，不依赖任何外部 CDN</div>
<h2>样片</h2><div class="cards">%s</div>
<h2>分镜（每段在讲什么）</h2>
<table><tr><th>样片</th><th>时间</th><th>画面</th><th>口播 / 结论</th></tr>%s</table>
<h2>计算公式</h2><table><tr><th>样片</th><th>公式</th><th>假设</th></tr>%s</table>
<h2>数据来源（车型配置总表逐档位）</h2>
<table><tr><th>样片</th><th>车系</th><th>年款</th><th>档位</th><th>CSV 行号</th><th>指导价(万)</th><th>能源类型</th></tr>%s</table>
<h2>预检</h2>%s
<div class="note">本页只用于内部评审，样片均为实验产物，未进入生产、未发布。</div>
</body></html>""" % (
        html.escape(title), _CSS, html.escape(title), html.escape(run_dir),
        "".join(cards), "".join(story_rows), "".join(_formula_rows(items)),
        "".join(src_rows), pre_html)

    with open(out_html, "w", encoding="utf-8") as f:
        f.write(body)
    return out_html


def _formula_rows(items):
    out = []
    for it in items:
        for f in it.get("formulas") or []:
            out.append("<tr><td>%s</td><td><code>%s</code></td><td>%s</td></tr>"
                       % (html.escape(it.get("name", "")), html.escape(f[0]),
                          html.escape(f[1])))
    return out


def dump_json(obj, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    return path
