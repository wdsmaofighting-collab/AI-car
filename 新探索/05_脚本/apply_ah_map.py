# -*- coding: utf-8 -*-
"""人工核对后的 ah_id 修正表 + 应用脚本（长期有效）

用法：python apply_ah_map.py
作用：把 ah_id_map.csv 里自动匹配错的行改成人工确认的值，并打上 hit=manual 标记
"""
import csv
import os

BASE = r"D:\work\副业\ai_-car\新探索"
MAP = os.path.join(BASE, "02_参数库", "原始", "ah_id_map.csv")

# ---------- 一、比亚迪 49 条（同页多动力已合并，id 经品牌树逐条核对）----------
BYD = {
    "海豚": ("海豚", 6139, ""),
    "海鸥": ("海鸥", 6762, ""),
    "秦PLUS DM": ("秦PLUS", 5964, "同页含DM-i与EV档"),
    "海豹05DM": ("海豹05 DM-i", 7981, ""),
    "秦PLUS EV": ("秦PLUS", 5964, "同页含DM-i与EV档"),
    "驱逐舰05": ("驱逐舰05", 6337, ""),
    "秦EV": ("秦新能源", 2761, "待核:可能为营运版秦EV"),
    "比亚迪e3": ("比亚迪e3", 5371, ""),
    "海豹06DM": ("海豹06", 7588, "同页含DM-i"),
    "秦L DM": ("秦L", 7578, ""),
    "海豹06EV": ("海豹06", 7588, ""),
    "秦L EV": ("秦L", 7578, ""),
    "海豹06GT": ("海豹06GT", 7694, ""),
    "比亚迪e7": ("比亚迪e7", 8015, ""),
    "海豹06DM旅行版": ("海豹06 DM-i旅行版", 8201, ""),
    "秦MAX EV": ("秦MAX", 8463, ""),
    "秦MAX DM": ("秦MAX", 8463, ""),
    "海豹": ("海豹", 6394, "待核:汽车之家已停售state=40"),
    "汉EV": ("汉", 5499, "同页含EV与DM-i"),
    "汉DM": ("汉", 5499, "同页含EV与DM-i"),
    "海豹08EV": ("海豹08", 8485, ""),
    "海豹07DM": ("海豹07", 7822, ""),
    "汉L EV": ("汉L", 7859, ""),
    "汉L DM": ("汉L", 7859, ""),
    "海豹07EV": ("海豹07", 7822, ""),
    "海豹08DM": ("海豹08", 8485, ""),
    "比亚迪e9": ("比亚迪e9", 5955, ""),
    "大汉EV": ("大汉", 8517, ""),
    "元UP": ("元UP", 7538, ""),
    "宋Pro DM": ("宋Pro新能源", 5279, ""),
    "元PLUS": ("元PLUS", 6298, ""),
    "海狮05EV": ("海狮05 EV", 7982, ""),
    "海狮05DM": ("海狮05 DM-i", 7807, ""),
    "海狮06EV": ("海狮06", 8087, ""),
    "海狮06DM": ("海狮06", 8087, ""),
    "宋L DM": ("宋L DM-i", 7815, ""),
    "宋Ultra EV": ("宋Ultra", 8511, ""),
    "宋Ultra DM": ("宋Ultra", 8511, ""),
    "唐DM": ("唐新能源", 3430, ""),
    "海狮07EV": ("海狮07 EV", 6851, "待核:汽车之家已停售state=40"),
    "宋L EV": ("宋L EV", 7220, ""),
    "唐L DM": ("唐L", 8005, ""),
    "唐L EV": ("唐L", 8005, ""),
    "海狮08EV": ("海狮08", 8484, ""),
    "海狮07DM": ("海狮07 DM-i", 7977, "待核:state=30"),
    "海狮08DM": ("海狮08", 8484, ""),
    "大唐EV": ("大唐", 8102, ""),
    "夏": ("夏", 7851, ""),
    "比亚迪M9": ("比亚迪M9", 8184, ""),
}

# ---------- 二、既有 96 条里插混车系被错误指向燃油版页面的修正 ----------
# display_name -> (ah_series, ah_id, 原错误 id)
FIX_OLD = {
    "坦克300Hi4-T": ("坦克300新能源", 7210, 5810),
    "坦克400Hi4-T": ("坦克400新能源", 7213, 6359),
    "坦克500Hi4-T": ("坦克500新能源", 6653, 6284),
    "坦克700Hi4-T": ("坦克700新能源", 7504, 6160),
    "领克06EM-P": ("领克06 EM-P", 5557, 5555),
    "捷途旅行者C-DM": ("捷途旅行者C-DM", 7345, 6606),
    "星途揽月C-DM": ("星途揽月C-DM", 7227, 5306),
    "哈弗猛龙燃油版": ("哈弗猛龙燃油", 7746, 7298),
    "领克09": ("领克09", 6144, 6334),
    "欧拉5SUV纯电版": ("欧拉5 EV", 8290, 8543),
    # 小鹏三条被 contain 匹配串到别家同名车系（比亚迪G6 / 雷克萨斯GX / 陆风X9）
    "小鹏汽车小鹏G6": ("小鹏G6", 7162, 2091),
    "小鹏汽车小鹏GX": ("小鹏GX", 8224, 112),
    "小鹏汽车小鹏X9": ("小鹏X9", 7067, 635),
}


def main():
    rows = list(csv.DictReader(open(MAP, encoding="utf-8-sig", newline="")))
    fields = list(rows[0].keys())
    lib = list(csv.DictReader(open(os.path.join(BASE, "02_参数库", "车型素材库_合计.csv"),
                                   encoding="utf-8-sig", newline="")))
    by_series = {r["series"]: r for r in lib}

    have_series = {r["series"] for r in rows if r["brand"] == "比亚迪"}
    byd_new = fix_old = 0

    # 补比亚迪漏掉的 3 条
    for s, (ah_name, ah_id, note) in BYD.items():
        if s in have_series:
            continue
        r0 = by_series.get(s)
        if not r0:
            print("素材库缺:", s)
            continue
        rows.append({"file": r0["file"], "display_name": r0["display_name"], "brand": "比亚迪",
                     "series": s, "ah_brand": "比亚迪", "ah_series": ah_name,
                     "ah_id": str(ah_id), "spec": "", "hit": "manual_new"})
        print("补入比亚迪:", s)

    for r in rows:
        if r["brand"] == "比亚迪":
            m = BYD.get(r["series"])
            if m:
                r["ah_series"], r["ah_id"] = m[0], str(m[1])
                r["hit"] = "manual" + ("!" if m[2].startswith("待核") else "")
                byd_new += 1
        elif r["display_name"] in FIX_OLD:
            ah_name, ah_id, old = FIX_OLD[r["display_name"]]
            if r["ah_id"] == str(old):
                r["ah_series"], r["ah_id"] = ah_name, str(ah_id)
                r["hit"] = "manual_fix"
                fix_old += 1

    with open(MAP, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    print("\n比亚迪覆盖 %d 条；旧映射修正 %d 条" % (byd_new, fix_old))
    print("旧映射待修正但未命中的:", [k for k in FIX_OLD if k not in {r["display_name"] for r in rows}])


if __name__ == "__main__":
    main()
