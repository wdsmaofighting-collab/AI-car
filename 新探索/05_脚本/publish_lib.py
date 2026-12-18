# -*- coding: utf-8 -*-
"""视频号单条定时发布流程（2026-11-29 本周实测口径，配合 aha_browser_use 使用）。

调用方式（在 computer_use_tool 的 bu cell 内）：
    import aha_browser_use as bu, csv, os, json, time, re
    def J(s): return bu.js(s)
    exec(open(r"D:\\work\\副业\\ai_-car\\新探索\\05_脚本\\publish_lib.py", encoding="utf-8").read())
    for rec in todo:
        print(do_one(rec))

rec 为台账一行，需含：日期(YYYY-MM-DD)、时点(HH:MM)、短标题、描述、视频文件名。
依赖：cell 内已定义 bu、J、json、time、re、os。

本周口径（2026-11-30~12-06，跨 11/12 月）：
- 成片目录只有一个来源（PROD-SAFETY-008）：显式 videodir > CAR_VIDEODIR >
  `<周目录>/新形态`；不再按 `_发布版`/根目录/新形态 依次探测，
  同名文件出现在非指定目录时直接拒绝发布；
- 定时日历按「日期文本 + 非 faded/disabled」定位当月格，不依赖序号偏移；目标月晚于
  当前月时先点表头下月箭头翻月；
- 原创：先勾主 checkbox，弹窗里再勾「已阅读并同意」协议 checkbox，最后点「声明原创」；
- AI 标注选「含AI生成内容」；不加合集。
"""

import json
import os
import sys
import re
import time

try:  # 浏览器依赖只在真实发布时需要；导入本模块做闸门校验/测试时不应强制存在
    import aha_browser_use as bu
except Exception:  # noqa: BLE001
    bu = None

J = lambda s: bu.js(s)  # noqa: E731

# 视频号标题只认书名号/引号/冒号/加号/问号/百分号/摄氏度。
# 中文逗号带进去会让「发表」按钮整页置灰且不报错（2026-12-12 卡了两轮才看出来），
# 统一在发布侧换成空格兜底；台账/预检那边也应提前拦住。
_TITLE_BAD = "，。、；！…"


def clean_title(s):
    s = s or ""
    for ch in _TITLE_BAD:
        s = s.replace(ch, " ")
    return re.sub(r"\s+", " ", s).strip()

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
try:
    import week_config as C
    # 新形态链路的成片放在 <周目录>\新形态\，用 CAR_OUT 指过去，
    # 否则 OUT 会停在周目录根、找不到 mp4 与 _preflight.json
    OUT = os.environ.get("CAR_OUT") or C.OUTDIR
except Exception:
    OUT = os.environ.get("OUT", "")

# 兼容旧引用：这两个常量**不再参与选路**（PROD-SAFETY-008 起只认 ctx["videodir"]），
# 保留仅避免既有脚本 import 报错。
PUBDIR = os.path.join(OUT, "_发布版") if OUT else ""


VIDEO_SUBDIR = "新形态"
DEFAULT_HINT = ("请显式传入 --videodir/ctx['videodir']，或在环境中固定 CAR_VIDEODIR；"
                "默认值为 <本周目录>/新形态")


def resolve_context(period=None, week=None, out=None, videodir=None):
    """发布身份的唯一来源：显式参数 > 环境变量 > 唯一默认值，缺失即报错。

    - period/week/out：显式参数 > CAR_PERIOD/CAR_WEEK/CAR_OUT > week_config；
    - videodir（PROD-SAFETY-008）：显式参数 > CAR_VIDEODIR > `<out>/新形态`。
      这是唯一来源，不再按 `_发布版`/根目录/新形态 依次探测。
    """
    period = (period or os.environ.get("CAR_PERIOD") or getattr(C, "PERIOD", "") or "").strip()
    week = (week or os.environ.get("CAR_WEEK") or getattr(C, "WEEK", "") or "").strip()
    out_dir = (out or os.environ.get("CAR_OUT") or getattr(C, "OUTDIR", "") or "").strip()
    if not period or not week or not out_dir:
        raise ValueError(
            "发布身份不完整（period=%r week=%r out=%r）："
            "请显式传入 --period/--week/--out，或先在环境中固定 CAR_PERIOD/CAR_WEEK/CAR_OUT"
            % (period, week, out_dir)
        )
    out_dir = os.path.abspath(out_dir)
    video_dir = (videodir or os.environ.get("CAR_VIDEODIR")
                 or os.path.join(out_dir, VIDEO_SUBDIR)).strip()
    if not os.path.isabs(video_dir):
        raise ValueError("视频目录必须是绝对路径：%r（%s）" % (video_dir, DEFAULT_HINT))
    return {"period": period, "week": week, "out": out_dir,
            "videodir": os.path.normpath(video_dir)}


def _fire_js():
    return """function fire(e){['pointerdown','mousedown','pointerup','mouseup','click'].forEach(function(k){
try{e.dispatchEvent(new PointerEvent(k,{bubbles:true,cancelable:true,pointerType:'mouse',button:0}));}
catch(x){e.dispatchEvent(new MouseEvent(k,{bubbles:true,cancelable:true}));}});}"""


def _preflight_gate(rec, ctx=None):
    """上传前闸门。

    「任务发布回执」是唯一放行依据：回执由 workflow 的 quality_gate 写出，
    绑定 task_id / 期次 / 周次 / key / 视频绝对路径 / 视频 SHA256 / 报告 SHA256 / 时间。
    - 回执有效 → 放行；
    - 回执无效（身份、路径、哈希、时效、条目任一不符）→ fail closed；
    - 完全没有回执 → 只有显式设置 `AI_CAR_PUBLISH_LEGACY_GATE=1`
      且机制从未启用（历史周次）时，才回落到 `<out>/_preflight.json`。
    """
    k = "%s_%s" % (rec["日期"], rec["时点"].replace(":", ""))
    try:
        ctx = ctx or resolve_context()
        from core import publish_gate

        allow_legacy = os.environ.get("AI_CAR_PUBLISH_LEGACY_GATE", "") == "1"
        state, reason = publish_gate.check_receipt(
            k, ctx["period"], ctx["week"], _video_path(rec["视频文件名"], ctx),
            allow_legacy=allow_legacy,
        )
    except Exception as exc:  # noqa: BLE001  回执层自身异常同样不放行
        return "回执校验异常，拒绝发布：%s" % (str(exc) or type(exc).__name__)
    if state == "ok":
        return ""
    if state == "invalid":
        return "任务预检回执无效：%s" % reason

    # ---- 以下为历史回落路径（机制未启用 + 显式 opt-in 的旧周次）----
    p = os.path.join(ctx["out"], "_preflight.json")
    if not os.path.exists(p):
        return "缺少任务预检回执，也缺少 _preflight.json，先跑预检"
    try:
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        return "预检文件读取失败：%s" % e
    if not data.get("frame_checked", True):
        return "预检是用 --no-frame 跑的，首帧没验，不能当放行依据"
    it = (data.get("items") or {}).get(k)
    if it is None:
        return "%s 不在预检清单里" % k
    if it.get("ok"):
        return ""
    return "%s 预检未过：%s" % (k, "；".join(it.get("fails") or ["未知原因"]))


def _legacy_video_dirs(ctx):
    """历史上可能放过成片的目录（只用于"发现同名文件"的拒绝提示，不参与选路）。"""
    out = ctx["out"]
    return [d for d in (os.path.join(out, "_发布版"), out,
                        os.path.join(out, VIDEO_SUBDIR))
            if os.path.normpath(d) != os.path.normpath(ctx["videodir"])]


def _video_path(vname, ctx=None):
    """待上传视频的唯一定位：`ctx["videodir"]/<vname>`，不探测任何其它目录。

    规则（PROD-SAFETY-008）：
    - 目录只来自任务冻结值或显式配置，同一份记录不会"试到通过为止"；
    - 指定目录里没有该文件时直接返回该路径（后续回执校验会明确报"视频不存在"）；
    - 若同名文件出现在历史目录（`_发布版` / 周目录根 / 新形态）里，
      判为身份歧义 → fail closed，要求人工迁移，绝不自动切换目录。
    """
    ctx = ctx or resolve_context()
    videodir = ctx.get("videodir")
    if not videodir:
        raise ValueError("缺少视频目录（ctx['videodir']）：%s" % DEFAULT_HINT)
    if not os.path.isabs(videodir):
        raise ValueError("视频目录必须是绝对路径：%r（%s）" % (videodir, DEFAULT_HINT))
    target = os.path.join(videodir, vname)
    strays = [os.path.join(d, vname) for d in _legacy_video_dirs(ctx)
              if os.path.exists(os.path.join(d, vname))]
    if strays:
        raise ValueError(
            "同名成片出现在非指定目录：指定目录 %s；另有 %s。"
            "拒绝自动切换目录，请先人工确认并迁移到指定目录" % (target, "；".join(strays))
        )
    return target


def do_one(rec, ctx=None):
    """发布一条并核验列表时间。返回 OK/FAIL + 各步状态。"""
    gate = _preflight_gate(rec, ctx)
    if gate:
        return "FAIL(preflight) " + gate
    if bu is None:
        return "FAIL(env) 当前环境没有 aha_browser_use，无法执行真实发布"
    label = rec["日期"] + " " + rec["时点"]
    title_txt = clean_title(rec["短标题"])
    # 视频号短标题不足 6 字时发表按钮直接置灰，只给红字「标题至少6个字」，不弹窗不报错。
    # 在这里挡掉，省掉一次 100 秒的上传白跑。
    if len(title_txt) < 6:
        return "FAIL(标题太短) %s :: 短标题「%s」%d 字，视频号要求 ≥6" % (label, title_txt, len(title_txt))

    y, mon, d = rec["日期"].split("-")
    day = int(d)
    hour = int(rec["时点"].split(":")[0])
    steps = []
    try:
        bu.resync()
        bu.navigate("https://channels.weixin.qq.com/platform/post/create")
        bu.wait_for_load(timeout=25)
        time.sleep(3.5)
        for i in range(15):
            s = J("(function(){var w=document.querySelector('wujie-app');var sf=(w&&w.shadowRoot)?w.shadowRoot.querySelectorAll('input[type=file]').length:0;"
                  "var bf=document.querySelectorAll('input[type=file]').length;return 'f='+sf+'/'+bf;})()")
            if "/0" not in str(s):
                break
            time.sleep(3)

        # 上传：file input 挂到 body 再交给 bu（先清掉上一轮残留的同 id input；shadow 取不到则回退主文档）
        J("(function(){var old=document.querySelectorAll('#jy-up');for(var k=0;k<old.length;k++)old[k].remove();"
          "var w=document.querySelector('wujie-app');var inp=(w&&w.shadowRoot)?w.shadowRoot.querySelector('input[type=file]'):null;"
          "if(!inp)inp=document.querySelector('input[type=file]');"
          "document.body.appendChild(inp);inp.id='jy-up';inp.style.cssText='position:fixed;left:0;top:0;width:10px;height:10px;opacity:0';return 'ok';})()")
        bu.upload_file("#jy-up", _video_path(rec["视频文件名"], ctx))
        okv = False
        for i in range(14):
            time.sleep(7)
            n = J("(function(){var w=document.querySelector('wujie-app');var root=(w&&w.shadowRoot)||document;"
                  "return 'v='+root.querySelectorAll('video').length;})()")
            if "v=0" not in str(n):
                okv = True
                break
        if not okv:
            raise RuntimeError("upload timeout")
        steps.append("upload")

        # 标题
        tr = J("(function(){var w=document.querySelector('wujie-app');var ins=w.shadowRoot.querySelectorAll('input');var t=null;"
               "for(var i=0;i<ins.length;i++){if((ins[i].placeholder||'').indexOf('短标题')>=0){t=ins[i];break;}}"
               "if(!t)return 'no';"
               "var st=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;st.call(t,"
               + json.dumps(title_txt, ensure_ascii=False) + ");"
               "t.dispatchEvent(new Event('input',{bubbles:true}));t.dispatchEvent(new Event('change',{bubbles:true}));return 'ok';})()")
        if "ok" not in str(tr):
            raise RuntimeError("title set failed")
        steps.append("title")

        # 描述
        snap = str(bu.snapshot(within="viewport", view="interactive", max_chars=2400))
        m = re.search(r'(n\d+)\s+box "添加描述" \[edit\]', snap)
        if not m:
            raise RuntimeError("desc ref missing")
        bu.click(m.group(1))
        time.sleep(1.2)
        J("(function(){document.execCommand('insertText',false," + json.dumps(rec["描述"], ensure_ascii=False) + ");return 'ok';})()")
        time.sleep(0.8)
        steps.append("desc")

        # 定时：勾 radio → 点开时间框
        J("""(function(){var w=document.querySelector('wujie-app');var rs=w.shadowRoot.querySelectorAll('input[type=radio]');rs[1].click();return 'ok';})()""")
        time.sleep(1.2)
        dbox = json.loads(J("""(function(){var w=document.querySelector('wujie-app');var ins=w.shadowRoot.querySelectorAll('input');var big=null;
for(var i=0;i<ins.length;i++){if((ins[i].value||'').indexOf('2026-')===0){big=ins[i];break;}}
if(!big)return '{}';big.scrollIntoView({block:'center'});var rc=big.getBoundingClientRect();
return JSON.stringify({x:rc.x+rc.width/2,y:rc.y+rc.height/2,w:window.innerWidth,h:window.innerHeight});})()"""))
        bu.click_xy(round(dbox["x"]/dbox["w"]*1000), round(dbox["y"]/dbox["h"]*1000))
        time.sleep(1.4)

        # 翻月：读到的当前月 < 目标月就点下月箭头（读不到默认按 11 月，最多翻 3 次）
        for _ in range(3):
            cur = J("""(function(){var w=document.querySelector('wujie-app');var all=w.shadowRoot.querySelectorAll('*');
for(var j=0;j<all.length;j++){var t=(all[j].textContent||'').trim();var mm=t.match(/2026年\\s*(\\d{1,2})月/);if(mm&&t.length<12)return mm[1];}return '11';})()""")
            cm = re.search(r'(\d+)', str(cur))
            cur_n = int(cm.group(1)) if cm else 11
            if int(mon) <= cur_n:
                break
            J("""(function(){""" + _fire_js() + """
var hd=document.querySelector('wujie-app').shadowRoot.querySelector('.weui-desktop-picker__panel__hd');
if(!hd)return 'no';var btns=hd.querySelectorAll('button');fire(btns[btns.length-1]);return 'ok';})()""")
            time.sleep(1.3)

        # 选日：文本=day 且当月未置灰
        dr = J("""(function(){""" + _fire_js() + """
var w=document.querySelector('wujie-app');var as=w.shadowRoot.querySelectorAll('table a');
for(var i=0;i<as.length;i++){if((as[i].textContent||'').trim()!=='%d')continue;var td=as[i].closest('td');
var c=(td?td.className:'')+' '+(as[i].className||'');if(/faded|disabled/.test(c))continue;fire(as[i]);return 'ok@'+i;}return 'no';})()""" % day)
        if "ok" not in str(dr):
            raise RuntimeError("calendar day pick failed: " + str(dr))
        time.sleep(1.3)

        # 点开时分框，选小时
        J("""(function(){""" + _fire_js() + """
var w=document.querySelector('wujie-app');var ins=w.shadowRoot.querySelectorAll('input');var s=null;
for(var i=0;i<ins.length;i++){if(/^\\d{2}:\\d{2}/.test(ins[i].value||''))s=ins[i];}
if(!s)return 'no';s.focus();fire(s);return 'ok';})()""")
        time.sleep(1.6)
        d2 = json.loads(J("""(function(){var w=document.querySelector('wujie-app');var ols=w.shadowRoot.querySelectorAll('ol');var t=ols[0].querySelectorAll('li')[%d];
t.scrollIntoView({block:'center'});var rc=t.getBoundingClientRect();
return JSON.stringify({x:rc.x+rc.width/2,y:rc.y+rc.height/2,w:window.innerWidth,h:window.innerHeight});})()""" % hour))
        bu.click_xy(round(d2["x"]/d2["w"]*1000), round(d2["y"]/d2["h"]*1000))
        time.sleep(1.8)
        st = str(J("""(function(){var w=document.querySelector('wujie-app');var ins=w.shadowRoot.querySelectorAll('input');
for(var i=0;i<ins.length;i++){if((ins[i].value||'').indexOf('2026-')===0)return ins[i].value;}return '?';})()"""))
        tgt = "%s-%s-%s %02d:00" % (y, mon, d, hour)
        if tgt not in st:
            raise RuntimeError("time mismatch: " + st)
        steps.append("time=" + tgt)

        # 原创：主 checkbox → 协议同意 checkbox → 声明原创按钮
        J("""(function(){var w=document.querySelector('wujie-app');var cs=w.shadowRoot.querySelectorAll('input[type=checkbox]');cs[0].click();return 'ok';})()""")
        time.sleep(2)
        J("""(function(){var w=document.querySelector('wujie-app');var cs=w.shadowRoot.querySelectorAll('input[type=checkbox]');
for(var i=1;i<cs.length;i++){var rc=cs[i].getBoundingClientRect();if(rc.width>0&&rc.height>0){cs[i].click();return 'ok@'+i;}}return 'nodlg';})()""")
        time.sleep(1.4)
        ob = json.loads(J("""(function(){var w=document.querySelector('wujie-app');var all=w.shadowRoot.querySelectorAll('button,div,span');var bt=null;var by=-1;
for(var i=0;i<all.length;i++){var e=all[i];var rc=e.getBoundingClientRect();
 if(rc.width<100||rc.height<30||rc.height>70||e.offsetParent===null)continue;
 if((e.textContent||'').trim()!=='声明原创')continue;if(rc.y>by){by=rc.y;bt=e;}}
if(!bt)return '{}';var rc=bt.getBoundingClientRect();
return JSON.stringify({x:rc.x+rc.width/2,y:rc.y+rc.height/2,w:window.innerWidth,h:window.innerHeight});})()"""))
        if "x" not in ob:
            raise RuntimeError("original dialog button missing")
        bu.click_xy(round(ob["x"]/ob["w"]*1000), round(ob["y"]/ob["h"]*1000))
        time.sleep(1.6)
        org = str(J("""(function(){var w=document.querySelector('wujie-app');var cs=w.shadowRoot.querySelectorAll('input[type=checkbox]');
var dlg=false;var all=w.shadowRoot.querySelectorAll('div,span');
for(var i=0;i<all.length;i++){var rc=all[i].getBoundingClientRect();if(rc.width>0&&rc.height>0&&(all[i].textContent||'').trim()==='原创权益'&&all[i].offsetParent!==null)dlg=true;}
return cs[0].checked+'|'+dlg;})()"""))
        if "true|false" not in org:
            raise RuntimeError("original failed: " + org)
        steps.append("original")

        # AI 标注
        snap2 = str(bu.snapshot(within="viewport", view="interactive", max_chars=2400))
        m2 = re.search(r'(n\d+)\s+box "选择视频标注"', snap2)
        if m2:
            bu.click(m2.group(1))
        time.sleep(1.6)
        J("""(function(){var w=document.querySelector('wujie-app');var all=w.shadowRoot.querySelectorAll('div,span,li');var best=null;var bk=999;
for(var i=0;i<all.length;i++){var rc=all[i].getBoundingClientRect();if(rc.width<=0||rc.height<=0)continue;
 if((all[i].textContent||'').trim()!=='含AI生成内容')continue;var k=all[i].querySelectorAll('*').length;if(k<bk){bk=k;best=all[i];}}
if(best)best.click();})()""")
        time.sleep(1.3)
        ai = str(J("""(function(){var w=document.querySelector('wujie-app');var all=w.shadowRoot.querySelectorAll('div,span');var ai=false;
for(var i=0;i<all.length;i++){var rc=all[i].getBoundingClientRect();if(rc.width<=0||rc.height<=0)continue;
 if((all[i].textContent||'').trim()==='含AI生成内容'&&all[i].querySelectorAll('*').length===0)ai=true;}return ''+ai;})()"""))
        if "true" not in ai:
            raise RuntimeError("ai failed")
        steps.append("ai")

        # 发表
        d3 = json.loads(J("""(function(){var w=document.querySelector('wujie-app');var bs=w.shadowRoot.querySelectorAll('button');
for(var i=0;i<bs.length;i++){var rc=bs[i].getBoundingClientRect();
 if(rc.width>0&&(bs[i].textContent||'').trim()==='发表'&&bs[i].offsetParent!==null){
  return JSON.stringify({x:rc.x+rc.width/2,y:rc.y+rc.height/2,w:window.innerWidth,h:window.innerHeight});}}return '{}';})()"""))
        if "x" not in d3:
            raise RuntimeError("publish button missing")
        bu.click_xy(round(d3["x"]/d3["w"]*1000), round(d3["y"]/d3["h"]*1000))
        jumped = False
        for i in range(10):
            time.sleep(3)
            try:
                if "post/list" in (bu.current_tab().get("url") or ""):
                    jumped = True
                    break
            except Exception:
                pass
        if not jumped:
            raise RuntimeError("publish did not jump to list (need manual list check before retry)")
        time.sleep(3)
        lst = str(J("""(function(){var w=document.querySelector('wujie-app');var root=(w&&w.shadowRoot)||document;var all=root.querySelectorAll('div,span');var s=[];
for(var i=0;i<all.length;i++){var t=(all[i].textContent||'').trim();
 if(/将于2026年\\s*1[12]月/.test(t)&&t.length<40){if(s.indexOf(t)<0)s.push(t);}}return s.join(' | ');})()"""))
        tgt_cn = "将于%s年%s月%02d日 %02d:00发表" % (y, int(mon), day, hour)
        if tgt_cn not in lst:
            raise RuntimeError("list verify failed: want " + tgt_cn + " got " + lst)
        steps.append("verified")
        return "OK " + label + " :: " + ",".join(steps)
    except Exception as e:
        return "FAIL " + label + " :: " + str(e) + " || done=" + ",".join(steps)
