# -*- coding: utf-8 -*-
"""W46 批量出图：按 plan.json 拉数 → 渲染 → 抽帧，配色按 5 套模板均衡分配（相邻不同色）

用法：
  python batch_w46.py --dry           # 只做数据体检（条数是否 ≥5）
  python batch_w46.py                 # 全量：拉数 + 渲染 8.5s + 抽帧 PNG
  python batch_w46.py --only 1,2      # 只跑指定序号
"""
import argparse, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "01_数据拉取"))
import fetch_topic as ft  # noqa: E402

PY = sys.executable
FFMPEG = r"C:\ffmpeg\bin\ffmpeg.exe"
PLAN = os.path.join(HERE, "weeks", "2026-W46", "plan.json")
DEMO = os.path.join(HERE, "anim_demo")
DATA = os.path.join(ROOT, "01_数据拉取", "data")

# 5 套配色均衡分配（14 条 = purple3 / blackgold3 / ocean3 / jade3 / wine2），相邻必不同
THEME_CYCLE = ["purple", "blackgold", "ocean", "jade", "wine"]

_cache = {}


def load_window(slot):
    """返回该 slot 的候选行 + 窗口标签"""
    en = ft.ENERGY[slot["energy"]]
    lt = ft.LEVEL_SERVER[slot["level"]] if slot.get("level") else None
    if slot["time"] == "ytd":
        key = ("ytd", en, lt)
        if key not in _cache:
            _cache[key] = ft.merge_ytd(int(slot.get("month", "2026")[:4]), en, lt)
        agg, used = _cache[key]
        last = int(used[-1][4:]) if used else 9
        return list(agg.values()), "2026年1-%d月 · 全国零售量" % last
    key = ("6m", en, lt)
    if key not in _cache:
        _cache[key] = ft.fetch(500, en, lt)
    return list(_cache[key]), "最近6个月 · 全国零售量"


def pick(slot):
    rows, sub = load_window(slot)
    if slot.get("level"):
        lo, hi = ft.LEVEL[slot["level"]]
        rows = [r for r in rows if r.get("outter_detail_type") is not None and lo <= r["outter_detail_type"] <= hi]
    if slot.get("price_band"):
        lo, hi = ft.PRICE[slot["price_band"]]
        rows = [r for r in rows if r.get("min_price") and lo <= r["min_price"] < hi]
    if slot.get("brand_name"):
        rows = [r for r in rows if slot["brand_name"] in (r.get("brand_name") or "")]
    rows.sort(key=lambda r: -r["count"])
    top = rows[:10]
    total = sum(r["count"] for r in top)
    for i, r in enumerate(top, 1):
        r["rank"] = r["orig_rank"] = i
        r["last_rank"] = 0
        r["climb"] = None
        r["share"] = round(r["count"] / total * 100, 1) if total else 0
    return top, sub


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--only", default="")
    a = ap.parse_args()

    slots = json.load(open(PLAN, encoding="utf-8"))["slots"]
    only = [int(x) for x in a.only.split(",")] if a.only else list(range(1, len(slots) + 1))
    report = []

    for idx, slot in enumerate(slots, 1):
        if idx not in only:
            continue
        top, sub = pick(slot)
        theme = THEME_CYCLE[(idx - 1) % len(THEME_CYCLE)]
        if theme == THEME_CYCLE[(idx - 2) % len(THEME_CYCLE)]:
            theme = THEME_CYCLE[(idx) % len(THEME_CYCLE)]
        ok = len(top) >= 5
        print("\n[%02d] %s %s · %s" % (idx, slot["date"], slot["publish"], slot["kind"]))
        print("     配色=%s 窗口=%s 有效条数=%d %s" % (theme, sub, len(top), "" if ok else "⚠️不足5条"))
        for r in top[:3]:
            print("       %d. %-16s %9s %4.1f%%" % (r["rank"], r["series_name"], format(r["count"], ","), r["share"]))
        report.append((idx, slot["file"], len(top), ok))

        if a.dry:
            continue
        if not ok:
            print("      ⚠️ 跳过渲染（铁律3）")
            continue

        jp = os.path.join(DATA, "%s.json" % slot["file"])
        json.dump(top, open(jp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        title = slot["kind"].replace(" ", "") + "榜"
        mp4 = os.path.join(DEMO, "%s_8.5s.mp4" % slot["file"])
        cmd = [PY, os.path.join(HERE, "rank_anim_video.py"), "--json", jp,
               "--title", title, "--subtitle", sub, "--rows", "10", "--seconds", "8.5",
               "--theme", theme, "--out", mp4, "--col5", "占比",
               "--legend", "占比＝该车型占前10名合计销量的比例"]
        r = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True, encoding="utf-8")
        if r.returncode != 0:
            print("      渲染失败：%s" % (r.stderr or r.stdout)[-200:])
            continue
        png = os.path.join(DEMO, "%s_预览.png" % slot["file"])
        subprocess.run([FFMPEG, "-y", "-ss", "7.8", "-i", mp4, "-frames:v", "1", "-update", "1", png],
                       capture_output=True)
        print("      ✓ %s" % os.path.basename(png))

    print("\n=== 汇总 ===")
    for idx, f, n, ok in report:
        print("  %02d %-30s %2d 条 %s" % (idx, f, n, "✓" if ok else "✗ 需换题"))
    bad = [x[0] for x in report if not x[3]]
    print("需换题序号:", bad if bad else "无")


if __name__ == "__main__":
    main()
