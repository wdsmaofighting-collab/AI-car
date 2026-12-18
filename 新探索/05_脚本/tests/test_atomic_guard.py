# -*- coding: utf-8 -*-
"""PROD-SAFETY-007 验收：原子占位、视频路径隔离、回执机制启用、发布闸门端到端。

全部使用临时目录；不读写真实成片/素材目录，不启动浏览器，不访问外部平台。
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import publish_gate  # noqa: E402
from core.paths import (  # noqa: E402
    ImageTargetExists, atomic_move_no_overwrite, image_dir, image_dir_scope,
    open_image_target, reserve_video_target, settle_target, video_dir,
    video_dir_scope,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

try:  # forms._kit 依赖 Pillow：CI 通过 pip install pillow 提供，缺失时跳过相关用例
    import PIL  # noqa: F401
    HAS_PIL = True
except Exception:  # noqa: BLE001
    HAS_PIL = False

# 子进程用的独占创建脚本：成功退出 0，被占用退出 3
WORKER = r"""
import sys
sys.path.insert(0, r"{root}")
from core.paths import ImageTargetExists, open_image_target
try:
    with open_image_target(r"{directory}", "{name}") as (path, fp):
        fp.write(b"payload")
except ImageTargetExists:
    sys.exit(3)
sys.exit(0)
"""


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class AtomicImageTargetTests(unittest.TestCase):
    """A：图片目标必须原子占位，竞争最多一个成功。"""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="p7_img_")

    def test_exclusive_create_blocks_second_writer(self):
        with open_image_target(self.dir, "a.png") as (path, fp):
            fp.write(b"first")
        before = _sha(path)
        with self.assertRaises(ImageTargetExists):
            with open_image_target(self.dir, "a.png"):
                pass
        self.assertEqual(_sha(path), before, "既有文件内容不得变化")

    def test_write_failure_removes_only_reserved_file(self):
        with self.assertRaises(RuntimeError):
            with open_image_target(self.dir, "boom.png") as (path, fp):
                fp.write(b"partial")
                raise RuntimeError("模拟编码器异常")
        self.assertFalse(os.path.exists(path), "写入中断后必须清掉本进程的占位文件")

    def test_write_failure_keeps_existing_file(self):
        with open_image_target(self.dir, "keep.png") as (path, fp):
            fp.write(b"original")
        before = _sha(path)
        with self.assertRaises(ImageTargetExists):
            with open_image_target(self.dir, "keep.png") as (p2, fp2):
                fp2.write(b"overwrite")
        self.assertEqual(_sha(path), before)

    def test_thread_race_single_winner(self):
        results = []
        lock = threading.Lock()

        def worker(i):
            try:
                with open_image_target(self.dir, "race.png") as (p, fp):
                    fp.write(("thread-%d" % i).encode())
                ok = True
            except ImageTargetExists:
                ok = False
            with lock:
                results.append(ok)

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(sum(1 for r in results if r), 1, "线程竞争只能有一个成功")
        self.assertEqual(len(results), 8)

    def test_process_race_single_winner(self):
        script = WORKER.format(root=ROOT, directory=self.dir, name="proc.png")
        procs = [
            subprocess.Popen([sys.executable, "-c", script],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            for _ in range(4)
        ]
        codes = [p.wait(timeout=120) for p in procs]
        self.assertEqual(codes.count(0), 1, "进程竞争只能有一个成功：%r" % codes)
        self.assertEqual(codes.count(3), 3, "其余进程必须得到占用错误：%r" % codes)

    def test_settle_is_atomic_and_never_overwrites(self):
        src = os.path.join(self.dir, "tmp.png")
        with open(src, "wb") as fh:
            fh.write(b"new")
        dst = os.path.join(self.dir, "final.png")
        settle_target(src, dst)
        self.assertEqual(open(dst, "rb").read(), b"new")
        self.assertFalse(os.path.exists(src))

        src2 = os.path.join(self.dir, "tmp2.png")
        with open(src2, "wb") as fh:
            fh.write(b"other")
        before = _sha(dst)
        with self.assertRaises(ImageTargetExists):
            settle_target(src2, dst)
        self.assertEqual(_sha(dst), before, "settle 目标已存在时不得覆盖")
        self.assertTrue(os.path.exists(src2), "失败时源文件保留，便于排查")

    def test_atomic_move_across_names_still_exclusive(self):
        a = os.path.join(self.dir, "a.bin")
        b = os.path.join(self.dir, "b.bin")
        with open(a, "wb") as fh:
            fh.write(b"A")
        with open(b, "wb") as fh:
            fh.write(b"B")
        with self.assertRaises(ImageTargetExists):
            atomic_move_no_overwrite(a, b)
        self.assertEqual(open(b, "rb").read(), b"B")

    def test_rejects_traversal_names(self):
        for bad in ("", "..\\x.png", "../x.png", "a/b.png", "."):
            with self.assertRaises(ValueError):
                with open_image_target(self.dir, bad):
                    pass

    def test_scope_isolates_task_directories(self):
        other = tempfile.mkdtemp(prefix="p7_img2_")
        with image_dir_scope(self.dir):
            self.assertEqual(image_dir(), self.dir)
            with open_image_target(image_dir(), "x.png") as (p, fp):
                fp.write(b"1")
            first = p
        with image_dir_scope(other):
            self.assertEqual(image_dir(), other)
            with open_image_target(image_dir(), "x.png") as (p2, fp2):
                fp2.write(b"2")
            second = p2
        self.assertNotEqual(first, second, "不同任务目录互不串扰")
        self.assertEqual(open(first, "rb").read(), b"1")


class VideoPathContractTests(unittest.TestCase):
    """B：视频目录来自冻结上下文，目标已存在即 fail closed。"""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="p7_vid_")

    def test_video_dir_scope_and_restore(self):
        before = video_dir()
        with video_dir_scope(self.dir):
            self.assertEqual(video_dir(), self.dir)
        self.assertEqual(video_dir(), before)

    def test_video_dir_scope_rejects_relative(self):
        with self.assertRaises(ValueError):
            with video_dir_scope("相对目录"):
                pass

    def test_reserve_video_target_exclusive(self):
        path = reserve_video_target(self.dir, "v.mp4")
        self.assertTrue(os.path.exists(path))
        self.assertEqual(os.path.getsize(path), 0)
        with self.assertRaises(ImageTargetExists):
            reserve_video_target(self.dir, "v.mp4")

    @unittest.skipUnless(HAS_PIL, "需要 Pillow（forms._kit 依赖），缺失时跳过")
    def test_video_kit_uses_scope(self):
        from forms._kit import video_kit

        with video_dir_scope(self.dir):
            self.assertEqual(os.path.abspath(video_kit.video_dir()),
                             os.path.abspath(self.dir))

    @unittest.skipUnless(HAS_PIL, "需要 Pillow（forms._kit 依赖），缺失时跳过")
    def test_video_kit_refuses_existing_target(self):
        from forms._kit import video_kit

        target = os.path.join(self.dir, "img.png")
        with open(target, "wb") as fh:
            fh.write(b"png-placeholder")
        # 预置同名成片：必须在任何合成/配音之前就拒绝，不发起网络请求
        mp4 = os.path.join(self.dir, "img.mp4")
        with open(mp4, "wb") as fh:
            fh.write(b"existing-mp4")
        before = _sha(mp4)
        res = video_kit.compose(target, {"配音": "这是一条足够长的口播文案"},
                                out_dir=self.dir)
        self.assertFalse(res.get("ok"))
        self.assertIn("已存在", res.get("reason", ""))
        self.assertEqual(_sha(mp4), before, "不得覆盖既有成片")

    def test_frozen_output_paths_include_video_dir(self):
        from core.workflow.content import frozen_output_paths

        payload = {"output_paths": {
            "imgdir": self.dir, "outdir": self.dir,
            "videodir": os.path.join(self.dir, "新形态"),
        }}
        roots = frozen_output_paths(payload)
        self.assertEqual(roots["videodir"], os.path.join(self.dir, "新形态"))

    def test_output_roots_freezes_video_dir(self):
        from core.workflow.snapshot import output_roots

        roots = output_roots(self.dir, "本周", "2026-12-21至12-27")
        self.assertTrue(roots["videodir"].endswith(os.path.join("新形态")))
        self.assertTrue(os.path.isabs(roots["videodir"]))


class MechanismMarkerTests(unittest.TestCase):
    """C：机制启用状态显式化，缺失/损坏一律 fail closed。"""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="p7_gate_")
        self.runtime = os.path.join(self.root, "runtime")
        self.video = os.path.join(self.root, "v.mp4")
        with open(self.video, "wb") as fh:
            fh.write(b"video")
        self.report = os.path.join(self.root, "preflight.json")
        self.key = "2026-12-21_0700"
        self._write_report()

    def _write_report(self, ok=True):
        with open(self.report, "w", encoding="utf-8") as fh:
            json.dump({"frame_checked": True,
                       "items": {self.key: {"ok": ok, "fails": [] if ok else ["坏"]}}},
                      fh, ensure_ascii=False)

    def _write_receipt(self):
        self._write_report()
        return publish_gate.write_receipt(
            task_id="t1", period="本周", week="2026-12-21至12-27", key=self.key,
            video_path=self.video, report_path=self.report, runtime=self.runtime)

    def _check(self, **kw):
        return publish_gate.check_receipt(
            self.key, "本周", "2026-12-21至12-27", self.video,
            runtime=self.runtime, **kw)

    def test_fresh_runtime_is_missing_mechanism(self):
        self.assertEqual(publish_gate.mechanism_state(self.runtime), "missing")
        self.assertEqual(self._check()[0], "invalid")
        self.assertEqual(self._check(allow_legacy=True)[0], "missing")

    def test_write_receipt_enables_mechanism(self):
        self._write_receipt()
        self.assertEqual(publish_gate.mechanism_state(self.runtime), "enabled")
        self.assertEqual(self._check()[0], "ok")

    def test_enabled_but_missing_receipt_is_invalid(self):
        self._write_receipt()
        other_key = "2026-12-21_1100"
        state, _ = publish_gate.check_receipt(
            other_key, "本周", "2026-12-21至12-27", self.video, runtime=self.runtime)
        self.assertEqual(state, "invalid", "机制已启用时缺回执必须拒绝")

    def test_corrupt_marker_is_invalid(self):
        self._write_receipt()
        with open(publish_gate.mechanism_path(self.runtime), "w", encoding="utf-8") as fh:
            fh.write("{broken")
        self.assertEqual(publish_gate.mechanism_state(self.runtime), "invalid")
        self.assertEqual(self._check()[0], "invalid")

    def test_unknown_marker_schema_is_invalid(self):
        path = publish_gate.mechanism_path(self.runtime)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"schema": 99, "enabled": True, "mechanism": "publish-receipt"}, fh)
        self.assertEqual(publish_gate.mechanism_state(self.runtime), "invalid")

    def test_disabled_marker_is_invalid(self):
        path = publish_gate.mechanism_path(self.runtime)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"schema": 1, "enabled": False, "mechanism": "publish-receipt"}, fh)
        self.assertEqual(publish_gate.mechanism_state(self.runtime), "invalid")

    def test_only_tmp_leftovers_do_not_enable_legacy_fallback(self):
        gates = publish_gate.gates_root(self.runtime)
        os.makedirs(gates, exist_ok=True)
        with open(os.path.join(gates, "partial.tmp"), "w", encoding="utf-8") as fh:
            fh.write("{}")
        # 只有 .tmp：没有标记也没有正式回执 → 默认拒绝，不能当成“历史任务”
        self.assertEqual(self._check()[0], "invalid")

    def test_tmp_file_is_never_consumed(self):
        self._write_receipt()
        path = publish_gate.receipt_path("本周", "2026-12-21至12-27", self.key, self.runtime)
        with open(path + ".deadbeef.tmp", "w", encoding="utf-8") as fh:
            fh.write("{}")
        self.assertEqual(self._check()[0], "ok")


class PublishGateEndToEndTests(unittest.TestCase):
    """D：发布闸门端到端（无浏览器、无网络、无平台调用）。"""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="p7_pub_")
        self.out = os.path.join(self.root, "本周_2026-12-21至12-27")
        self.vdir = os.path.join(self.out, "新形态")
        os.makedirs(self.vdir)
        self.runtime = os.path.join(self.root, "runtime")
        os.environ["AI_CAR_RUNTIME_DIR"] = self.runtime
        self.video = os.path.join(self.vdir, "条目.mp4")
        with open(self.video, "wb") as fh:
            fh.write(b"mp4-bytes")
        self.report = os.path.join(self.root, "report.json")
        self.rec = {"日期": "2026-12-21", "时点": "07:00",
                    "短标题": "国产车企销量十强", "视频文件名": "条目.mp4"}
        self.key = "2026-12-21_0700"

    def tearDown(self):
        os.environ.pop("AI_CAR_RUNTIME_DIR", None)
        os.environ.pop("AI_CAR_PUBLISH_LEGACY_GATE", None)

    def _report(self, ok=True):
        with open(self.report, "w", encoding="utf-8") as fh:
            json.dump({"frame_checked": True,
                       "items": {self.key: {"ok": ok, "fails": [] if ok else ["坏"]}}},
                      fh, ensure_ascii=False)

    def _receipt(self, video=None):
        self._report()
        return publish_gate.write_receipt(
            task_id="content-x", period="本周", week="2026-12-21至12-27",
            key=self.key, video_path=video or self.video,
            report_path=self.report, runtime=self.runtime)

    def _gate(self, rec=None, ctx=None):
        import publish_lib

        return publish_lib._preflight_gate(rec or self.rec, ctx or {
            "period": "本周", "week": "2026-12-21至12-27",
            "out": self.out, "videodir": self.vdir,
        })

    def test_pass_with_valid_receipt(self):
        self._receipt()
        self.assertEqual(self._gate(), "")

    def test_no_receipt_no_marker_blocks(self):
        msg = self._gate()
        self.assertTrue(msg, "无回执且机制未启用时必须拒绝")
        self.assertIn("回执", msg)

    def test_legacy_opt_in_allows_old_preflight(self):
        legacy = {"frame_checked": True,
                  "items": {self.key: {"ok": True, "fails": []}}}
        with open(os.path.join(self.out, "_preflight.json"), "w", encoding="utf-8") as fh:
            json.dump(legacy, fh)
        os.environ["AI_CAR_PUBLISH_LEGACY_GATE"] = "1"
        self.assertEqual(self._gate(), "")
        legacy["items"][self.key]["ok"] = False
        legacy["items"][self.key]["fails"] = ["尺寸不对"]
        with open(os.path.join(self.out, "_preflight.json"), "w", encoding="utf-8") as fh:
            json.dump(legacy, fh)
        self.assertIn("未过", self._gate())

    def test_legacy_flag_does_not_bypass_enabled_mechanism(self):
        self._receipt()
        os.environ["AI_CAR_PUBLISH_LEGACY_GATE"] = "1"
        other = dict(self.rec, 时点="11:00")
        msg = self._gate(rec=other)
        self.assertIn("回执", msg)

    def test_period_drift_blocks(self):
        self._receipt()
        msg = self._gate(ctx={"period": "上周", "week": "2026-12-21至12-27",
                              "out": self.out, "videodir": self.vdir})
        self.assertTrue(msg)

    def test_same_key_other_video_blocks(self):
        self._receipt()
        other = os.path.join(self.vdir, "别的.mp4")
        with open(other, "wb") as fh:
            fh.write(b"another")
        msg = self._gate(rec=dict(self.rec, 视频文件名="别的.mp4"))
        self.assertIn("不一致", msg)

    def test_pubdir_divergence_blocks(self):
        self._receipt()
        pubdir = os.path.join(self.out, "_发布版")
        os.makedirs(pubdir)
        with open(os.path.join(pubdir, "条目.mp4"), "wb") as fh:
            fh.write(b"different-bytes")
        msg = self._gate()
        self.assertIn("非指定目录", msg)

    def test_report_item_failure_blocks(self):
        self._receipt()
        self._report(ok=False)  # 报告变了：哈希不再匹配
        msg = self._gate()
        self.assertTrue(msg)

    def test_missing_video_blocks(self):
        self._receipt()
        os.remove(self.video)
        msg = self._gate()
        self.assertTrue(msg)

    def test_do_one_does_not_touch_browser_when_gate_fails(self):
        import publish_lib

        out = publish_lib.do_one(self.rec, ctx={
            "period": "本周", "week": "2026-12-21至12-27",
            "out": self.out, "videodir": self.vdir,
        })
        self.assertTrue(out.startswith("FAIL(preflight)"))


class ImportSideEffectTests(unittest.TestCase):
    """E：渲染模块 import 时不得创建目录。"""

    def test_compare_render_has_no_makedirs_at_import(self):
        with open(os.path.join(ROOT, "forms", "compare", "render.py"), encoding="utf-8") as fh:
            text = fh.read()
        self.assertNotIn("os.makedirs(C.IMGDIR", text)


if __name__ == "__main__":
    unittest.main()
