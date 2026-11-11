r"""配色试验 第5版：白底 + 车图区左右两块浅面板（替代半屏分色）"""
import os
import sys

from PIL import Image

sys.path.insert(0, r"D:\work\副业\ai_-car\新探索\05_脚本")
import make_vs_modes as M

ROOT = r"D:\work\副业\ai_-car\新探索\03_对比方案\配色试验"

# 第 5 版：纯白底 + #F3F5F8 面板
M.THEMES["light"]["bg"] = "#FFFFFF"
M.set_theme("light")
M.SPLIT = None
M.PANEL_FILL = "#F3F5F8"
M.OUT = os.path.join(ROOT, "05_白底面板")
os.makedirs(M.OUT, exist_ok=True)
M.load()
M.mode_A()
p5 = os.path.join(M.OUT, "对比方式A_同价对位_豪越L_vs_瑞虎8PRO.png")

# 第 6 版：象牙底 + 白面板（卡比底亮，反向对比）
M.THEMES["light"]["bg"] = "#F4F2ED"
M.set_theme("light")
M.SPLIT = None
M.PANEL_FILL = "#FFFFFF"
M.OUT = os.path.join(ROOT, "06_象牙白卡")
os.makedirs(M.OUT, exist_ok=True)
M.mode_A()
p6 = os.path.join(M.OUT, "对比方式A_同价对位_豪越L_vs_瑞虎8PRO.png")

# 旧分色版（第 3 档）留作对照
old = r"D:\work\副业\ai_-car\新探索\03_对比方案\浅色定版\对比方式A_同价对位_豪越L_vs_瑞虎8PRO.png"

# 三版并排对比条
cw, ch = 360, 640
sheet = Image.new("RGB", (cw * 3, ch), "#FFFFFF")
for i, p in enumerate([old, p5, p6]):
    im = Image.open(p).convert("RGB").resize((cw, ch), Image.LANCZOS)
    sheet.paste(im, (i * cw, 0))
out = os.path.join(ROOT, "三版对照_分色vs面板.png")
sheet.save(out)
print("done", p5, p6, out, sep="\n")
