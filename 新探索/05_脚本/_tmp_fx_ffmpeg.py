# -*- coding: utf-8 -*-
"""动效对比样片 #1-#8：同一张图，纯 ffmpeg，不花模型额度"""
import os
import subprocess

BASE = r"D:\work\副业\ai_-car\新探索"
IMG = os.path.join(BASE, "03_对比方案", "本周_2026-11-13至11-15",
                   "11-13_0800_A_大众朗逸vs日产轩逸.png")
OUT = os.path.join(BASE, "04_成片", "_动效对比")
FF = r"C:\ffmpeg\bin\ffmpeg.exe"
FPS, DUR = 30, 6
N = FPS * DUR

os.makedirs(OUT, exist_ok=True)

# 统一先放大 1.5% 再做动效，避免任何一处露边或裁掉水印
PRE = "scale=1100:1956:flags=lanczos"
ZP = "zoompan=d=%d:s=1080x1920:fps=%d" % (N, FPS)

CASES = [
    ("fx01_极慢推近", PRE + ",zoompan=z='min(zoom+0.00006,1.010)':d=%d:"
                      "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=%d" % (N, FPS), 20),
    ("fx02_呼吸缩放", PRE + ",zoompan=z='1.010+0.008*sin(2*PI*on/%d)':d=%d:"
                      "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=%d" % (N, N, FPS), 20),
    ("fx03_上下缓移", PRE + ",zoompan=z='1.020':d=%d:"
                      "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)+42*sin(2*PI*on/%d)':s=1080x1920:fps=%d" % (N, N, FPS), 20),
    ("fx04_渐亮开场", PRE + ",zoompan=z='1.006':d=%d:"
                      "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=%d,fade=in:0:18" % (N, FPS), 20),
    ("fx05_灰彩渐变", PRE + ",zoompan=z='1.006':d=%d:"
                      "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=%d,"
                      "eq=eval=frame:saturation='min(1,max(0.05,0.05+n/36))'" % (N, FPS), 20),
    ("fx06_胶片颗粒", PRE + ",zoompan=z='1.006':d=%d:"
                      "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=%d,"
                      "noise=alls=5:allf=t" % (N, FPS), 28),
    ("fx07_暗角收拢", PRE + ",zoompan=z='1.006':d=%d:"
                      "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=%d,"
                      "vignette=PI/4.2" % (N, FPS), 20),
]

ok, fail = 0, []
for name, vf, crf in CASES:
    out = os.path.join(OUT, name + ".mp4")
    cmd = [FF, "-y", "-v", "error", "-loop", "1", "-framerate", str(FPS), "-i", IMG,
           "-vf", vf + ",format=yuv420p", "-t", str(DUR),
           "-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-r", str(FPS),
           "-movflags", "+faststart", out]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode == 0 and os.path.exists(out):
        print("  OK %-14s %.1fKB" % (name, os.path.getsize(out) / 1024))
        ok += 1
    else:
        print("  FAIL %-14s %s" % (name, (r.stderr or "")[-260:]))
        fail.append(name)

# fx08 光带横扫：白条从左扫到右，4 秒走完
out8 = os.path.join(OUT, "fx08_光带横扫.mp4")
fc = ("[0:v]%s,zoompan=z='1.006':d=%d:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
      ":s=1080x1920:fps=%d,format=yuv420p[bg];"
      "color=white:s=260x1920:r=%d,format=rgba,colorchannelmixer=aa=0.30[band];"
      "[bg][band]overlay=x='-260+(1080+520)*n/120':y=0:shortest=1,format=yuv420p"
      % (PRE, N, FPS, FPS))
cmd = [FF, "-y", "-v", "error", "-loop", "1", "-framerate", str(FPS), "-i", IMG,
       "-filter_complex", fc, "-t", str(DUR),
       "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-r", str(FPS),
       "-movflags", "+faststart", out8]
r = subprocess.run(cmd, capture_output=True, text=True)
if r.returncode == 0 and os.path.exists(out8):
    print("  OK fx08_光带横扫   %.1fKB" % (os.path.getsize(out8) / 1024))
    ok += 1
else:
    print("  FAIL fx08_光带横扫  %s" % ((r.stderr or "")[-260:]))
    fail.append("fx08")

print("ffmpeg 动效 %d 成功，%d 失败 %s" % (ok, len(fail), fail))
