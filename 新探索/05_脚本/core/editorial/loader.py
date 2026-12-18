# -*- coding: utf-8 -*-
"""车型配置总表加载与清洗。

清洗规则（全部可复算，剔除原因逐项计数，写进报告）：
1. 项目禁用车型 8 款（平台处罚口径，铁律 9）——**复用项目唯一清单**；
2. 租电 / 电池租用 / 订阅（车电分离，指导价与整车价不可比）；
3. 基本型（预售价待定，油耗与续航为空）；
4. 价格不可解析（`预售 -`、`-`）或单位含糊（`71800`、`7.18` 不带单位）；
5. 车系 / 年款 / 档位任一为空；
6. 同一 (车系, 年款, 档位) 重复出现：**整组隔离**——重复档位的第一条也不许
   参与扫描（R2 之前是「保留首条」，等于用重复数据的第一行凑结论）。
   重复键、行号、配置差异全部记进 `duplicates_detail` / `duplicate_keys`，
   剔除计数进 `excluded['重复档位']`。
"""
import csv
import hashlib
import os
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Dict, List, Optional, Tuple

from core.editorial.prices import parse_price_wan, price_unit_state

# 平台处罚车型（铁律 9）：唯一真源在 gen_next_schedule.BANNED，
# 这里不再抄一份。导入失败时退回同内容元组并标记 fallback（写进报告）。
try:  # pragma: no cover - 正常路径
    from gen_next_schedule import BANNED as BANNED_MODELS
    BANNED_SOURCE = "gen_next_schedule.BANNED"
except Exception:  # noqa: BLE001
    BANNED_MODELS = {
        "零跑D19", "比亚迪大唐EV", "深蓝S09", "大众ID.ERA5S",
        "马自达EZ-6", "岚图追光S", "广汽传祺向往S9", "比亚迪海狮08DM",
    }
    BANNED_SOURCE = "fallback（gen_next_schedule 导入失败）"
BANNED_MODELS = tuple(sorted(BANNED_MODELS))
LEASE_TOKENS: Tuple[str, ...] = ("租电", "电池租用", "订阅", "BaaS")
BASE_TRIM_TOKEN = "基本型"

ENERGY_BEV = "纯电动"
ENERGY_HEV = "油电混合"
ENERGY_GAS = ("汽油", "汽油+CNG")
ENERGY_MHEV = "汽油+48V轻混系统"

# 燃油标号占位符：这些值不能当成「92 号」去和别的车配对。
# 009-R2 新增：此前只看「是否为空」，`-`/`待定` 会穿透到油混选题里。
FUEL_PLACEHOLDERS: Tuple[str, ...] = (
    "", "-", "—", "——", "－", "/", "暂无", "待定", "未知", "不详", "无",
    "n/a", "na", "nan", "null", "none",
)


def fuel_grade_ok(raw: str) -> bool:
    """燃油标号是否可用：非空、非占位符、且含标号数字（92号/95号/0号柴油）。"""
    s = (raw or "").strip().replace(" ", "").lower()
    if s in FUEL_PLACEHOLDERS:
        return False
    if len(s) > 12:
        return False
    return any(ch.isdigit() for ch in s)


def is_banned(car: str, full_name: str = "") -> bool:
    """精确匹配车系名，杜绝子串误伤（马自达EZ-6 不能吃掉 马自达EZ-60）。"""
    car = (car or "").strip()
    full = (full_name or "").strip()
    for name in BANNED_MODELS:
        if not name:
            continue
        if car == name:
            return True
        if full == name:
            return True
        # 全名形如「零跑D19 2026款 550km」：只认「车名 + 分隔符」，不认前缀吞并
        if full.startswith(name) and len(full) > len(name) and \
                full[len(name)] in " \u3000（(+-/":
            return True
    return False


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
    duplicate_keys: List[str] = field(default_factory=list)
    duplicates_detail: List[Dict[str, object]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        return {
            "path": self.path,
            "sha256": self.sha256,
            "total_rows": self.total_rows,
            "kept_rows": self.kept_rows,
            "duplicates": self.duplicates,
            "duplicate_keys": list(self.duplicate_keys),
            "duplicates_detail": list(self.duplicates_detail),
            "banned_source": BANNED_SOURCE,
            "banned_models": list(BANNED_MODELS),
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
    if is_banned(row.get("car"), full):
        return "禁用车型"
    for token in LEASE_TOKENS:
        if token and token in full:
            return "租电/订阅"
    if BASE_TRIM_TOKEN in trim:
        return "基本型"
    price_raw = row.get("price")
    if not (price_raw or "").strip():
        price_raw = row.get("厂商指导价(元)")
    state = price_unit_state(price_raw)
    if state == "missing":
        return "价格缺失"
    if state == "ambiguous":
        return "价格单位含糊"
    return None


def load_configs(path: str) -> Tuple[List["object"], LoadStats]:
    """读取并清洗总表，返回 (ConfigRow 列表, 统计)。"""
    from core.editorial.models import ConfigRow

    sha = file_sha256(path)
    rows: List[ConfigRow] = []
    excluded: Dict[str, int] = {}
    groups: Dict[Tuple[str, str, str], List[ConfigRow]] = {}
    duplicate_keys: List[str] = []
    duplicates_detail: List[Dict[str, object]] = []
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
            groups.setdefault(item.key, []).append(item)

    # 重复档位整组隔离：一条也不进候选，避免「用第一条凑出结论」
    for key, items in groups.items():
        if len(items) == 1:
            rows.append(items[0])
            continue
        car, year, trim = key
        duplicate_keys.append(
            "%s %s %s（%d 行重复：%s）"
            % (car, year, trim, len(items),
               "、".join("第 %d 行" % r.row_no for r in items)))
        duplicates_detail.append({
            "car": car, "year": year, "trim": trim,
            "rows": [r.row_no for r in items],
            "prices_wan": [str(r.price_wan) for r in items],
            "trims": [r.trim for r in items],
        })
        excluded["重复档位"] = excluded.get("重复档位", 0) + len(items)

    stats = LoadStats(path=os.path.abspath(path), sha256=sha, total_rows=total,
                      kept_rows=len(rows), duplicates=len(duplicate_keys),
                      excluded=excluded, duplicate_keys=duplicate_keys,
                      duplicates_detail=duplicates_detail)
    return rows, stats


def assert_unique(stats: LoadStats, car: str, year: str, trim: str) -> None:
    """样片专用：这条档位必须唯一。重复档位不许「默默用第一条」出片。"""
    for text in stats.duplicate_keys:
        if text.startswith("%s %s %s" % (car, year, trim)):
            raise ValueError(
                "档位重复，拒绝用首条硬凑样片：%s %s %s（%s）"
                % (car, year, trim, text))


def aggregate_signature(rows: List["object"]) -> str:
    """配置集合的整体指纹：用于「数据变了就停止样片」的漂移检查。"""
    h = hashlib.sha256()
    for r in sorted(rows, key=lambda x: (x.car, x.year, x.trim)):
        h.update(("%s|%s|%s|%s|%s|%s|%s\n" % (
            r.car, r.year, r.trim, r.price_wan, r.energy,
            r.wltc_l_per_100km, r.cltc_ev_km)).encode("utf-8"))
    return h.hexdigest()
