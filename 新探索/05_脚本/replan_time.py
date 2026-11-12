# -*- coding: utf-8 -*-
"""发布时点统一改为 07:00 / 11:00 / 19:00，并同步改名成片/封面/配音

用法：
    python replan_time.py --week this     # 本周（会改文件）
    python replan_time.py --week next     # 下周（只改台账，未出片时自动跳过改名）
    python replan_time.py --week this --dry   # 只看会改什么，不动文件

命名规则：日期_HHMM_方式_主题_8s.mp4 ／ 同名 _封面.png ／ audio\日期_HHMM.mp3
"""
import argparse
import csv
import glob
import os

BASE = r"D:\work\副业\ai_-car\新探索"
WEEKS = {
    "this": {
        "sched": os.path.join(BASE, "02_参数库", "排期台账_本周.csv"),
        "out": os.path.join(BASE, "04_成片", "本周_2026-11-13至11-15"),
    },
    "next": {
        "sched": os.path.join(BASE, "02_参数库", "排期台账_下周.csv"),
        "out": os.path.join(BASE, "04_成片", "本周_2026-11-16至11-22"),
    },
}
TMAP = {"08:00": "07:00", "11:30": "11:00", "18:00": "19:00"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--week", choices=["this", "next"], default="this")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()

    cfg = WEEKS[a.week]
    sched, out = cfg["sched"], cfg["out"]
    cov, aud = os.path.join(out, "_封面"), os.path.join(out, "audio")

    rows = list(csv.DictReader(open(sched, encoding="utf-8-sig")))
    fields = list(rows[0].keys())
    changed = 0

    for r in rows:
        old = (r.get("时点") or "").strip()
        new = TMAP.get(old, old)
        if old != new:
            changed += 1
        r["时点"] = new
        ob = "%s_%s" % (r["日期"], old.replace(":", ""))
        nb = "%s_%s" % (r["日期"], new.replace(":", ""))
        way = (r.get("对比方式") or "X").strip()

        for f in sorted(glob.glob(os.path.join(out, ob + "_*_8s.mp4"))):
            theme = os.path.basename(f)[len(ob) + 1:-len("_8s.mp4")]
            newname = "%s_%s_%s_8s.mp4" % (nb, way, theme)
            dst = os.path.join(out, newname)
            r["视频文件名"] = newname
            if a.dry:
                print("  [dry] %s -> %s" % (os.path.basename(f), newname))
            elif os.path.normcase(f) != os.path.normcase(dst):
                os.replace(f, dst)
                print("  视频 -> %s" % newname)

        for f in sorted(glob.glob(os.path.join(cov, ob + "_*_封面.png"))):
            theme = os.path.basename(f)[len(ob) + 1:-len("_封面.png")]
            newname = "%s_%s_%s_封面.png" % (nb, way, theme)
            dst = os.path.join(cov, newname)
            if a.dry:
                print("  [dry] 封面 -> %s" % newname)
            elif os.path.normcase(f) != os.path.normcase(dst):
                os.replace(f, dst)
                print("  封面 -> %s" % newname)

        af = os.path.join(aud, ob + ".mp3")
        if os.path.exists(af) and not a.dry:
            os.replace(af, os.path.join(aud, nb + ".mp3"))

    if a.dry:
        print("[dry] 台账 %s 将改 %d 条时点，未写盘" % (sched, changed))
        return

    w = csv.DictWriter(open(sched, "w", encoding="utf-8-sig", newline=""), fieldnames=fields)
    w.writeheader()
    w.writerows(rows)
    print("台账 %s：%d 条，时点改动 %d 条（现口径 07:00 / 11:00 / 19:00）" % (sched, len(rows), changed))


if __name__ == "__main__":
    main()
