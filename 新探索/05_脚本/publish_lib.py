# -*- coding: utf-8 -*-
"""视频号单条定时发布流程（2026-11-14 实测通过，配合 aha_browser_use 使用）。

调用方式（在 computer_use_tool 的 bu cell 内）：
    import aha_browser_use as bu, csv, os, json, time, re
    OUT = r"D:\\work\\副业\\ai_-car\\新探索\\04_成片\\下周_2026-11-16至11-22"
    def J(s): return bu.js(s)
    exec(open(r"D:\\work\\副业\\ai_-car\\新探索\\05_脚本\\publish_lib.py", encoding="utf-8").read())
    for rec in todo:
        print(do_one(rec))

rec 为台账一行，需含：日期、时点、短标题、描述、视频文件名。
依赖：cell 内已定义 bu、J、OUT、json、time、re、os。
"""

import json
import os

JS_DATE = """(function(){var w=document.querySelector('wujie-app');var root=w.shadowRoot;
function fire(e){['pointerdown','mousedown','pointerup','mouseup','click'].forEach(function(k){
 try{e.dispatchEvent(new PointerEvent(k,{bubbles:true,cancelable:true,composed:true,pointerType:'mouse',button:0}));}
 catch(x){e.dispatchEvent(new MouseEvent(k,{bubbles:true,cancelable:true,composed:true,button:0}));}});}
var as=root.querySelectorAll('a');var cnt=0;var t=-1;
for(var i=0;i<as.length;i++){var x=(as[i].textContent||'').trim();if(/^\\d{1,2}$/.test(x)){cnt++;if(cnt===__D__){t=i;break;}}}
if(t<0)return 'no';fire(as[t]);return 'ok';})()"""

JS_SMALL = """(function(){var w=document.querySelector('wujie-app');var root=w.shadowRoot;
function fire(e){['pointerdown','mousedown','pointerup','mouseup','click'].forEach(function(k){
 try{e.dispatchEvent(new PointerEvent(k,{bubbles:true,cancelable:true,composed:true,pointerType:'mouse',button:0}));}
 catch(x){e.dispatchEvent(new MouseEvent(k,{bubbles:true,cancelable:true,composed:true,button:0}));}});}
var ins=root.querySelectorAll('input');var s=null;
for(var i=0;i<ins.length;i++){if(/^\\d{2}:\\d{2}/.test(ins[i].value))s=ins[i];}
if(!s)return 'no';s.focus();fire(s);return 'ok';})()"""

JS_LI = """(function(){var w=document.querySelector('wujie-app');var root=w.shadowRoot;
var ols=root.querySelectorAll('ol');var lis=ols[0].querySelectorAll('li');var t=lis[__H__];
t.scrollIntoView({block:'center'});var rc=t.getBoundingClientRect();
return JSON.stringify({x:rc.x+rc.width/2,y:rc.y+rc.height/2,w:window.innerWidth,h:window.innerHeight});})()"""

JS_STATE = """(function(){var w=document.querySelector('wujie-app');var root=w.shadowRoot;
var ins=root.querySelectorAll('input');var big='';
for(var i=0;i<ins.length;i++){if((ins[i].value||'').indexOf('2026-')===0)big=ins[i].value;}
var ols=root.querySelectorAll('ol');var sel=[];
for(var i=0;i<ols.length;i++){var lis=ols[i].querySelectorAll('li');
 for(var j=0;j<lis.length;j++){if((lis[j].className||'').indexOf('selected')>=0){sel.push(lis.length+':'+j);break;}}}
return 'big='+big+' sel='+sel.join(',');})()"""

JS_AI_PICK = """(function(){var w=document.querySelector('wujie-app');var root=w.shadowRoot;
var all=root.querySelectorAll('div,span,li');var best=null;var bk=999;
for(var i=0;i<all.length;i++){var rc=all[i].getBoundingClientRect();if(rc.width<=0||rc.height<=0)continue;
 if((all[i].textContent||'').trim()!=='含AI生成内容')continue;
 var k=all[i].querySelectorAll('*').length;if(k<bk){bk=k;best=all[i];}}
if(!best)return 'nofind';best.click();return 'ok';})()"""

JS_SCHED = """(function(){var w=document.querySelector('wujie-app');var root=(w&&w.shadowRoot)||document;var all=root.querySelectorAll('div');var s=[];
for(var i=0;i<all.length;i++){var t=(all[i].textContent||'').trim();
 if(t.indexOf('将于2026年11月')===0&&t.length<40){if(s.indexOf(t)<0)s.push(t);}}
return s.slice(0,3).join(' | ');})()"""


def _set_title(txt):
    return J("(function(){var w=document.querySelector('wujie-app');var root=w.shadowRoot;var ins=root.querySelectorAll('input');var t=null;"
             "for(var i=0;i<ins.length;i++){if((ins[i].placeholder||'').indexOf('短标题')>=0){t=ins[i];break;}}"
             "if(!t)return 'no';"
             "var st=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;st.call(t," + json.dumps(txt, ensure_ascii=False) + ");"
             "t.dispatchEvent(new Event('input',{bubbles:true}));t.dispatchEvent(new Event('change',{bubbles:true}));return 'ok';})()")


def _preflight_gate(rec):
    """上传前闸门：读 <OUT>/_preflight.json，判红的条目一律不发。
    没有预检结果文件也拒绝 —— 宁可漏发，不发灰缩略图。
    """
    p = os.path.join(OUT, "_preflight.json")
    if not os.path.exists(p):
        return "缺少 _preflight.json，先跑 05_脚本\\preflight.py"
    try:
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        return "预检文件读取失败：%s" % e
    if not data.get("frame_checked", True):
        return "预检是用 --no-frame 跑的，首帧没验，不能当放行依据"
    k = "%s_%s" % (rec["日期"], rec["时点"].replace(":", ""))
    it = (data.get("items") or {}).get(k)
    if it is None:
        return "%s 不在预检清单里（台账与成片目录对不上）" % k
    if it.get("ok"):
        return ""
    return "%s 预检未过：%s" % (k, "；".join(it.get("fails") or ["未知原因"]))


def do_one(rec):
    """发布一条并核验列表时间。返回 OK/FAIL + 各步状态。"""
    gate = _preflight_gate(rec)
    if gate:
        return "FAIL(preflight) " + gate
    label = rec["日期"] + " " + rec["时点"]
    day = int(rec["日期"][-2:]); hour = int(rec["时点"].split(":")[0])
    steps = []
    try:
        bu.resync()
        bu.navigate("https://channels.weixin.qq.com/platform/post/create")
        bu.wait_for_load(timeout=25)
        time.sleep(3.5)
        for i in range(8):
            s = J("(function(){var w=document.querySelector('wujie-app');if(!w||!w.shadowRoot)return 'no';return 'f='+w.shadowRoot.querySelectorAll('input[type=file]').length;})()")
            if "f=1" in str(s):
                break
            time.sleep(3)

        # 上传：把 shadow 里的 file input 挂到 body 再交给 bu
        J("(function(){var w=document.querySelector('wujie-app');var root=w.shadowRoot;var inp=root.querySelector('input[type=file]');document.body.appendChild(inp);inp.id='jy-up';inp.style.cssText='position:fixed;left:0;top:0;width:10px;height:10px;opacity:0';return 'ok';})()")
        bu.upload_file("#jy-up", os.path.join(OUT, rec["视频文件名"]))
        okv = False
        for i in range(14):
            time.sleep(7)
            n = J("(function(){var w=document.querySelector('wujie-app');var root=(w&&w.shadowRoot)||document;return 'v='+root.querySelectorAll('video').length;})()")
            if "v=0" not in str(n):
                okv = True
                break
        if not okv:
            raise RuntimeError("upload timeout")
        steps.append("upload")

        if "ok" not in str(_set_title(rec["短标题"])):
            raise RuntimeError("title set failed")
        steps.append("title")

        snap = str(bu.snapshot(within="viewport", view="interactive", max_chars=2400))
        m = re.search(r'(n\d+)\s+box "添加描述" \[edit\]', snap)
        if not m:
            raise RuntimeError("desc ref missing")
        bu.click(m.group(1))
        time.sleep(1.2)
        J("(function(){document.execCommand('insertText',false," + json.dumps(rec["描述"], ensure_ascii=False) + ");return 'ok';})()")
        time.sleep(0.8)
        steps.append("desc")

        # 定时：大框(日历) -> 小框(时分两列) -> li(scrollIntoView 后取 rect) -> click_xy
        J("(function(){var w=document.querySelector('wujie-app');var rs=w.shadowRoot.querySelectorAll('input[type=radio]');rs[1].click();return 'ok';})()")
        time.sleep(1.2)
        d = json.loads(J("""(function(){var w=document.querySelector('wujie-app');var root=w.shadowRoot;var ins=root.querySelectorAll('input');var big=null;
for(var i=0;i<ins.length;i++){if((ins[i].value||'').indexOf('2026-')===0){big=ins[i];break;}}
if(!big)return '{}';big.scrollIntoView({block:'center'});var rc=big.getBoundingClientRect();
return JSON.stringify({x:rc.x+rc.width/2,y:rc.y+rc.height/2,w:window.innerWidth,h:window.innerHeight});})()"""))
        bu.click_xy(round(d["x"] / d["w"] * 1000), round(d["y"] / d["h"] * 1000))
        time.sleep(1.3)
        if "ok" not in str(J(JS_DATE.replace("__D__", str(7 + day)))):
            raise RuntimeError("calendar click failed")
        time.sleep(1.3)
        if "ok" not in str(J(JS_SMALL)):
            raise RuntimeError("hh:mm input missing")
        time.sleep(1.8)
        d2 = json.loads(J(JS_LI.replace("__H__", str(hour))))
        bu.click_xy(round(d2["x"] / d2["w"] * 1000), round(d2["y"] / d2["h"] * 1000))
        time.sleep(1.8)
        st = str(J(JS_STATE))
        tgt = "2026-11-%02d %02d:00" % (day, hour)
        if tgt not in st:
            raise RuntimeError("time mismatch: " + st)
        steps.append("time=" + tgt)

        # 原创：勾选 -> 协议 -> (656,626) 声明原创
        J("(function(){var w=document.querySelector('wujie-app');var cs=w.shadowRoot.querySelectorAll('input[type=checkbox]');cs[0].click();return 'ok';})()")
        time.sleep(2)
        J("""(function(){var w=document.querySelector('wujie-app');var cs=w.shadowRoot.querySelectorAll('input[type=checkbox]');
for(var i=1;i<cs.length;i++){var rc=cs[i].getBoundingClientRect();if(rc.width>0&&rc.height>0){cs[i].click();return 'ok';}}
return 'nodlg';})()""")
        time.sleep(1.4)
        # 按钮坐标不硬编码：窗口宽度会变（1342/916），一律按当前 viewport 归一化现算
        ob = json.loads(J("""(function(){var w=document.querySelector('wujie-app');var root=w.shadowRoot;
var all=root.querySelectorAll('button,div,span');var bt=null;var by=-1;
for(var i=0;i<all.length;i++){var e=all[i];var rc=e.getBoundingClientRect();
 if(rc.width<100||rc.height<30||rc.height>70||e.offsetParent===null)continue;
 if((e.textContent||'').trim()!=='声明原创')continue;
 if(rc.y>by){by=rc.y;bt=e;}}
if(!bt)return '{}';var rc=bt.getBoundingClientRect();
return JSON.stringify({x:rc.x+rc.width/2,y:rc.y+rc.height/2,w:window.innerWidth,h:window.innerHeight});})()"""))
        if "x" not in ob:
            raise RuntimeError("original dialog button missing")
        bu.click_xy(round(ob["x"] / ob["w"] * 1000), round(ob["y"] / ob["h"] * 1000))
        time.sleep(1.6)
        org = str(J("""(function(){var w=document.querySelector('wujie-app');var root=w.shadowRoot;var cs=root.querySelectorAll('input[type=checkbox]');
var dlg=false;var all=root.querySelectorAll('div,span');
for(var i=0;i<all.length;i++){var rc=all[i].getBoundingClientRect();
 if(rc.width>0&&rc.height>0&&(all[i].textContent||'').trim()==='原创权益')dlg=true;}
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
        J(JS_AI_PICK)
        time.sleep(1.3)
        ai = str(J("""(function(){var w=document.querySelector('wujie-app');var root=w.shadowRoot;var all=root.querySelectorAll('div,span');var ai=false;
for(var i=0;i<all.length;i++){var rc=all[i].getBoundingClientRect();if(rc.width<=0||rc.height<=0)continue;
 if((all[i].textContent||'').trim()==='含AI生成内容'&&all[i].querySelectorAll('*').length===0)ai=true;}
return ''+ai;})()"""))
        if "true" not in ai:
            raise RuntimeError("ai failed")
        steps.append("ai")

        # 发表
        d3 = json.loads(J("""(function(){var w=document.querySelector('wujie-app');var bs=w.shadowRoot.querySelectorAll('button');
for(var i=0;i<bs.length;i++){var rc=bs[i].getBoundingClientRect();
 if(rc.width>0&&(bs[i].textContent||'').trim()==='发表'&&bs[i].offsetParent!==null){
  return JSON.stringify({x:rc.x+rc.width/2,y:rc.y+rc.height/2,w:window.innerWidth,h:window.innerHeight});}}
return '{}';})()"""))
        if "x" not in d3:
            raise RuntimeError("publish button missing")
        bu.click_xy(round(d3["x"] / d3["w"] * 1000), round(d3["y"] / d3["h"] * 1000))
        # 发表后轮询跳转，避免固定 sleep 造成误判/卡死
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
        lst = str(J(JS_SCHED))
        tgt_cn = "将于2026年11月%02d日 %02d:00发表" % (day, hour)
        if tgt_cn not in lst:
            raise RuntimeError("list verify failed: want " + tgt_cn + " got " + lst)
        steps.append("verified")
        return "OK " + label + " :: " + ",".join(steps)
    except Exception as e:
        return "FAIL " + label + " :: " + str(e) + " || done=" + ",".join(steps)
