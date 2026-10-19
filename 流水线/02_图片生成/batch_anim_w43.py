# -*- coding: utf-8 -*-
"""W43 下午档（18:00）7 条榜单 → 逐行弹入动画视频 批量生成
数据：复用 generate.py 的 build_rows 从懂车帝接口实时拉取（绝不编造）
用法: python3 batch_anim_w43.py
"""
import json, os, subprocess, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
import generate  # noqa: E402

W43_PLAN = os.path.join(os.path.dirname(ROOT), "周交付物/2026-W43_汇总/1_数据计划/plan.json")
OUT_DIR = os.path.join(ROOT, "anim_demo", "data")
os.makedirs(OUT_DIR, exist_ok=True)
BGM = os.path.join(ROOT, "../03_剪映成片/tmp/bgm.aac")

# 7 条下午档：文件名 -> (短标题, 副标题)
EVENINGS = {
    "W43_D01_MPV榜": ("9月MPV车型销量榜", "2026年9月 · 全国零售量"),
    "W43_D02_纯电年度榜": ("2026年销量总榜", "2026年累计 · 全国零售量"),
    "W43_D03_SUV总榜": ("9月SUV车型销量榜", "2026年9月 · 全国零售量"),
    "W43_D04_15-20万轿车榜": ("15到20万轿车销量榜", "2026年9月 · 全国零售量"),
    "W43_D05_问界榜": ("问界9月销量榜", "2026年9月 · 全国零售量"),
    "W43_D06_吉利银河榜": ("吉利银河9月销量榜", "2026年9月 · 全国零售量"),
    "W43_D07_黑马车型榜": ("9月销量黑马榜", "2026年9月 · 零售量环比排名"),
}

def to_anim(r):
    return {"rank": r.get("rank"), "series_name": r.get("series_name"),
            "brand_name": r.get("brand_name"), "count": r.get("count"),
            "last_rank": r.get("last_rank"), "image": r.get("image"),
            "climb": r.get("climb"), "orig_rank": r.get("orig_rank")}

def main():
    plan = json.load(open(W43_PLAN, encoding="utf-8"))
    month = plan["month"]
    slots = [s for s in plan["slots"] if s.get("publish") == "evening"
             and s.get("day") in ("D01", "D02", "D03", "D04", "D05", "D06", "D07")]
    print(f"待生成 {len(slots)} 条，数据月份 {month}")
    for s in slots:
        file = s["file"]
        title, subtitle = EVENINGS[file]
        rows = generate.build_rows(s, month)
        if not rows:
            print(f"[跳过] {file} 无数据")
            continue
        # 动画榜只展示前 N（黑马/品牌战报保持原数量；普通榜最多 10）
        n = len(rows)
        print(f"[OK] {file}：{n} 行，冠军 {rows[0]['series_name']} {rows[0]['count']} 台")
        data = [to_anim(r) for r in rows]
        jp = os.path.join(OUT_DIR, file + ".json")
        json.dump(data, open(jp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        # 生成动画视频
        cmd = ["python3", os.path.join(ROOT, "rank_anim_video.py"),
               "--json", jp, "--title", title, "--subtitle", subtitle,
               "--rows", str(n), "--bgm", BGM, "--out", file + "_9s_anim.mp4"]
        r = subprocess.run(cmd, capture_output=True, text=True)
        tail = [l for l in r.stdout.splitlines() if l][-1:]
        print("   ", "OK" if r.returncode == 0 else "FAIL", " ".join(tail))
    print("全部完成，成片在 anim_demo/*_9s_anim.mp4")

if __name__ == "__main__":
    main()
