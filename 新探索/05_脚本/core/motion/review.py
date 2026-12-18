# -*- coding: utf-8 -*-
"""评审产物：九宫格评审图 + 离线 HTML 评审页。

为什么要有这两样：
- 视频一章一章看着累，九宫格能一眼看出「画面在什么时候讲了什么」；
- HTML 页把分镜、公式、数据来源、预检结果和运行指标放在同一屏里，
  不用翻报告、不用联网（不引任何 CDN），双击就能看。

009-R2 的两条硬规则：
1. 九宫格**必须从最终 MP4 解码抽帧**，不许再调 `scene.frame()` 重绘——重绘出来的是
   「本应如此」，不是「片子里真是如此」，渲染出错时它照样好看。
2. 评审页必须带**同一批 preflight 报告**的校验结果；报告缺失或状态与视频对不上，
   页面红标，并且 `review` 命令返回非 0。
"""
import html
import os
import tempfile

from PIL import Image, ImageDraw

from core.editorial import audit
from core.motion import draw as D
from core.motion import render as R
from core.motion import theme as T

# 九宫格采样点（秒）：首帧 / 动画中段 / 关键结论 / 第 6 秒封面 / 末帧等
GRID_TIMES = (0.0, 1.2, 2.4, 3.6, 4.8, 6.0, 7.2, 8.4, 9.5)


def _assert_new(path):
    path = os.path.abspath(path)
    if os.path.exists(path):
        raise audit.IsolationError("拒绝覆盖已有评审产物：%s" % path)
    return path


def contact_sheet(mp4, out_png, times=GRID_TIMES, expect_frames=None):
    """3×3 九宫格：每格 360×640，合计 1080×1920，帧全部来自 MP4 解码。

    末格固定抽**最后一帧**（`expect_frames - 1`），验证成片没有丢尾帧。
    """
    mp4 = os.path.abspath(mp4)
    if not os.path.exists(mp4):
        raise audit.IsolationError("九宫格需要已存在的成片：%s" % mp4)
    out_png = _assert_new(out_png)
    os.makedirs(os.path.dirname(out_png) or ".", exist_ok=True)

    cell_w, cell_h = T.W // 3, T.H // 3
    sheet = Image.new("RGB", (T.W, T.H), T.BG_TOP)
    frames = []
    with tempfile.TemporaryDirectory(prefix="grid_") as tmp:
        for i, sec in enumerate(times):
            last = (i == len(times) - 1)
            if last and expect_frames:
                # 末帧用帧号精确定位：-ss 取 9.5s 会落到第 285/286 帧附近
                idx = int(expect_frames) - 1
                png = R.frame_at_index_png(mp4, os.path.join(tmp, "f%02d.png" % i), idx)
                frames.append(idx)
            else:
                png = R.frame_png(mp4, os.path.join(tmp, "f%02d.png" % i), sec)
                frames.append(int(round(sec * T.FPS)))
            img = Image.open(png).convert("RGB").resize((cell_w, cell_h), Image.LANCZOS)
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

    tmp_png = out_png + ".tmp.png"
    sheet.save(tmp_png, format="PNG")
    from core import paths as P
    P.atomic_move_no_overwrite(tmp_png, out_png)
    return out_png


def check_preflight(preflight, expected):
    """把 preflight 报告与样片逐一核对。

    `expected`: [{"id", "slot", "video", "probe"}]，slot 形如 `2026-12-19_0700`。
    返回 {"ok": bool, "problems": [...], "per_item": {id: [...]}}。
    """
    problems = []
    per_item = {}
    if not preflight:
        return {"ok": False, "problems": ["缺少同批 preflight 报告"], "per_item": per_item}
    if str(preflight.get("mode")) != "new":
        problems.append("preflight 不是 --new 模式（mode=%s）" % preflight.get("mode"))
    items = preflight.get("items") or {}
    if not items:
        problems.append("preflight 报告里没有任何样片条目")
    for exp in expected:
        sid, slot = exp["id"], exp["slot"]
        bad = []
        rec = items.get(slot)
        if rec is None:
            bad.append("preflight 里没有本批样片 %s" % slot)
        else:
            if not rec.get("ok"):
                bad.append("preflight 判红：%s" % "；".join(rec.get("fails") or []))
            m = rec.get("metrics") or {}
            probe = exp.get("probe") or {}
            if int(m.get("frames") or -1) != int(probe.get("frames") or -2):
                bad.append("帧数不一致：preflight %s / 实测 %s"
                           % (m.get("frames"), probe.get("frames")))
            if str(m.get("size") or "") != "%dx%d" % (T.W, T.H):
                bad.append("分辨率不一致：preflight %s / 期望 %dx%d"
                           % (m.get("size"), T.W, T.H))
            if abs(float(m.get("duration") or 0) - float(probe.get("duration") or 0)) > 0.05:
                bad.append("时长不一致：preflight %s / 实测 %s"
                           % (m.get("duration"), probe.get("duration")))
            if int(m.get("bytes") or -1) != int(probe.get("bytes") or -2):
                bad.append("字节数不一致：preflight %s / 实测 %s"
                           % (m.get("bytes"), probe.get("bytes")))
            if bool(m.get("audio")) != bool(probe.get("has_audio")):
                bad.append("音轨标记不一致：preflight %s / 实测 %s"
                           % (m.get("audio"), probe.get("has_audio")))
            if m.get("cover_diff") is not None and exp.get("cover_diff") is not None:
                if abs(float(m["cover_diff"]) - float(exp["cover_diff"])) > 0.2:
                    bad.append("封面差不一致：preflight %s / 实测 %s"
                               % (m.get("cover_diff"), exp.get("cover_diff")))
        per_item[sid] = bad
        problems.extend(["%s：%s" % (sid, b) for b in bad])
    extra = set(items) - {e["slot"] for e in expected}
    if extra:
        problems.append("preflight 含本批之外的样片：%s" % "、".join(sorted(extra)))
    return {"ok": not problems, "problems": problems, "per_item": per_item}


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


def _rel(path, run_dir):
    """跨盘符（C: 临时目录 / D: 运行目录）时 relpath 会抛 ValueError，退绝对路径。"""
    try:
        return os.path.relpath(path, run_dir).replace("\\", "/")
    except ValueError:
        return os.path.abspath(path).replace("\\", "/")


def build_html(run_dir, items, out_html, title="AI评车 009-R2 实验样片评审",
               preflight=None):
    """离线评审页：播放三支样片 + 分镜 + 公式 + 来源 + 预检 + 运行指标。"""
    out_html = _assert_new(out_html)
    check = check_preflight(preflight, [
        {"id": it.get("id"), "slot": it.get("slot_key"),
         "probe": it.get("probe") or {}, "cover_diff": it.get("cover_diff")}
        for it in items if it.get("video")
    ])

    cards = []
    for it in items:
        if not it.get("video"):
            cards.append("<div class='card'><h3>%s</h3><div class='bad'>%s</div>"
                         "<div class='note'>%s</div></div>"
                         % (html.escape(it.get("name", it.get("id", ""))),
                            html.escape(it.get("status", "failed")),
                            html.escape(it.get("error", ""))))
            continue
        rel = _rel(it.get("video", ""), run_dir)
        cover = _rel(it.get("contact_sheet", ""), run_dir)
        probe = it.get("probe") or {}
        status = it.get("status", "?")
        cls = "ok" if status == "complete" else "warn"
        rows = [
            ("状态", status),
            ("分辨率", probe.get("size") or "%sx%s" % (probe.get("width"), probe.get("height"))),
            ("时长/帧数", "%s s / %s" % (probe.get("duration"), probe.get("frames"))),
            ("编码", "%s + %s" % (probe.get("vcodec"), probe.get("acodec"))),
            ("体积", "%s KB" % (round((probe.get("bytes") or 0) / 1024.0, 0))),
            ("渲染耗时", "%s s" % it.get("elapsed_s")),
            ("内存峰值", "%s MB" % (it.get("rss_peak_mb"))),
            ("封面差", it.get("cover_diff")),
            ("配音", "%s / %s 字" % (it.get("vo_backend"), it.get("voice_chars"))),
            ("源数据 SHA", (it.get("source_sha256") or "")[:16]),
            ("视频 SHA", (it.get("video_sha256") or "")[:16]),
        ]
        pre_bad = (check["per_item"] or {}).get(it.get("id")) or []
        pre_cls = "ok" if not pre_bad else "bad"
        pre_txt = "与 preflight 一致" if not pre_bad else "；".join(pre_bad)
        cards.append(
            "<div class='card'><video controls preload='metadata' src='%s'></video>"
            "<h3>%s</h3><div class='%s'>%s</div>%s"
            "<div class='%s'>预检：%s</div>"
            "<div class='note'>九宫格：<a href='%s'>%s</a></div></div>"
            % (rel, html.escape(it.get("name", "")), cls, status, _kv(rows),
               pre_cls, html.escape(pre_txt),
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

    if not preflight:
        pre_html = "<p class='bad'>未关联同批 preflight 报告：本页不能作为验收依据。</p>"
    elif check["ok"]:
        pre_html = ("<p class='ok'>同批 preflight 校验通过（mode=new，%d 条样片逐项一致）。"
                    "报告：<code>%s</code></p>"
                    % (len(preflight.get("items") or {}),
                       html.escape(str(preflight.get("_path") or ""))))
    else:
        pre_html = ("<p class='bad'>同批 preflight 校验未通过：</p><ul>%s</ul>"
                    % "".join("<li class='bad'>%s</li>" % html.escape(p)
                              for p in check["problems"]))

    body = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>%s</title><style>%s</style></head><body>
<h1>%s</h1>
<div class="meta">仓库外隔离目录：<code>%s</code> ｜ 离线页面，不依赖任何外部 CDN</div>
<h2>样片</h2><div class="cards">%s</div>
<h2>分镜（每段在讲什么）</h2>
<table><tr><th>样片</th><th>时间</th><th>画面</th><th>口播 / 结论</th></tr>%s</table>
<h2>计算公式</h2>
<table><tr><th>样片</th><th>条目</th><th>公式 / 假设</th></tr>%s</table>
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
    if os.path.exists(path):
        raise audit.IsolationError("拒绝覆盖已有 JSON：%s" % path)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    return path
