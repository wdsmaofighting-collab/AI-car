# -*- coding: utf-8 -*-
"""_kit.ledger —— 统一台账读写。

约定：所有形态的数据来源只有一个入口 —— 02_参数库/台账/*.csv。
新增形态 = 新增一张 CSV + 一个插件，不改 core，不碰别的形态。
"""
import csv
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(os.path.dirname(os.path.dirname(_HERE)))
LEDGER_DIR = os.path.join(BASE, "02_参数库", "台账")

# 形态 → 主台账，供调度层与自检反查
FORM_TABLE = {
    "recall_rank": "台账_召回.csv",
    "brand_sales": "台账_品牌销量.csv",
    "export_brand": "台账_出口品牌.csv",
    "region_export": "台账_出口国别.csv",
    "used_value": "台账_保值率.csv",
    "credit_compare": "台账_双积分_2025年度.csv",
    "corp_revenue": "台账_集团营收.csv",
    "group_series": "台账_月度序列.csv",
}

_CACHE = {}


def path_of(name):
    return name if os.path.isabs(name) else os.path.join(LEDGER_DIR, name)


def load(name, required=(), numeric=(), key=None):
    """读台账。required 校验表头，numeric 把列转 float/int，key 去重。"""
    fp = path_of(name)
    if not os.path.exists(fp):
        raise FileNotFoundError("台账缺失：%s" % fp)
    rows = _CACHE.get(fp)
    if rows is None:
        with open(fp, "r", encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        _CACHE[fp] = rows
    if required:
        head = set(rows[0].keys()) if rows else set()
        miss = [c for c in required if c not in head]
        if miss:
            raise ValueError("台账 %s 缺列：%s" % (name, miss))
    out = [dict(r) for r in rows]
    for col in numeric:
        for r in out:
            v = (r.get(col) or "").replace(",", "").replace("%", "").strip()
            try:
                r[col] = float(v) if v not in ("", "-", "—") else None
            except ValueError:
                r[col] = None
    if key:
        seen, uniq = set(), []
        for r in out:
            k = r.get(key)
            if k in seen:
                continue
            seen.add(k)
            uniq.append(r)
        out = uniq
    return out


def available():
    """列出台账目录下所有表与行数，便于自检报告。"""
    if not os.path.isdir(LEDGER_DIR):
        return {}
    res = {}
    for fn in sorted(os.listdir(LEDGER_DIR)):
        if fn.lower().endswith(".csv"):
            res[fn] = len(load(fn))
    return res


def check_all():
    """启动自检：主台账是否齐全、行数是否够撑一期。"""
    problems = []
    for form_id, table in FORM_TABLE.items():
        fp = path_of(table)
        if not os.path.exists(fp):
            problems.append("%s 缺台账 %s" % (form_id, table))
            continue
        n = len(load(table))
        if n < 5:
            problems.append("%s 台账仅 %d 行，撑不起一期" % (form_id, n))
    return problems