# -*- coding: utf-8 -*-
"""选题引擎验收测试（EDITORIAL-009）。

覆盖任务要求的判据：
价格单位 / 档位漂移 / 错误油号 / 无正向交点 / 候选筛选 / 重复配置
/ 出口分母 / 召回冲突 / 输出隔离 / 发布阻断。
"""
import csv
import os
import sys
import tempfile
import unittest
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.editorial import audit, loader, reconcile  # noqa: E402
from core.editorial.models import ConfigRow, STATUS_PROVISIONAL  # noqa: E402
from core.editorial.prices import parse_price_wan, price_yuan, wan_text  # noqa: E402
from core.editorial.topics import (  # noqa: E402
    payback_km, scan_payback_hev, scan_same_price_ev,
)

SCRIPTS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(SCRIPTS)
MASTER = os.path.join(ROOT, "02_参数库", "车型配置总表.csv")
RECALL = os.path.join(ROOT, "02_参数库", "台账", "台账_召回.csv")
EXPORT = os.path.join(ROOT, "02_参数库", "台账", "台账_出口品牌.csv")


def row(car, year, trim, price, energy, wltc=None, cltc=None, grade="92号汽油（92#）",
        length=None, width=None, image="", row_no=1):
    return ConfigRow(
        full_name="%s %s %s" % (car, year, trim), car=car, year=year, trim=trim,
        price_wan=Decimal(str(price)) if price is not None else None,
        energy=energy, fuel_grade=grade,
        wltc_l_per_100km=Decimal(str(wltc)) if wltc is not None else None,
        cltc_ev_km=Decimal(str(cltc)) if cltc is not None else None,
        length_mm=Decimal(str(length)) if length is not None else None,
        width_mm=Decimal(str(width)) if width is not None else None,
        row_no=row_no, driver_image=image)


class PriceUnitTests(unittest.TestCase):
    """价格列是「7.18万」这种字符串，单位错一位就是几万块的错。"""

    def test_wan_and_yuan(self):
        self.assertEqual(parse_price_wan("7.18万"), Decimal("7.18"))
        self.assertEqual(parse_price_wan("30.98万"), Decimal("30.98"))
        self.assertEqual(price_yuan(Decimal("7.18")), Decimal("71800.00"))

    def test_presale_and_blank_are_missing(self):
        for raw in ("预售 -", "预售 30.98万", "-", "", None):
            self.assertIsNone(parse_price_wan(raw), raw)

    def test_text_roundtrip(self):
        self.assertEqual(wan_text(Decimal("7.10")), "7.1万")
        self.assertEqual(wan_text(Decimal("8.00")), "8万")


class LoaderTests(unittest.TestCase):
    """清洗规则：禁用车型、租电、基本型、价格缺失、重复档位。"""

    def _write(self, text):
        fd, path = tempfile.mkstemp(suffix=".csv")
        os.close(fd)
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            f.write(text)
        return path

    def test_duplicate_config_counted_not_kept(self):
        path = self._write(
            "full_name,car,year,trim,price,能源类型,燃油标号,WLTC综合油耗(L/100km),"
            "CLTC纯电续航里程(km),长度(mm),宽度(mm),驾驶辅助影像\n"
            "A 2026款 标准版,A,2026款,标准版,9.98万,汽油,92号汽油（92#）,6.5,,4600,1800,倒车影像\n"
            "A 2026款 标准版,A,2026款,标准版,9.98万,汽油,92号汽油（92#）,6.5,,4600,1800,倒车影像\n")
        try:
            rows, st = loader.load_configs(path)
        finally:
            os.remove(path)
        self.assertEqual(st.duplicates, 1)
        # 009-R2：重复档位整组隔离，第一条也不许参与扫描
        self.assertEqual(st.kept_rows, 0)
        self.assertEqual(len(rows), 0)
        self.assertEqual(st.excluded.get("重复档位"), 2)

    def test_exclusions(self):
        path = self._write(
            "full_name,car,year,trim,price,能源类型,燃油标号,WLTC综合油耗(L/100km),"
            "CLTC纯电续航里程(km),长度(mm),宽度(mm),驾驶辅助影像\n"
            "零跑D19 2026款 四驱版,零跑D19,2026款,四驱版,25.00万,纯电动,,,600,4900,1900,倒车影像\n"
            "B 2026款 租电版,B,2026款,租电版,20.00万,纯电动,,,500,4800,1900,倒车影像\n"
            "C 2026款 基本型,C,2026款,基本型,预售 -,汽油,,6.0,,4600,1800,倒车影像\n"
            "D 2026款 标准版,D,2026款,标准版,-,汽油,,6.0,,4600,1800,倒车影像\n")
        try:
            rows, st = loader.load_configs(path)
        finally:
            os.remove(path)
        self.assertEqual(rows, [])
        self.assertIn("禁用车型", st.excluded)
        self.assertIn("租电/订阅", st.excluded)
        self.assertIn("基本型", st.excluded)
        self.assertIn("价格缺失", st.excluded)


class DriftGuardTests(unittest.TestCase):
    """档位漂移：数据一变，样片必须停，而不是拿旧台词硬配。"""

    def test_same_values_pass(self):
        rows = [row("X", "2026款", "标准版", "9.87", "汽油", 6.2)]
        audit.assert_data_unchanged(
            {("X", "2026款", "标准版"): {"price_wan": "9.87", "wltc_l_per_100km": "6.2"}},
            rows)

    def test_changed_price_raises(self):
        rows = [row("X", "2026款", "标准版", "9.97", "汽油", 6.2)]
        with self.assertRaises(audit.DataDriftError):
            audit.assert_data_unchanged(
                {("X", "2026款", "标准版"): {"price_wan": "9.87"}}, rows)

    def test_missing_trim_raises(self):
        with self.assertRaises(audit.DataDriftError):
            audit.assert_data_unchanged(
                {("Y", "2026款", "标准版"): {"price_wan": "9.87"}}, [])


class EvCandidateTests(unittest.TestCase):
    """同价纯电：同价 + 续航差 ≥50km，且不能跨年款、跨车系。"""

    def test_gap_threshold(self):
        rows = [
            row("E", "2026款", "短续航版", "7.18", "纯电动", cltc=310),
            row("E", "2026款", "长续航版", "7.18", "纯电动", cltc=359),
            row("E", "2026款", "超长版", "7.18", "纯电动", cltc=410),
        ]
        got = scan_same_price_ev(rows, min_gap_km=50)
        pairs = {(c.a.trim, c.b.trim) for c in got}
        self.assertIn(("短续航版", "超长版"), pairs)   # 差 100，入选
        self.assertIn(("长续航版", "超长版"), pairs)   # 差 51，刚过线
        self.assertNotIn(("短续航版", "长续航版"), pairs)  # 差 49，落选

    def test_price_must_match_exactly(self):
        rows = [
            row("E", "2026款", "甲", "7.18", "纯电动", cltc=310),
            row("E", "2026款", "乙", "7.19", "纯电动", cltc=410),
        ]
        self.assertEqual(scan_same_price_ev(rows, min_gap_km=50), [])

    def test_year_and_car_isolated(self):
        rows = [
            row("E", "2026款", "甲", "7.18", "纯电动", cltc=310),
            row("E", "2025款", "乙", "7.18", "纯电动", cltc=410),
            row("F", "2026款", "丙", "7.18", "纯电动", cltc=410),
        ]
        self.assertEqual(scan_same_price_ev(rows, min_gap_km=50), [])

    def test_candidates_are_provisional(self):
        rows = [
            row("E", "2026款", "甲", "7.18", "纯电动", cltc=310),
            row("E", "2026款", "乙", "7.18", "纯电动", cltc=410),
        ]
        for c in scan_same_price_ev(rows, min_gap_km=50):
            self.assertEqual(c.status, STATUS_PROVISIONAL)


class HevPaybackTests(unittest.TestCase):
    """油混回本：同油号、差价 ≤2 万、且混动确实更省油。"""

    def _pair(self, gas_wltc=6.2, hev_wltc=3.98, gas_price=9.87, hev_price=10.47,
              gas_grade="92号汽油（92#）", hev_grade="92号汽油（92#）"):
        return [
            row("R", "2026款", "汽油版", gas_price, "汽油", gas_wltc, grade=gas_grade),
            row("R", "2026款", "混动版", hev_price, "油电混合", hev_wltc, grade=hev_grade),
        ]

    def test_payback_number(self):
        got = scan_payback_hev(self._pair())
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0].metrics["payback_km"], "36036")
        self.assertEqual(got[0].metrics["saving_yuan_per_100km"], "16.65")

    def test_wrong_fuel_grade_excluded(self):
        got = scan_payback_hev(self._pair(gas_grade="95号汽油（95#）",
                                         hev_grade="92号汽油（92#）"))
        self.assertEqual(got, [])

    def test_no_positive_crossing(self):
        # 混动不省油 → 永远回不了本，不能被当成选题
        got = scan_payback_hev(self._pair(gas_wltc=4.0, hev_wltc=4.2))
        self.assertEqual(got, [])
        self.assertIsNone(payback_km(Decimal("6000"), Decimal("4.0"), Decimal("4.2")))

    def test_price_gap_cap(self):
        got = scan_payback_hev(self._pair(hev_price=12.00))  # 差价 2.13 万 > 2 万
        self.assertEqual(got, [])

    def test_cross_trim_pairs_keep_raw_rows(self):
        got = scan_payback_hev(self._pair())
        prov = got[0].a.provenance()
        self.assertEqual(prov["trim"], "汽油版")
        self.assertIn("csv_row_no", prov)


class IsolationTests(unittest.TestCase):
    """输出目录必须落在仓库外，且不能覆盖生产目录。"""

    def test_inside_repo_rejected(self):
        with self.assertRaises(audit.IsolationError):
            audit.assert_outside_repo(os.path.join(ROOT, "out"), ROOT)
        with self.assertRaises(audit.IsolationError):
            audit.assert_outside_repo(ROOT, ROOT)

    def test_subdir_of_repo_rejected(self):
        with self.assertRaises(audit.IsolationError):
            audit.assert_outside_repo(os.path.join(ROOT, "04_成片", "x"), ROOT)

    def test_outside_ok(self):
        outside = os.path.join(tempfile.gettempdir(), "ai_car_lab_check")
        self.assertTrue(audit.assert_outside_repo(outside, ROOT))

    def test_production_overlap_rejected(self):
        with self.assertRaises(audit.IsolationError):
            audit.assert_not_production(os.path.join(tempfile.gettempdir(), "p", "sub"),
                                        [os.path.join(tempfile.gettempdir(), "p")])


class PublishBlockTests(unittest.TestCase):
    """provisional 选题没有发布旁路。"""

    def test_provisional_blocked(self):
        rows = [
            row("E", "2026款", "甲", "7.18", "纯电动", cltc=310),
            row("E", "2026款", "乙", "7.18", "纯电动", cltc=410),
        ]
        topic = scan_same_price_ev(rows, min_gap_km=50)[0]
        ok, reason = audit.publish_gate(topic)
        self.assertFalse(ok)
        self.assertIn("provisional", reason)
        with self.assertRaises(audit.PublishBlocked):
            audit.assert_publishable(topic)


class ExportShareTests(unittest.TestCase):
    """出口份额：分母换一个，奇瑞的份额就从 31.2% 变成 21.3%。"""

    def test_share_by_three_denominators(self):
        qty = 186704
        self.assertEqual(reconcile.share_pct(qty, 789018), Decimal("23.7"))
        self.assertEqual(reconcile.share_pct(qty, 875101), Decimal("21.3"))
        self.assertEqual(reconcile.share_pct(qty, 928000), Decimal("20.1"))

    def test_implied_denominator_exposes_bad_cell(self):
        implied = reconcile.implied_denominator(186704, "31.2")
        self.assertTrue(550000 < implied < 650000, implied)

    @unittest.skipUnless(os.path.exists(EXPORT), "出口台账不在工作区")
    def test_ledger_totals(self):
        with open(EXPORT, encoding="utf-8-sig") as f:
            rows = [r for r in csv.DictReader(f) if (r.get("企业") or "").strip()]
        qtys = [int(r["出口量"]) for r in rows]
        self.assertEqual(sum(qtys), 875101)
        self.assertEqual(sum(qtys[:10]), 789018)
        shares = [Decimal(r["份额%"]) for r in rows]
        self.assertEqual(reconcile.sum_shares(shares), Decimal("105.7"))


class RecallReconcileTests(unittest.TestCase):
    """小鹏 S2026M0101V：三行加总必须等于公告口径，且生产区间互不重叠。"""

    # 生产区间取自市场监管总局公告原文（2026-11-14 发布），只用于重叠判断
    RANGES = [
        ("G6", ("2023-04-07", "2025-12-22")),
        ("P7+", ("2024-07-23", "2025-12-10")),
        ("X9", ("2023-08-08", "2025-09-26")),
    ]

    def test_sum_matches_announcement(self):
        qtys = [134588, 94688, 35566]
        self.assertEqual(reconcile.recall_total(qtys), 264842)

    def test_no_duplicate_scope(self):
        # 三个车型各一条，同车型内无第二条 → 不可能重复计数
        self.assertEqual(reconcile.duplicate_scopes(self.RANGES), [])
        dup = self.RANGES + [("G6", ("2025-01-01", "2025-06-01"))]
        self.assertEqual(reconcile.duplicate_scopes(dup), [("G6", "G6")])

    def test_overlap_detector_works(self):
        self.assertTrue(reconcile.ranges_overlap(("2023-01-01", "2024-01-01"),
                                                 ("2023-12-31", "2025-01-01")))
        self.assertFalse(reconcile.ranges_overlap(("2023-01-01", "2023-06-01"),
                                                  ("2023-06-02", "2024-01-01")))

    @unittest.skipUnless(os.path.exists(RECALL), "召回台账不在工作区")
    def test_ledger_rows_for_xpeng(self):
        with open(RECALL, encoding="utf-8-sig") as f:
            rows = [r for r in csv.DictReader(f) if r.get("召回编号") == "S2026M0101V"]
        self.assertEqual(len(rows), 3)
        self.assertEqual(reconcile.recall_total(r["数量"] for r in rows), 264842)
        self.assertEqual(len({r["车型"] for r in rows}), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
