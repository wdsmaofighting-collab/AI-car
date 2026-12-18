# -*- coding: utf-8 -*-
"""009-R2 修订回归：线程安全、抽帧防覆盖、精确匹配、复用守卫、九宫格与隔离计数。

每一条都对应 R2 审查里点名的问题，且都能独立复算：
- 采样线程名不能撞 `Thread._stop`，成功/失败/定名失败都必须收线程；
- 首帧、按时间抽帧、按帧号抽帧、封面：目标存在即失败，不留临时文件；
- 档位匹配只认全等（「特别版」不许被「普通版」吃掉）；
- 同价按元比较（0.01 万 = 100 元也算不同价）；
- 重复档位整组隔离；占位油号不参与油混配对；
- `--ledger-only` 对视频/配音文本/公式/版本任一处改动都拒绝；
- 九宫格像素必须来自 MP4 解码，不是 scene 重绘；
- preflight 缺失或不一致必须红标；评审页/九宫格拒绝覆盖；
- 隔离自检要按扩展名统计新增/修改/删除。
"""
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
from decimal import Decimal
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.editorial import audit, loader  # noqa: E402
from core.editorial.models import ConfigRow  # noqa: E402
from core.editorial.topics import scan_payback_hev, scan_same_price_ev  # noqa: E402
from core.motion import render as R  # noqa: E402
from core.motion import review as RV  # noqa: E402
from core.motion import theme as T  # noqa: E402
from PIL import Image  # noqa: E402
import tools.editorial_lab as lab  # noqa: E402
from tools import selfcheck_isolated as SC  # noqa: E402

_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_MASTER = os.path.join(_HERE, "..", "02_参数库", "车型配置总表.csv")
_CACHE = {}


def _ffmpeg_ready():
    return bool(R.FFMPEG) and (os.path.exists(R.FFMPEG) or shutil.which("ffmpeg"))


def _rows():
    if "rows" not in _CACHE:
        _CACHE["rows"], _CACHE["stats"] = loader.load_configs(_MASTER)
    return _CACHE["rows"], _CACHE["stats"]


def _spec(sid):
    return next(s for s in lab.SPECS if s["id"] == sid)


def _row(**kw):
    base = dict(full_name="X", car="X", year="2026款", trim="t", price_wan=None,
                energy="汽油", fuel_grade="92号", wltc_l_per_100km=None,
                cltc_ev_km=None, length_mm=None, width_mm=None, row_no=2,
                driver_image="")
    base.update(kw)
    return ConfigRow(**base)


class _TinyScene(object):
    def frame(self, t):
        return Image.new("RGB", (T.W, T.H), (10, 12, 16))


class _SolidScene(object):
    def __init__(self, color=(255, 0, 0)):
        self.color = color

    def frame(self, t):
        return Image.new("RGB", (T.W, T.H), self.color)


class _BrokenAfter(object):
    """前 n 帧正常，第 n+1 帧抛错：验证失败路径不留残片、不残留线程。"""

    def __init__(self, n):
        self.n = n
        self.i = 0

    def frame(self, t):
        self.i += 1
        if self.i > self.n:
            raise RuntimeError("模拟第 %d 帧写帧失败" % self.i)
        return Image.new("RGB", (T.W, T.H), (10, 12, 16))


def _count_threads():
    return {t.ident for t in threading.enumerate()}


class SamplerThreadTests(unittest.TestCase):
    def test_stop_event_not_shadow_thread_stop(self):
        s = R._Sampler(os.getpid())
        self.assertTrue(hasattr(s, "_stop_event"))
        # 3.10~3.12 的 Thread 自带 `_stop()` 方法，hasattr 恒为真；
        # 真正要守的是「实例字典里没有 _stop」，否则会覆盖父类同名方法。
        self.assertNotIn("_stop", vars(s),
                         "`_stop` 实例属性会覆盖 Python 3.10~3.12 的 Thread._stop")
        self.assertFalse(callable(vars(s).get("_stop")),
                         "`_stop` 必须是 Event 而不是可调用对象")
        s.start()
        s.stop()
        self.assertFalse(s.is_alive())

    @unittest.skipUnless(_ffmpeg_ready(), "没有 ffmpeg，跳过渲染用例")
    def test_sampler_stopped_after_success(self):
        made = []
        orig = R._Sampler

        class Rec(orig):
            def __init__(self, *a, **k):
                super().__init__(*a, **k)
                made.append(self)

        d = tempfile.mkdtemp(prefix="r2_sampler_ok_")
        R._Sampler = Rec
        try:
            R.render_video(_TinyScene(), os.path.join(d, "a.mp4"),
                           seconds=0.4, fps=30, sample=True)
        finally:
            R._Sampler = orig
        try:
            self.assertTrue(made, "采样线程没有被启动")
            self.assertFalse(made[0].is_alive(), "渲染结束后采样线程还活着")
            self.assertGreaterEqual(made[0].summary()["samples"], 1)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    @unittest.skipUnless(_ffmpeg_ready(), "没有 ffmpeg，跳过渲染用例")
    def test_sampler_stopped_on_failure(self):
        made = []
        orig = R._Sampler

        class Rec(orig):
            def __init__(self, *a, **k):
                super().__init__(*a, **k)
                made.append(self)

        d = tempfile.mkdtemp(prefix="r2_sampler_fail_")
        R._Sampler = Rec
        try:
            with self.assertRaises(RuntimeError):
                R.render_video(_BrokenAfter(6), os.path.join(d, "b.mp4"),
                               seconds=1.0, fps=30, sample=True)
        finally:
            R._Sampler = orig
        try:
            self.assertTrue(made)
            self.assertFalse(made[0].is_alive(), "失败路径没有收采样线程")
            self.assertEqual(os.listdir(d), [])
        finally:
            shutil.rmtree(d, ignore_errors=True)


class RenderFailureTests(unittest.TestCase):
    @unittest.skipUnless(_ffmpeg_ready(), "没有 ffmpeg，跳过渲染用例")
    def test_failure_after_frame_180_leaves_nothing(self):
        d = tempfile.mkdtemp(prefix="r2_fail180_")
        try:
            with self.assertRaises(RuntimeError):
                R.render_video(_BrokenAfter(180), os.path.join(d, "c.mp4"),
                               seconds=T.SECONDS, fps=T.FPS, sample=False)
            self.assertEqual(os.listdir(d), [], "失败后留下了半截文件")
        finally:
            shutil.rmtree(d, ignore_errors=True)

    @unittest.skipUnless(_ffmpeg_ready(), "没有 ffmpeg，跳过渲染用例")
    def test_rename_failure_cleans_temp(self):
        d = tempfile.mkdtemp(prefix="r2_rename_")
        try:
            with mock.patch.object(R.P, "atomic_move_no_overwrite",
                                   side_effect=OSError("模拟定名失败")):
                with self.assertRaises(OSError):
                    R.render_video(_TinyScene(), os.path.join(d, "d.mp4"),
                                   seconds=0.3, fps=30, sample=False)
            self.assertEqual(os.listdir(d), [], "定名失败后临时 mp4 没清掉")
        finally:
            shutil.rmtree(d, ignore_errors=True)


class ExtractNoOverwriteTests(unittest.TestCase):
    @unittest.skipUnless(_ffmpeg_ready(), "没有 ffmpeg，跳过渲染用例")
    def test_first_frame_and_time_frame_refuse_overwrite(self):
        d = tempfile.mkdtemp(prefix="r2_extract_")
        try:
            mp4 = os.path.join(d, "e.mp4")
            R.render_video(_TinyScene(), mp4, seconds=0.3, fps=30, sample=False)
            png = R.first_frame_png(mp4, os.path.join(d, "first.png"))
            before = os.path.getmtime(png)
            with self.assertRaises(Exception):
                R.first_frame_png(mp4, png)
            self.assertEqual(os.path.getmtime(png), before)
            with self.assertRaises(Exception):
                R.frame_png(mp4, png, 0.0)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_cover_refuses_overwrite(self):
        d = tempfile.mkdtemp(prefix="r2_cover_")
        try:
            p = os.path.join(d, "c.png")
            R.render_cover(_TinyScene(), p)
            first = open(p, "rb").read()
            with self.assertRaises(Exception):
                R.render_cover(_TinyScene(), p)
            self.assertEqual(open(p, "rb").read(), first)
        finally:
            shutil.rmtree(d, ignore_errors=True)


class ExactMatchTests(unittest.TestCase):
    def test_special_edition_not_matched(self):
        rows = [_row(full_name="X 2026款 豪华版 特别版", car="X", year="2026款",
                     trim="豪华版 特别版", price_wan=Decimal("9.99"))]
        with self.assertRaises(audit.DataDriftError):
            lab._find(rows, "X", "2026款", "豪华版")

    def test_same_price_compares_yuan_not_wan(self):
        a = _row(full_name="Y 2026款 310", car="Y", trim="310",
                 price_wan=Decimal("7.18"), energy="纯电动",
                 cltc_ev_km=Decimal("310"))
        b = _row(full_name="Y 2026款 410", car="Y", trim="410",
                 price_wan=Decimal("7.1801"), energy="纯电动",
                 cltc_ev_km=Decimal("410"))
        self.assertEqual(scan_same_price_ev([a, b]), [],
                         "0.01 万（100 元）差价不能算同价")

    def test_duplicate_trims_fully_isolated(self):
        d = tempfile.mkdtemp(prefix="r2_dup_")
        try:
            path = os.path.join(d, "m.csv")
            cols = ["full_name", "car", "year", "trim", "price", "能源类型", "燃油标号",
                    "WLTC综合油耗(L/100km)", "CLTC纯电续航里程(km)", "长度(mm)",
                    "宽度(mm)", "驾驶辅助影像"]
            rows = [
                ["A 2026款 豪华版", "A", "2026款", "豪华版", "9.98万", "汽油", "92号",
                 "6.5", "", "4700", "1800", "倒车影像"],
                ["A 2026款 豪华版", "A", "2026款", "豪华版", "9.98万", "汽油", "92号",
                 "6.5", "", "4700", "1800", "倒车影像"],
                ["A 2026款 旗舰版", "A", "2026款", "旗舰版", "11.98万", "汽油", "92号",
                 "6.8", "", "4700", "1800", "360度全景影像"],
            ]
            import csv as _csv
            with open(path, "w", encoding="utf-8-sig", newline="") as f:
                w = _csv.writer(f)
                w.writerow(cols)
                w.writerows(rows)
            got, st = loader.load_configs(path)
            self.assertEqual(st.excluded.get("重复档位"), 2)
            self.assertEqual(st.duplicates, 1)
            self.assertEqual([r.trim for r in got], ["旗舰版"],
                             "重复档位的第一条也不许进候选")
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_placeholder_fuel_not_paired(self):
        rows = []
        for trim, energy, price, wltc, fuel in (
                ("汽油版", "汽油", "9.87", "6.2", "待定"),
                ("混动版", "油电混合", "10.47", "3.98", "待定")):
            rows.append(_row(full_name="Z %s" % trim, car="Z", trim=trim,
                             price_wan=Decimal(price), energy=energy,
                             fuel_grade=fuel,
                             wltc_l_per_100km=Decimal(wltc)))
        self.assertEqual(scan_payback_hev(rows), [])

    def test_build_data_rejects_placeholder_fuel(self):
        rows, st = _rows()
        from dataclasses import replace
        bad = [replace(r, fuel_grade="待定")
               if (r.car == "吉利星瑞" and r.trim == "i-HEV智擎混动 凌云版") else r
               for r in rows]
        with self.assertRaises(audit.DataDriftError):
            lab._build_data(_spec("xingrui"), bad, st)


class LedgerReuseTests(unittest.TestCase):
    def _make_from_run(self, mutate=None):
        rows, st = _rows()
        d = tempfile.mkdtemp(prefix="r2_from_")
        items = []
        for spec in lab.SPECS:
            data = lab._build_data(spec, rows, st)
            vid = os.path.join(d, spec["id"] + ".mp4")
            with open(vid, "wb") as f:
                f.write(("video-" + spec["id"]).encode())
            vo = os.path.join(d, spec["id"] + ".mp3")
            with open(vo, "wb") as f:
                f.write(b"x" * 3000)
            it = {
                "id": spec["id"], "name": spec["name"], "ok": True,
                "status": "complete", "video": vid, "vo": vo,
                "vo_text": spec["ledger"]["配音"],
                "render_version": lab.RENDER_VERSION,
                "source_sha256": st.sha256,
                "storyboard_sha256": lab._storyboard_sha(spec, data),
                "video_sha256": lab._sha256(vid),
                "rows": data["_rows"],
                "storyboard": json.loads(json.dumps(lab.STORYBOARD[spec["id"]])),
                "formulas": json.loads(json.dumps(lab.FORMULAS[spec["id"]])),
                "probe": {"width": T.W, "height": T.H, "frames": T.NFRAME,
                          "duration": T.SECONDS, "vcodec": "h264"},
                "cover_diff": 1.2,
            }
            items.append(it)
        if mutate:
            mutate(items)
        with open(os.path.join(d, "samples_metrics.json"), "w", encoding="utf-8") as f:
            json.dump({"items": items}, f, ensure_ascii=False)
        return d, rows, st

    def _reuse(self, from_run, st, rows, out):
        probe = {"width": T.W, "height": T.H, "frames": T.NFRAME,
                 "duration": T.SECONDS, "vcodec": "h264", "fps": "30/1"}
        with mock.patch.object(lab.R, "probe", return_value=probe), \
                mock.patch.object(lab.RV, "contact_sheet",
                                  side_effect=lambda v, p, **k: p):
            return lab._reuse_verified(from_run, out, st, rows)

    def test_reuse_ok_leaves_source_untouched(self):
        from_run, rows, st = self._make_from_run()
        out = tempfile.mkdtemp(prefix="r2_out_")
        before = {n: os.stat(os.path.join(from_run, n)).st_mtime_ns
                  for n in os.listdir(from_run)}
        try:
            items = self._reuse(from_run, st, rows, out)
            self.assertEqual(len(items), 3)
            self.assertTrue(all(i["reused_from"] == os.path.abspath(from_run)
                                for i in items))
            after = {n: os.stat(os.path.join(from_run, n)).st_mtime_ns
                     for n in os.listdir(from_run)}
            self.assertEqual(before, after, "源运行目录被写入了")
        finally:
            shutil.rmtree(from_run, ignore_errors=True)
            shutil.rmtree(out, ignore_errors=True)

    def _expect_reject(self, mutate):
        from_run, rows, st = self._make_from_run(mutate)
        out = tempfile.mkdtemp(prefix="r2_out_")
        try:
            with self.assertRaises(audit.IsolationError):
                self._reuse(from_run, st, rows, out)
        finally:
            shutil.rmtree(from_run, ignore_errors=True)
            shutil.rmtree(out, ignore_errors=True)

    def test_rejects_tampered_video(self):
        def mutate(items):
            with open(items[0]["video"], "ab") as f:
                f.write(b"tampered")
        self._expect_reject(mutate)

    def test_rejects_changed_voice_text(self):
        self._expect_reject(lambda items: items[0].update(vo_text="换了台词"))

    def test_rejects_changed_formula(self):
        self._expect_reject(lambda items: items[0]["formulas"].append(("x", "y")))

    def test_rejects_unknown_sample(self):
        self._expect_reject(lambda items: items.append(dict(items[0], id="ghost")))

    def test_rejects_failed_status(self):
        self._expect_reject(lambda items: items[0].update(status="failed", ok=False))


class ContactSheetTests(unittest.TestCase):
    @unittest.skipUnless(_ffmpeg_ready(), "没有 ffmpeg，跳过渲染用例")
    def test_grid_pixels_come_from_mp4(self):
        d = tempfile.mkdtemp(prefix="r2_sheet_")
        try:
            mp4 = os.path.join(d, "red.mp4")
            info = R.render_video(_SolidScene((255, 0, 0)), mp4, seconds=0.4,
                                  fps=30, sample=False)
            sheet = RV.contact_sheet(mp4, os.path.join(d, "g.png"),
                                     times=(0.0, 0.1, 0.2, 0.3),
                                     expect_frames=info["frames"])
            im = Image.open(sheet).convert("RGB")
            r, g, b = im.getpixel((180, 320))
            self.assertGreater(r, 200)
            self.assertLess(g, 40)
            self.assertLess(b, 40)
            with self.assertRaises(Exception):
                RV.contact_sheet(mp4, sheet)
        finally:
            shutil.rmtree(d, ignore_errors=True)


class PreflightReviewTests(unittest.TestCase):
    def _items(self):
        return [{"id": "wish", "name": "星愿同价选择",
                 "slot_key": lab.slot_key(_spec("wish")), "video": "v.mp4",
                 "probe": {"width": T.W, "height": T.H, "frames": 288,
                           "duration": 9.6, "has_audio": True, "bytes": 123,
                           "vcodec": "h264", "acodec": "aac"},
                 "cover_diff": 1.4, "status": "complete"}]

    def _pre(self):
        return {"mode": "new", "items": {
            lab.slot_key(_spec("wish")): {
                "ok": True, "fails": [],
                "metrics": {"frames": 288, "duration": 9.6, "size": "1080x1920",
                            "audio": True, "bytes": 123, "cover_diff": 1.4}}}}

    def test_check_preflight_missing_and_mismatch(self):
        items = self._items()
        exp = [{"id": "wish", "slot": items[0]["slot_key"],
                "probe": items[0]["probe"], "cover_diff": 1.4}]
        self.assertFalse(RV.check_preflight(None, exp)["ok"])
        self.assertTrue(RV.check_preflight(self._pre(), exp)["ok"])
        bad = self._pre()
        list(bad["items"].values())[0]["metrics"]["frames"] = 287
        res = RV.check_preflight(bad, exp)
        self.assertFalse(res["ok"])
        self.assertTrue(any("帧数" in p for p in res["problems"]))
        wrong_batch = self._pre()
        wrong_batch["items"]["2026-12-20_0700"] = wrong_batch["items"].pop(
            lab.slot_key(_spec("wish")))
        self.assertFalse(RV.check_preflight(wrong_batch, exp)["ok"])

    def test_html_flags_missing_preflight_and_refuses_overwrite(self):
        d = tempfile.mkdtemp(prefix="r2_html_")
        try:
            page = os.path.join(d, "p.html")
            RV.build_html(d, self._items(), page, preflight=None)
            with open(page, encoding="utf-8") as f:
                text = f.read()
            self.assertIn("未关联同批 preflight", text)
            with self.assertRaises(audit.IsolationError):
                RV.build_html(d, self._items(), page, preflight=self._pre())
        finally:
            shutil.rmtree(d, ignore_errors=True)


class SelfcheckDiffTests(unittest.TestCase):
    def test_snapshot_diff_counts_by_ext(self):
        d = tempfile.mkdtemp(prefix="r2_snap_")
        try:
            for n in ("a.png", "b.jpg"):
                with open(os.path.join(d, n), "wb") as f:
                    f.write(b"1")
            before = SC._snapshot(d)
            with open(os.path.join(d, "c.png"), "wb") as f:
                f.write(b"22")
            os.remove(os.path.join(d, "b.jpg"))
            with open(os.path.join(d, "a.png"), "wb") as f:
                f.write(b"333")
            diff = SC.diff_snapshots(before, SC._snapshot(d))
            self.assertEqual(diff["added"], ["c.png"])
            self.assertEqual(diff["deleted"], ["b.jpg"])
            self.assertEqual(diff["modified"], ["a.png"])
            self.assertEqual(diff["added_by_ext"], {".png": 1})
            self.assertEqual(diff["deleted_by_ext"], {".jpg": 1})
            self.assertEqual(diff["modified_by_ext"], {".png": 1})
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
