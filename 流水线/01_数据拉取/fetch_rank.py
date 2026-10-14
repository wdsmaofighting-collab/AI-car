#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI评车流水线 · 阶段1：拉取懂车帝销量数据（免登录，绝不编造）
================================================================
用法：
  python3 fetch_rank.py --month 202609 --count 15 --energy fuel --level suv
  python3 fetch_rank.py --month 202609 --count 10 --energy pure_ev     # 纯电
  python3 fetch_rank.py --month 500 --count 15                        # 近半年累计
  python3 fetch_rank.py --list                                        # 列出参数说明

输出：
  1) 终端打印可读表格
  2) 保存 JSON 到 ./data/<月份>_<能源>_<级别>_top<条数>.json

参数映射（已验证）：
  month     202609=9月 | 500=近半年 | 1000=近一年
  energy    all=全部 | fuel=0燃油 | pure_ev=1纯电 | phev=2插混 | erev=3增程
  level     suv=SUV(10,11,12,13,14) | jc=轿车(0..5) | mpv=MPV(20..22)
"""
import argparse, json, os, sys, urllib.request

UA = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/126.0 Safari/537.36",
    "Referer": "https://www.dongchedi.com/",
}
API = "https://www.dongchedi.com/motor/pc/car/rank_data"
ENERGY = {"all": None, "fuel": 0, "pure_ev": 1, "phev": 2, "erev": 3}
LEVEL = {"suv": "10,11,12,13,14", "jc": "0,1,2,3,4,5", "mpv": "20,21,22"}


def fetch(month, count, energy, level):
    params = [f"month={month}", f"count={count}", "rank_data_type=11"]
    if ENERGY.get(energy) is not None:
        params.append(f"new_energy_type={ENERGY[energy]}")
    if level:
        params.append(f"outter_detail_type={LEVEL[level]}")
    url = API + "?" + "&".join(params)
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def extract(data):
    """从接口返回中提取榜单列表（收集所有含 series_name 的条目）"""
    rows = []

    def walk(o):
        if isinstance(o, dict):
            if "series_name" in o and "count" in o:
                rows.append(o)
                return
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(data)
    rows.sort(key=lambda x: x.get("rank", 999))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--month", default="202609", help="202609=单月 | 500=近半年 | 1000=近一年")
    ap.add_argument("--count", type=int, default=15)
    ap.add_argument("--energy", default="all", choices=list(ENERGY.keys()))
    ap.add_argument("--level", default="", choices=["", "suv", "jc", "mpv"])
    ap.add_argument("--list", action="store_true", help="打印参数说明")
    a = ap.parse_args()
    if a.list:
        print(__doc__.split("输出：")[1].split("参数映射")[0])
        return
    rows = extract(fetch(a.month, a.count, a.energy, a.level))
    if not rows:
        print("⚠️ 未获取到数据，请检查参数或网络。")
        return
    # 终端表格
    print(f"\n=== 懂车帝销量榜 | 月份:{a.month} 能源:{a.energy} 级别:{a.level or '全部'} 共{len(rows)}条 ===\n")
    print(f"{'排名':<4}{'车型':<14}{'品牌':<10}{'销量':>10}  {'上期':>6}")
    for r in rows[:a.count]:
        name = r.get("series_name", "")
        brand = r.get("brand_name", "")
        cnt = r.get("count", 0)
        last = r.get("last_rank", "-")
        print(f"{r.get('rank','?'):<4}{name:<14}{brand:<10}{cnt:>10,}  {str(last):>6}")
    # 保存 JSON
    os.makedirs("data", exist_ok=True)
    fn = f"data/{a.month}_{a.energy}_{a.level or 'all'}_top{min(a.count,len(rows))}.json"
    with open(fn, "w", encoding="utf-8") as f:
        json.dump(rows[:a.count], f, ensure_ascii=False, indent=2)
    print(f"\n✅ 已保存: {fn}")


if __name__ == "__main__":
    main()
