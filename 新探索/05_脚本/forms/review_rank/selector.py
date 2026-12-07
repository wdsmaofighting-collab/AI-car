# -*- coding: utf-8 -*-
"""review_rank 选题与取数：读本地核验清单 CSV，按切面选片、去重、剔处罚车。

取数口径：
- 只从 `02_参数库/测评清单_中汽碰撞.csv` 取 `status=已核验`、`used` 空、非缺图车型；
- 在线拉新（中汽测评官网 XHR）尚未实测，留 `fetch_online` 接口占位，未通前人工/清单摘录；
- 不同测评体系不混排：本模块只出中汽碰撞得分率榜，CCRT 百分制另立切面。
"""
import csv
import os
import re

from core import config as C

# 正式可用清单：已核验、图已匹配，下次做测评榜视频直接读本清单取数
LIST_CSV = os.path.join(C.BASE, "02_参数库", "测评清单_中汽碰撞.csv")
CAR_IMG_DIR = os.path.join(C.BASE, "01_素材库", "车图")

# 平台处罚车系，兜底剔除（与现役对比链路同一口径）
BANNED = {"零跑D19", "比亚迪大唐EV", "深蓝S09", "大众ID.ERA5S", "马自达EZ-6",
          "岚图追光S", "广汽传祺向往S9", "比亚迪海狮08DM"}

# 切面：综合得分率榜 / 乘员保护 / VRU 行人 / 主动安全单项榜
MODES = ["综合", "乘员", "VRU", "主动安全"]
MODE_CN = {"综合": "碰撞安全", "乘员": "乘员保护", "VRU": "VRU行人", "主动安全": "主动安全"}
# 单项榜对应清单字段
PART_FIELD = {"乘员": "occupant", "VRU": "vru", "主动安全": "active_safe"}

DEFAULT_COUNT = 8
MIN_ROWS, MAX_ROWS = 5, 10


def _norm(s):
    return re.sub(r"[\s.\-·()（）]", "", str(s or "")).lower()


def _f(v):
    v = str(v or "").strip()
    return float(v) if v else None


def load_list():
    """读取清单 CSV，返回清洗后的行 list；文件缺失返回空 list。"""
    rows = []
    if not os.path.exists(LIST_CSV):
        return rows
    with open(LIST_CSV, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if not r.get("series"):
                continue
            r["score_rate"] = _f(r.get("score_rate"))
            for k in ("occupant", "vru", "active_safe"):
                r[k] = _f(r.get(k))
            rows.append(r)
    return rows


def _eligible(row, used):
    """入池条件：已核验、未使用、非缺图、未被处罚、周内未上车。"""
    if row.get("status") != "已核验":
        return False
    if (row.get("used") or "").strip() == "1":
        return False
    if row.get("img_status") == "缺图":
        return False
    if _norm(row["series"]) in {_norm(b) for b in BANNED}:
        return False
    if _norm(row["series"]) in used:
        return False
    return True


def _sort_key(mode):
    if mode == "综合":
        return lambda r: r.get("score_rate") or -1
    return lambda r: r.get(PART_FIELD[mode]) or -1


def resolve_mode(ctx):
    """按 ctx 解析切面：显式 mode 优先，否则按 sub_idx 在四切面间轮换。"""
    ctx = ctx or {}
    mode = ctx.get("mode") or MODES[ctx.get("sub_idx", 0) % len(MODES)]
    return mode if mode in MODES else "综合"


def pick_week(ctx=None, used=None):
    """选一条榜单。

    ctx:
      mode    综合 / 乘员 / VRU / 主动安全（默认综合，可按 sub_idx 轮换）
      sub_idx 轮换序号，决定本周切面
      batch   限定测评批次年份（2025 / 2026），空=全部
      count   本期款数，默认 8，落在 5~10
    used: 周内已上车系归一化集合（传入后可写回）。

    返回 (label, rows)；rows 已过滤、按对应指标降序。
    """
    ctx = ctx or {}
    used = used or set()
    mode = resolve_mode(ctx)
    batch = (ctx.get("batch") or "").strip()
    count = max(MIN_ROWS, min(MAX_ROWS, int(ctx.get("count") or DEFAULT_COUNT)))

    pool = [r for r in load_list() if _eligible(r, used)]
    if batch:
        pool = [r for r in pool if str(r.get("batch")) == batch]

    pool.sort(key=_sort_key(mode), reverse=True)
    picked = pool[:count]

    for r in picked:
        used.add(_norm(r["series"]))

    label = "中汽碰撞测评·%s" % MODE_CN[mode]
    return label, picked


def fetch_online():
    """占位：中汽测评官网成绩程序化拉取。

    官网为 Next.js SSR + 异步 XHR；首页 SSR 已可解析成绩块，全量列表接口待实测。
    未打通前，新批次成绩由人工摘录追加清单 CSV，不要在此接口编造数据。
    """
    raise NotImplementedError("官网全量成绩接口待实测，当前走本地核验清单")
