r"""深色主题预览：拿「方式 A 同价对位」的内容，套 4 套深色配色各出一张

深色底的两个额外处理：
  1. 车图下垫「柔光底座」（径向渐变椭圆），否则原图阴影的浅灰会在黑底上显脏
  2. 胶囊/分隔线整体提一档亮度，不然在纯黑上没有层次
用法：python make_dark_themes.py
输出：03_对比方案\深色版式预览\
"""
import importlib.util
import os

from PIL import Image, ImageFilter, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "make_vs_modes.py")
_spec = importlib.util.spec_from_file_location("mvm", SRC)
M = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(M)

OUT = os.path.join(M.OUT, "深色版式预览")


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


THEMES = [
    ("深色版式1_曜石黑金", {
        "bg": "#0B0D10", "ink": "#F2EFE7", "sub": "#8A8578", "line": "#262A30",
        "chip": "#1E232A", "chiptx": "#B5AFA2", "gold": "#D3AC66", "win": "#F0664C",
        "bar": "#282C33", "card": "#14171B", "boxcard": "#16191E",
        "glow": "#191E25", "halo": (78, 72, 60),
    }),
    ("深色版式2_深海蓝白", {
        "bg": "#080F1C", "ink": "#E6EEFA", "sub": "#7B8DAA", "line": "#1E2C40",
        "chip": "#16212F", "chiptx": "#93A6C2", "gold": "#7FA9E0", "win": "#FF6B6B",
        "bar": "#1E2B3E", "card": "#0E1725", "boxcard": "#101A29",
        "glow": "#101C2E", "halo": (58, 76, 110),
    }),
    ("深色版式3_墨绿米白", {
        "bg": "#0B1310", "ink": "#ECF0E8", "sub": "#7F8C79", "line": "#1D2A23",
        "chip": "#16211B", "chiptx": "#A2B29D", "gold": "#92BE9E", "win": "#E2654F",
        "bar": "#1F2A24", "card": "#0F1A16", "boxcard": "#111D18",
        "glow": "#121E18", "halo": (64, 78, 68),
    }),
    ("深色版式4_石墨橙", {
        "bg": "#121212", "ink": "#F2F2F2", "sub": "#8C8C8C", "line": "#272727",
        "chip": "#1E1E1E", "chiptx": "#AEAEAE", "gold": "#FF8A3D", "win": "#FF5A47",
        "bar": "#2A2A2A", "card": "#171717", "boxcard": "#191919",
        "glow": "#1C1C1C", "halo": (74, 74, 74),
    }),
]

GLOWC = (25, 30, 37)
HALO = (78, 72, 60)


def apply(th):
    M.BG = rgb(th["bg"])
    M.INK = rgb(th["ink"])
    M.SUB = rgb(th["sub"])
    M.LINE = rgb(th["line"])
    M.CHIP = rgb(th["chip"])
    M.CHIPTX = rgb(th["chiptx"])
    M.GOLD = rgb(th["gold"])
    M.WIN = rgb(th["win"])
    M.BAR = rgb(th["bar"])
    M.CARD = rgb(th["card"])
    M.BOXCARD = rgb(th["boxcard"])
    global GLOWC, HALO
    GLOWC = rgb(th["glow"])
    HALO = th["halo"]


def glow(im, cx, cy, rw, rh, color):
    g = ImageOps.invert(Image.radial_gradient("L")).resize((rw, rh), Image.LANCZOS)
    layer = Image.new("RGBA", (rw, rh), color + (255,))
    im.paste(layer, (int(cx - rw / 2), int(cy - rh / 2)), g)


def put_car(im, item, cx, halo, top=250, size=470):
    """贴车图：先贴一圈柔和外发光，再把车压上去——深灰车在纯黑底上不发光会糊住"""
    p = os.path.join(M.IMGS, item.get("file") or "")
    if not os.path.exists(p):
        return
    car = Image.open(p).convert("RGBA")
    car.thumbnail((size, 300), Image.LANCZOS)
    a = car.getchannel("A")
    ring = a.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(10))
    ring = ring.point(lambda v: int(v * 0.6))
    layer = Image.new("RGBA", car.size, halo + (255,))
    x = int(cx - car.width / 2)
    y = int(top + (300 - car.height) / 2)
    im.paste(layer, (x, y), ring)
    im.paste(car, (x, y), car)


def draw_A(path):
    a = M.load_car("吉利豪越L", "2026款", "美满 6座")
    b = M.load_car("奇瑞瑞虎8PRO", "2026款", "虎款 鲲鹏1.6T 自动尊贵型")
    spec = [
        ("车身尺寸", M.dims_str, lambda r: M.num((r.get("长*宽*高(mm)") or "").split("*")[0]), "max"),
        ("轴距", lambda r: (r.get("轴距(mm)") or "") + "mm", lambda r: M.num(r.get("轴距(mm)")), "max"),
        ("座位", lambda r: (r.get("座位数(个)") or "") + "座", lambda r: M.num(r.get("座位数(个)")), "max"),
        ("动力", M.power_str, M.hp, "max"),
        ("变速箱", lambda r: r.get("变速箱") or "", None, None),
        ("油耗", M.fuel, lambda r: M.num(r.get("WLTC综合油耗(L/100km)")), "min"),
        ("后备厢", M.boot, lambda r: M.num(r.get("后备厢容积(L)")), "max"),
        ("中控屏", M.screen, lambda r: M.num(r.get("中控屏幕尺寸")), "max"),
        ("整备质量", lambda r: (r.get("整备质量(kg)") or "") + "kg", None, None),
        ("质保", M.warranty, lambda r: M.num(M.warranty(r)), "max"),
    ]
    items, wa, wb, tie = M.build_items(a["raw"], b["raw"], spec)
    im, d = M.new_canvas()
    M.head(d, "对比方式 A · 同价对位", "同价 11.99 万，差在哪一项？",
           "两个都是 11.99 万，一台 6 座中型、一台 5 座大空间")
    glow(im, 270, 500, 660, 320, GLOWC)
    glow(im, 810, 500, 660, 320, GLOWC)
    put_car(im, a, 270, HALO)
    put_car(im, b, 810, HALO)
    y = M.name_block(d, a, b, 566)
    y = M.table(d, items, y)
    y = M.verdict(d, y, a["name"], b["name"], wa, wb, tie)
    M.cta(d, y, "同样的钱，你买大的还是买强的？评论区说说")
    im.save(path)
    return len(items), wa, wb, tie


def main():
    M.load()
    os.makedirs(OUT, exist_ok=True)
    for name, th in THEMES:
        apply(th)
        p = os.path.join(OUT, name + "_同价对位.png")
        print("  %s  %s" % (name, draw_A(p)))
    print("输出目录：" + OUT)


if __name__ == "__main__":
    main()
