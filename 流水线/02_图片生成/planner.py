# -*- coding: utf-8 -*-
"""
周计划生成器：每周周末运行，规划下周 14 张图
逻辑：
  - 数据月份 = 上月（懂车帝每月 8-10 日放出上月数据，始终是“最新已发布”月份）
  - 周类型：规划日 ≤ 当月20日 → A 数据新鲜期；否则 → B 维度深耕期
  - 下周 = 即将到来的周一
  - 品牌战报轮换：按 ISO 周号从品牌池（除去比亚迪锚点）取，保证相邻周不撞品牌
  - 输出 weeks/2026-Wxx/plan.json（14 槽：日期/配方/文案类型/标签）
用法：python3 planner.py            # 规划下周
      python3 planner.py --apply     # 规划并直接调用 generate.py 出图
"""
import argparse, json, os, subprocess, sys, datetime, re

ROOT = os.path.dirname(os.path.abspath(__file__))
WEEKS = os.path.join(ROOT, "weeks")
os.makedirs(WEEKS, exist_ok=True)

def load_rules():
    with open(os.path.join(ROOT, "config", "week_rules.json"), encoding="utf-8") as f:
        return json.load(f)

def fresh_month(today):
    y, m = today.year, today.month
    if m == 1:
        return f"{y-1}12"
    return f"{y}{m-1:02d}"

def next_monday(today):
    d = (7 - today.weekday()) % 7
    if d == 0:
        d = 7
    return today + datetime.timedelta(days=d)

def week_type(today):
    return "A" if today.day <= 20 else "B"

def slugify(kind):
    # 去掉括号，避免「纯电SUV(10-15万)」与「纯电SUV(20-30万)」文件名撞车，同时保证可读性
    name = kind.strip().replace("(", "").replace(")", "")
    if "榜" not in name:
        name += "榜"
    return name

def build_plan(today):
    rules = load_rules()
    fm = fresh_month(today)
    nm = next_monday(today)
    iso = nm.isocalendar()
    week_id = f"{iso[0]}-W{iso[1]:02d}"
    wtype = week_type(today)
    template = rules["week_A"] if wtype == "A" else rules["week_B"]

    # 品牌轮换
    rotating = [b for b in rules["brand_pool"] if b["name"] != "比亚迪"]
    off = iso[1] % len(rotating)
    rot = [rotating[(off + i) % len(rotating)] for i in range(10)]
    rot_i = 0

    slots = []
    for di in range(8):
        day = nm + datetime.timedelta(days=di)
        for si, s in enumerate(template[di]):
            slot = dict(s)
            if slot.pop("brand_rotate", False):
                b = rot[rot_i]; rot_i += 1
                slot["brand_id"] = b["id"]
                slot["brand_name"] = b["name"]
                slot["kind"] = slot["kind"].replace("{brand}", b["name"])
            else:
                slot["kind"] = slot["kind"].replace("{brand}", slot.get("brand_name", ""))
            name = slugify(slot["kind"])
            slug = f"{week_id.split('-')[1]}_D{di+1:02d}_{name}"
            slots.append({
                "date": day.strftime("%Y-%m-%d"),
                "day": f"D{di+1:02d}",
                "weekday": ["周一", "周二", "周三", "周四", "周五", "周六", "周日", "周一(备用)"][di],
                "publish": slot.get("publish", "morning"),
                "file": slug,
                "tpl": slot.get("tpl"),
                "kind": slot["kind"],
                "ctype": slot["ctype"],
                "tags": slot.get("tags", []),
                "time": slot.get("time", "month"),
                "energy": slot.get("energy", "all"),
                "price_band": slot.get("price_band"),
                "brand_id": slot.get("brand_id"),
                "brand_name": slot.get("brand_name"),
                "count": slot.get("count", 10),
                "style": slot.get("style", "bars"),
                "level": slot.get("level"),
            })
    return {
        "week": week_id,
        "type": wtype,
        "month": fm,
        "year": fm[:4],
        "generated_at": today.strftime("%Y-%m-%d %H:%M"),
        "rules_note": "数据全部来自懂车帝接口；SUV/轿车级别榜用车系→车身类型映射表（config/body_type.json，人工分类）筛选，销量数字仍100%来自懂车帝；级别×价位组合榜=同一映射表再叠加价位段过滤，销量同样100%来自接口。增程级别组合暂未启用（映射表尚未纳入增程车系）。",
        "slots": slots,
    }

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="规划后直接调用 generate.py 出图")
    ap.add_argument("--today", help="指定日期 YYYY-MM-DD（调试用），默认今天")
    args = ap.parse_args()
    today = datetime.datetime.strptime(args.today, "%Y-%m-%d").date() if args.today else datetime.date.today()
    plan = build_plan(today)
    out_dir = os.path.join(WEEKS, plan["week"])
    os.makedirs(out_dir, exist_ok=True)
    plan_path = os.path.join(out_dir, "plan.json")
    with open(plan_path, "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=2)
    print(f"已生成周计划：{plan['week']}（类型 {plan['type']}，数据月份 {plan['month']}）")
    print(f"目录：{out_dir}")
    print("每日 2 张：")
    for s in plan["slots"]:
        print(f"  {s['date']} {s['weekday']} {s['publish']:>7}  {s['kind']:12}  [{s['tpl']}]  {s['file']}")
    if args.apply:
        gen = os.path.join(ROOT, "generate.py")
        print("\n调用 generate.py 出图...")
        subprocess.run([sys.executable, gen, "--plan", plan_path], check=True)

if __name__ == "__main__":
    main()
