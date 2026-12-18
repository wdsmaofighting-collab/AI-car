# -*- coding: utf-8 -*-
"""选题引擎数据模型。

设计约束（EDITORIAL-009 任务）：
- 每条候选必须能追溯到「原始档位」：车系 / 年款 / 档位 / CSV 行号 / 三个关键字段值；
- 候选默认 `provisional`，只能人工审核后才能改状态，代码里没有「自动置 approved」的路径；
- 所有计算过程（公式、单位、假设）随候选一起落盘，便于复算。
"""
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

STATUS_PROVISIONAL = "provisional"
STATUS_APPROVED = "approved"


@dataclass(frozen=True)
class ConfigRow:
    """总表里的一条配置档位（已清洗）。"""

    full_name: str
    car: str
    year: str
    trim: str
    price_wan: Optional[Decimal]
    energy: str
    fuel_grade: str
    wltc_l_per_100km: Optional[Decimal]
    cltc_ev_km: Optional[Decimal]
    length_mm: Optional[Decimal]
    width_mm: Optional[Decimal]
    row_no: int  # 1 起算的 CSV 记录序号（含表头行偏移已在 loader 里归一）
    driver_image: str = ""  # 『驾驶辅助影像』原始文本

    @property
    def key(self) -> Tuple[str, str, str]:
        return (self.car, self.year, self.trim)

    @property
    def label(self) -> str:
        return "%s %s %s" % (self.car, self.year, self.trim)

    def provenance(self) -> Dict[str, Any]:
        """单条档位的溯源信息（写进候选 JSON）。"""
        return {
            "full_name": self.full_name,
            "car": self.car,
            "year": self.year,
            "trim": self.trim,
            "price_wan": str(self.price_wan) if self.price_wan is not None else None,
            "price_yuan": str((self.price_wan * 10000).quantize(Decimal("1")))
            if self.price_wan is not None else None,
            "energy": self.energy,
            "fuel_grade": self.fuel_grade,
            "wltc_l_per_100km": str(self.wltc_l_per_100km)
            if self.wltc_l_per_100km is not None else None,
            "cltc_ev_km": str(self.cltc_ev_km) if self.cltc_ev_km is not None else None,
            "length_mm": str(self.length_mm) if self.length_mm is not None else None,
            "width_mm": str(self.width_mm) if self.width_mm is not None else None,
            "driver_image": self.driver_image or None,
            "csv_row_no": self.row_no,
        }


@dataclass
class TopicCandidate:
    """一条选题候选。状态只可能是 provisional（本模块不产生 approved）。"""

    topic_id: str
    kind: str
    title: str
    car: str
    year: str
    a: ConfigRow
    b: ConfigRow
    metrics: Dict[str, Any]
    formula: str
    assumptions: Dict[str, Any] = field(default_factory=dict)
    status: str = STATUS_PROVISIONAL
    notes: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "topic_id": self.topic_id,
            "kind": self.kind,
            "title": self.title,
            "status": self.status,
            "car": self.car,
            "year": self.year,
            "a": self.a.provenance(),
            "b": self.b.provenance(),
            "metrics": self.metrics,
            "formula": self.formula,
            "assumptions": self.assumptions,
            "notes": list(self.notes),
        }


@dataclass
class ScanResult:
    """一次全量扫描的结果与统计。"""

    candidates: List[TopicCandidate]
    stats: Dict[str, Any]
    ev_count: int
    hev_count: int
    ev_series: int
    hev_series: int

    @property
    def series_total(self) -> int:
        return len({c.car for c in self.candidates})

    def to_dict(self) -> Dict[str, Any]:
        return {
            "generated_at": self.stats.get("generated_at"),
            "source": self.stats.get("source"),
            "source_sha256": self.stats.get("source_sha256"),
            "assumptions": self.stats.get("assumptions"),
            "filter": self.stats.get("filter"),
            "counts": {
                "candidates": len(self.candidates),
                "same_price_ev": self.ev_count,
                "payback_hev": self.hev_count,
                "series": self.series_total,
                "ev_series": self.ev_series,
                "hev_series": self.hev_series,
            },
            "candidates": [c.to_dict() for c in self.candidates],
        }
