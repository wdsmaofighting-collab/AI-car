# -*- coding: utf-8 -*-
"""车型配置总表加载与清洗。

清洗规则（全部可复算，剔除原因逐项计数，写进报告）：
1. 项目禁用车型 8 款（平台处罚口径，铁律 9）；
2. 租电 / 电池租用 / 订阅（车电分离，指导价与整车价不可比）；
3. 基本型（预售价待定，油耗与续航为空）；
4. 价格不可解析（`预售 -`、`-`）；
5. 车系 / 年款 / 档位任一为空；
6. 同一 (车系, 年款, 档位) 重复出现，保留首条并计数（2026-12-18 实测 0 条）。
"""
import csv
import hashlib
import os
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Dict, List, Optional, Tuple

from core.editorial.prices import parse_price_wan

# 平台处罚车型（铁律 9，与 preflight/评审口径一致）
BANNED_MODELS: Tuple[str, ...] = (
    "零跑D19", "比亚迪大唐EV", "深蓝S09", "大众ID.ERA5S",
    "马自达EZ-6", "岚图追光S", "广汽传祺向往S9", "比亚迪海狮08DM",
)
LEASE_TOKENS: Tuple[str, ...] = ("租电", "电池租用", "订阅", "BaaS")
BASE_TRIM_TOKEN = "基本型"

ENERGY_BEV = "纯电动"
ENERGY_HEV = "油电混合"
ENERGY_GAS = ("汽油", "汽油+CNG")
ENERGY_MHEV = "汽油+48V轻混系统"


def energy_class(raw: str) -> str:
    """能源大类：bev / hev / gas / mhev / other。"""
    e = (raw or "").strip()
    if e == ENERGY_BEV:
        return "bev"
    if e == ENERGY_HEV:
        return "hev"
    if e in ENERGY_GAS:
        return "gas"
    if e == ENERGY_MHEV:
        return "mhev"
    return "other"


def _dec(raw: str) -> Optional[Decimal]:
    s = (raw or "").strip()
    if not s or s == "-":
        return None
    try:
        return Decimal(s)
    except (InvalidOperation, ValueError):
        return None


@dataclass
class LoadStats:
    path: str
    sha256: str
    total_rows: int
    kept_rows: int
    duplicates: int
    excluded: Dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, object]:
        return {
            "path": self.path,
            "sha256": self.sha256,
            "total_rows": self.total_rows,
            "kept_rows": self.kept_rows,
            "duplicates": self.duplicates,
            "excluded": dict(self.excluded),
        }


def file_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def excluded_reason(row: Dict[str, str]) -> Optional[str]:
    """返回剔除原因；None 表示保留。"""
    full = (row.get("full_name") or "").strip()
    trim = (row.get("trim") or "").strip()
    if not (row.get("car") or "").strip():
        return "缺车系"
    if not (row.get("year") or "").strip():
        return "缺年款"
    if not trim:
        return "缺档位"
    for model in BANNED_MODELS:
        if model and model in full:
            return "禁用车型"
    for token in LEASE_TOKENS:
        if token and token in full:
            return "租电/订阅"
    if BASE_TRIM_TOKEN in trim:
        return "基本型"
    if parse_price_wan(row.get("price")) is None and parse_price_wan(
            row.get("厂商指导价(元)")) is None:
        return "价格缺失"
    return None


def load_configs(path: str) -> Tuple[List["object"], LoadStats]:
    """读取并清洗总表，返回 (ConfigRow 列表, 统计)。"""
    from core.editorial.models import ConfigRow

    sha = file_sha256(path)
    rows: List[ConfigRow] = []
    excluded: Dict[str, int] = {}
    seen = {}
    duplicates = 0
    total = 0
    with open(path, encoding="utf-8-sig", newline="") as f:
        for idx, raw in enumerate(csv.DictReader(f), start=2):
            total += 1
            row = {k: (v if v is not None else "") for k, v in raw.items()}
            reason = excluded_reason(row)
            if reason:
                excluded[reason] = excluded.get(reason, 0) + 1
                continue
            price = parse_price_wan(row.get("price"))
            if price is None:
                price = parse_price_wan(row.get("厂商指导价(元)"))
            item = ConfigRow(
                full_name=(row.get("full_name") or "").strip(),
                car=(row.get("car") or "").strip(),
                year=(row.get("year") or "").strip(),
                trim=(row.get("trim") or "").strip(),
                price_wan=price,
                energy=(row.get("能源类型") or "").strip(),
                fuel_grade=(row.get("燃油标号") or "").strip(),
                wltc_l_per_100km=_dec(row.get("WLTC综合油耗(L/100km)")),
                cltc_ev_km=_dec(row.get("CLTC纯电续航里程(km)")),
                length_mm=_dec(row.get("长度(mm)")),
                width_mm=_dec(row.get("宽度(mm)")),
                row_no=idx,
                driver_image=(row.get("驾驶辅助影像") or "").strip(),
            )
            if item.key in seen:
                duplicates += 1
                continue
            seen[item.key] = item
            rows.append(item)

    stats = LoadStats(path=os.path.abspath(path), sha256=sha, total_rows=total,
                      kept_rows=len(rows), duplicates=duplicates,
                      excluded=excluded)
    return rows, stats


def aggregate_signature(rows: List["object"]) -> str:
    """配置集合的整体指纹：用于「数据变了就停止样片」的漂移检查。"""
    h = hashlib.sha256()
    for r in sorted(rows, key=lambda x: (x.car, x.year, x.trim)):
        h.update(("%s|%s|%s|%s|%s|%s|%s\n" % (
            r.car, r.year, r.trim, r.price_wan, r.energy,
            r.wltc_l_per_100km, r.cltc_ev_km)).encode("utf-8"))
    return h.hexdigest()
