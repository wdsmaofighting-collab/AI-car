r"""配色试验：同一张 A 图，跑 4 版浅色底色

思路：用户嫌左右半屏分色不好看，改成"整页同底色 + 一条细分隔线"，
只靠底色质感（纯白/象牙/冷灰/极轻温差）区分，不再做左右换色。
"""
import os
import sys

from PIL import Image

sys.path.insert(0, r"D:\work\副业\ai_-car\新探索\05_脚本")
import make_vs_modes as M

ROOT = r"D:\work\副业\ai_-car\新探索\03_对比方案\配色试验"

TRIALS = [
    # 名称,            左底,      右底,      中线
    ("01_纯白细线",     "#FFFFFF", "#FFFFFF", "#E6E9EE"),
    ("02_象牙纸感",     "#FBFAF7", "#FBFAF7", "#E6E2D8"),
    ("03_浅冷灰",       "#F6F7F9", "#F6F7F9", "#DCE0E6"),
    ("04_极轻温差",     "#FCFCFD", "#FBF9F5", "#E8EAEE"),
]

M.load()

paths = []
for name, lc, rc, lk in TRIALS:
    M.THEMES["light"]["bg"] = lc          # 顶部渐变压回同一底色
    M.set_theme("light")
    M.SPLIT = (lc, rc, lk)
    M.OUT = os.path.join(ROOT, name)
    os.makedirs(M.OUT, exist_ok=True)
    M.mode_A()
    paths.append(os.path.join(M.OUT, "对比方式A_同价对位_豪越L_vs_瑞虎8PRO.png"))
    print("ok", name)

# 2×2 拼一张总览，方便一次看四版
cw, ch = 540, 960
sheet = Image.new("RGB", (cw * 2, ch * 2), "#FFFFFF")
for i, p in enumerate(paths):
    im = Image.open(p).convert("RGB").resize((cw, ch), Image.LANCZOS)
    sheet.paste(im, ((i % 2) * cw, (i // 2) * ch))
out = os.path.join(ROOT, "配色四版总览.png")
sheet.save(out)
print("总览", out)
