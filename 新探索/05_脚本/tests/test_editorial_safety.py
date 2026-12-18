# -*- coding: utf-8 -*-
"""009-R1 修订回归：数据漂移、单位含糊、重复档位、输出安全、配音如实。

这些用例守的是「宁可停，不许编」：
- 影像/油号/价格任一变化 → 样片停；
- 价格单位含糊 → 不进选题池；
- 档位重复 → 不许默默用第一条；
- 已有文件 → 绝不覆盖；渲染失败不留残片；
- 没配音 → 只能算诊断样片，不能算完整成功。
"""
import os
import shutil
import sys
import tempfile
import unittest
from dataclasses import replace
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.editorial import audit, loader  # noqa: E402
from core.editorial.prices import parse_price_wan, price_unit_state  # noqa: E402
from core.motion import render as R  # noqa: E402
from core import paths as P  # noqa: E402

_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import tools.editorial_lab as lab  # noqa: E402


def _ffmpeg_ready():
    """CI 上若没装 ffmpeg，渲染用例应显式跳过，而不是伪装通过。"""
    return bool(R.FFMPEG) and (os.path.exists(R.FFMPEG) or shutil.which("ffmpeg"))

_REPO = os.path.abspath(os.path.join(_HERE, "..", ".."))
_MASTER = os.path.join(_HERE, "..", "02_参数库", "车型配置总表.csv")

_CACHE = {}


def _rows():
    if "rows" not in _CACHE:
        _CACHE["rows"], _CACHE["stats"] = loader.load_configs(_MASTER)
    return _CACHE["rows"], _CACHE["stats"]


def _spec(sid):
    return next(s for s in lab.SPECS if s["id"] == sid)


class PriceUnitTests(unittest.TestCase):
    def test_states(self):
        self.assertEqual(price_unit_state("7.18万"), "wan")
        self.assertEqual(price_unit_state("71800元"), "yuan")
        self.assertEqual(price_unit_state("7.18"), "ambiguous")
        self.assertEqual(price_unit_state("71800"), "ambiguous")
        self.assertEqual(price_unit_state("预售 -"), "missing")
        self.assertEqual(price_unit_state("-"), "missing")

    def test_ambiguous_price_excluded(self):
        row = {"car": "某车", "year": "2026款", "trim": "豪华版",
               "full_name": "某车 2026款 豪华版", "price": "7.18"}
        self.assertEqual(loader.excluded_reason(row), "价格单位含糊")

    def test_missing_price_excluded(self):
        row = {"car": "某车", "year": "2026款", "trim": "豪华版",
               "full_name": "某车 2026款 豪华版", "price": "预售 -"}
        self.assertEqual(loader.excluded_reason(row), "价格缺失")


class BannedModelTests(unittest.TestCase):
    def test_exact_not_substring(self):
        # 马自达EZ-6 被禁，但马自达EZ-60 不能被误伤
        self.assertTrue(loader.is_banned("马自达EZ-6", "马自达EZ-6 2026款 增程版"))
        self.assertFalse(loader.is_banned("马自达EZ-60", "马自达EZ-60 2026款 纯电版"))

    def test_banned_source_is_project_list(self):
        self.assertIn("gen_next_schedule", loader.BANNED_SOURCE)
        self.assertEqual(len(loader.BANNED_MODELS), 8)


class DuplicateTrimTests(unittest.TestCase):
    def test_duplicates_recorded_not_silent(self):
        rows, st = _rows()
        # 真实总表当前无重复；构造一个重复键验证记录逻辑
        stats = loader.LoadStats(path="x", sha256="0", total_rows=1, kept_rows=1,
                                 duplicates=1,
                                 duplicate_keys=["A 2026款 豪华版（首条第 2 行，重复第 9 行）"])
        with self.assertRaises(ValueError):
            loader.assert_unique(stats, "A", "2026款", "豪华版")
        loader.assert_unique(stats, "A", "2026款", "别的档位")  # 不相关的不受影响
        self.assertEqual(st.duplicates, len(st.duplicate_keys))


class DataDriftNegativeTests(unittest.TestCase):
    """反例：任一字段变化都必须让样片停下。"""

    def setUp(self):
        rows, st = _rows()
        self.rows, self.stats = rows, st

    def _build(self, sid, mutate):
        spec = _spec(sid)
        rows = [mutate(r) if mutate else r for r in self.rows]
        return lab._build_data(spec, rows, self.stats)

    def test_image_change_stops(self):
        def m(r):
            if r.car == "吉利银河星愿" and r.trim == "310km 乘风版":
                return replace(r, driver_image="倒车影像")
            return r
        with self.assertRaises(audit.DataDriftError):
            self._build("wish", m)

    def test_price_change_stops(self):
        def m(r):
            if r.car == "吉利银河星愿" and r.trim == "410km 向往版":
                return replace(r, price_wan=Decimal("7.28"))
            return r
        with self.assertRaises(audit.DataDriftError):
            self._build("wish", m)

    def test_energy_change_stops(self):
        def m(r):
            if r.car == "吉利银河星愿" and r.trim == "310km 乘风版":
                return replace(r, energy="插电式混合动力")
            return r
        with self.assertRaises(audit.DataDriftError):
            self._build("wish", m)

    def test_fuel_grade_change_stops(self):
        def m(r):
            if r.car == "吉利星瑞" and r.trim == "i-HEV智擎混动 凌云版":
                return replace(r, fuel_grade="95号")
            return r
        with self.assertRaises(audit.DataDriftError):
            self._build("xingrui", m)

    def test_no_positive_payback_stops(self):
        def m(r):
            if r.car == "吉利星瑞" and r.trim == "i-HEV智擎混动 凌云版":
                return replace(r, wltc_l_per_100km=Decimal("6.2"))
            return r
        with self.assertRaises(audit.DataDriftError):
            self._build("xingrui", m)

    def test_missing_dimension_stops(self):
        def m(r):
            if r.car == "哈弗H9" and r.trim == "2.0T 汽油四驱探境版":
                return replace(r, length_mm=None)
            return r
        with self.assertRaises(audit.DataDriftError):
            self._build("h9", m)


class OutputSafetyTests(unittest.TestCase):
    def test_repo_inside_rejected(self):
        with self.assertRaises(audit.IsolationError):
            audit.assert_safe_run_dir(os.path.join(_REPO, "_tmp_run"), _REPO)

    def test_nonempty_explicit_dir_rejected(self):
        d = tempfile.mkdtemp(prefix="r1_run_")
        try:
            with open(os.path.join(d, "x.txt"), "w", encoding="utf-8") as f:
                f.write("x")
            with self.assertRaises(audit.IsolationError):
                lab.new_run_dir(explicit=d)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    @unittest.skipUnless(_ffmpeg_ready(), "本机/CI 没有 ffmpeg，跳过真实渲染用例")
    def test_existing_video_not_overwritten(self):
        d = tempfile.mkdtemp(prefix="r1_vid_")
        try:
            target = os.path.join(d, "a.mp4")
            with open(target, "wb") as f:
                f.write(b"old")
            scene = _TinyScene()
            with self.assertRaises(P.ImageTargetExists):
                R.render_video(scene, target, seconds=0.1, fps=30, sample=False)
            with open(target, "rb") as f:
                self.assertEqual(f.read(), b"old")   # 原文件一个字节都没变
        finally:
            shutil.rmtree(d, ignore_errors=True)

    @unittest.skipUnless(_ffmpeg_ready(), "本机/CI 没有 ffmpeg，跳过真实渲染用例")
    def test_render_leaves_no_temp_files(self):
        d = tempfile.mkdtemp(prefix="r1_tmp_")
        try:
            target = os.path.join(d, "b.mp4")
            info = R.render_video(_TinyScene(), target, seconds=0.1, fps=30,
                                  sample=False)
            self.assertTrue(os.path.exists(target))
            self.assertEqual(info["frames"], 3)
            leftovers = [n for n in os.listdir(d) if n != "b.mp4"]
            self.assertEqual(leftovers, [], "渲染后残留临时文件：%s" % leftovers)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    @unittest.skipUnless(_ffmpeg_ready(), "本机/CI 没有 ffmpeg，跳过真实渲染用例")
    def test_render_failure_leaves_nothing(self):
        d = tempfile.mkdtemp(prefix="r1_fail_")
        try:
            target = os.path.join(d, "c.mp4")
            with self.assertRaises(RuntimeError):
                R.render_video(_BrokenScene(), target, seconds=0.1, fps=30,
                               sample=False)
            self.assertEqual(os.listdir(d), [])
        finally:
            shutil.rmtree(d, ignore_errors=True)


class LedgerReuseTests(unittest.TestCase):
    """--ledger-only 的入口守卫（细粒度指纹校验见 test_editorial_r2.py）。"""

    def test_missing_dir_rejected(self):
        rows, st = _rows()
        d = tempfile.mkdtemp(prefix="r1_led_")
        try:
            with self.assertRaises(audit.IsolationError):
                lab._reuse_verified(os.path.join(d, "nope"), d, st, rows)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_empty_items_rejected(self):
        rows, st = _rows()
        d = tempfile.mkdtemp(prefix="r1_led_")
        try:
            with open(os.path.join(d, "samples_metrics.json"), "w",
                      encoding="utf-8") as f:
                f.write('{"items": []}')
            with self.assertRaises(audit.IsolationError):
                lab._reuse_verified(d, d, st, rows)
        finally:
            shutil.rmtree(d, ignore_errors=True)


class VoiceIntegrityTests(unittest.TestCase):
    PROBE_OK = {"frames": 288, "duration": 9.6, "has_audio": True,
                "vcodec": "h264", "acodec": "aac",
                "width": 1080, "height": 1920, "fps": "30/1"}

    def test_no_voice_is_diagnostic(self):
        ok, status, problems = lab._verify_sample(_spec("wish"), self.PROBE_OK,
                                                  0.0, False, 1.0)
        self.assertFalse(ok)
        self.assertEqual(status, "diagnostic_no_voice")
        self.assertTrue(any("无配音" in p for p in problems))

    def test_wrong_frame_count_fails(self):
        probe = dict(self.PROBE_OK, frames=287)
        ok, status, problems = lab._verify_sample(_spec("wish"), probe,
                                                  4.0, True, 1.0)
        self.assertFalse(ok)
        self.assertTrue(any("帧数" in p for p in problems))

    def test_truncated_voice_fails(self):
        ok, status, problems = lab._verify_sample(_spec("wish"), self.PROBE_OK,
                                                  10.5, True, 1.0)
        self.assertFalse(ok)
        self.assertTrue(any("截断" in p for p in problems))

    def test_missing_audio_stream_fails(self):
        probe = dict(self.PROBE_OK, has_audio=False, acodec=None)
        ok, status, problems = lab._verify_sample(_spec("wish"), probe,
                                                  4.0, True, 1.0)
        self.assertFalse(ok)

    def test_bad_cover_diff_fails(self):
        ok, status, problems = lab._verify_sample(_spec("wish"), self.PROBE_OK,
                                                  4.0, True, 42.0)
        self.assertFalse(ok)


class _TinyScene(object):
    def frame(self, t):
        from PIL import Image
        return Image.new("RGB", (1080, 1920), (10, 12, 16))


class _BrokenScene(object):
    def frame(self, t):
        raise RuntimeError("故意画崩")


if __name__ == "__main__":
    unittest.main(verbosity=2)
