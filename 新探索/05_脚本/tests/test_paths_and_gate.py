# -*- coding: utf-8 -*-
"""F9 / F10 / F13 验收测试。

- F9  图片落盘路径来自显式任务上下文，且目标已存在时拒绝覆盖；
- F10 发布闸门消费任务回执，身份/内容/时效任一不符即 fail closed；
- F13 预检超时入参严格校验，非法值在启动子进程前就被拒绝。
"""
import datetime
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import publish_gate  # noqa: E402
from core.paths import (  # noqa: E402
    ImageTargetExists, image_dir, image_dir_scope, prepare_image_target,
    safe_image_target,
)
from core.workflow import content as content_module  # noqa: E402
from core.workflow.content import (  # noqa: E402
    HumanInterventionRequired, run_preflight,
)


class ImageTargetGuardTests(unittest.TestCase):
    """F9：分配目标路径时绝不覆盖既有文件。"""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="ai_car_paths_")

    def test_returns_path_when_free(self):
        target = safe_image_target(self.tmp, "图_1.png")
        self.assertEqual(target, os.path.join(self.tmp, "图_1.png"))

    def test_existing_target_raises_instead_of_overwrite(self):
        target = safe_image_target(self.tmp, "已有.png")
        with open(target, "w", encoding="utf-8") as handle:
            handle.write("old")
        with self.assertRaises(ImageTargetExists) as ctx:
            safe_image_target(self.tmp, "已有.png")
        self.assertEqual(ctx.exception.path, target)
        with open(target, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "old", "既有文件不得被改写")

    def test_rejects_path_traversal_and_empty(self):
        for bad in ("", "..\\x.png", "../x.png", "a/b.png", "a\\b.png"):
            with self.assertRaises(ValueError):
                safe_image_target(self.tmp, bad)

    def test_prepare_creates_missing_directory(self):
        nested = os.path.join(self.tmp, "a", "b")
        target = prepare_image_target(nested, "x.png")
        self.assertTrue(os.path.isdir(nested))
        self.assertFalse(os.path.exists(target))

    def test_scope_overrides_and_restores(self):
        before = image_dir()
        with image_dir_scope(self.tmp):
            self.assertEqual(image_dir(), self.tmp)
        self.assertEqual(image_dir(), before)

    def test_scope_rejects_relative_dir(self):
        with self.assertRaises(ValueError):
            with image_dir_scope("相对目录"):
                pass


class RenderSiteStaticTests(unittest.TestCase):
    """F9：五个形态渲染器 + _kit 落盘点都必须走独占创建（原子占位）。"""

    FILES = (
        os.path.join("forms", "_kit", "recipes.py"),
        os.path.join("forms", "compare", "render.py"),
        os.path.join("forms", "corp_rank", "render.py"),
        os.path.join("forms", "rank", "render.py"),
        os.path.join("forms", "review_rank", "render.py"),
        os.path.join("forms", "single", "render.py"),
    )

    def setUp(self):
        self.root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    def test_no_direct_imgdir_join(self):
        for rel in self.FILES:
            with open(os.path.join(self.root, rel), encoding="utf-8") as handle:
                text = handle.read()
            self.assertIn("open_image_target(", text, rel)
            self.assertNotIn("os.path.join(C.IMGDIR", text, rel)
            self.assertNotIn(".save(out)", text, rel)

    def test_api_image_accepts_explicit_imgdir(self):
        with open(os.path.join(self.root, "api", "image.py"), encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("imgdir=None", text)
        self.assertIn("image_dir_scope(", text)
        self.assertIn("settle_target(", text)
        self.assertNotIn("os.replace(", text)


class PublishReceiptTests(unittest.TestCase):
    """F10：回执身份、内容、时效任一不符都必须拒绝。"""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="ai_car_gate_")
        self.runtime = os.path.join(self.root, "runtime")
        self.reports = os.path.join(self.root, "reports")
        os.makedirs(self.reports)
        self.video = os.path.join(self.root, "v.mp4")
        with open(self.video, "wb") as handle:
            handle.write(b"video-bytes")
        self.report = os.path.join(self.reports, "preflight.json")
        self.kwargs = dict(
            task_id="content-abc", period="本周", week="2026-12-21至12-27",
            key="2026-12-21_0700",
        )
        self._write_report(ok=True)

    def _write_report(self, ok=True, frame_checked=True):
        payload = {
            "frame_checked": frame_checked,
            "items": {self.kwargs["key"]: {"ok": ok, "fails": [] if ok else ["尺寸不对"]}},
        }
        with open(self.report, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False)

    def _write(self, **overrides):
        params = dict(
            task_id=self.kwargs["task_id"], period=self.kwargs["period"],
            week=self.kwargs["week"], key=self.kwargs["key"],
            video_path=self.video, report_path=self.report, runtime=self.runtime,
        )
        params.update(overrides)
        return publish_gate.write_receipt(**params)

    def _check(self, **overrides):
        params = dict(
            key=self.kwargs["key"], period=self.kwargs["period"],
            week=self.kwargs["week"], video_path=self.video, runtime=self.runtime,
        )
        params.update(overrides)
        return publish_gate.check_receipt(**params)

    def test_valid_receipt_passes(self):
        path = self._write()
        self.assertTrue(os.path.isfile(path))
        state, reason = self._check()
        self.assertEqual(state, "ok", reason)

    def test_missing_receipt_defaults_to_reject(self):
        # 机制未启用（全新 runtime）时默认也拒绝；只有显式 allow_legacy 才回旧闸门
        state, _ = self._check()
        self.assertEqual(state, "invalid")
        state, _ = self._check(allow_legacy=True)
        self.assertEqual(state, "missing")

    def test_identity_mismatch_rejected(self):
        self._write()
        for override in ({"key": "2026-12-21_1100"}, {"period": "上周"},
                         {"week": "2026-12-28至01-03"}):
            state, _ = self._check(**override)
            self.assertEqual(state, "invalid", override)

    def test_video_changed_rejected(self):
        self._write()
        with open(self.video, "ab") as handle:
            handle.write(b"tampered")
        state, reason = self._check()
        self.assertEqual(state, "invalid")
        self.assertIn("视频", reason)

    def test_report_changed_rejected(self):
        self._write()
        self._write_report(ok=False)
        state, reason = self._check()
        self.assertEqual(state, "invalid")
        self.assertIn("报告", reason)

    def test_report_item_not_ok_rejected_even_if_hash_matches(self):
        self._write_report(ok=False)
        self._write()  # 用不合格的报告写回执：哈希一致但条目未过
        state, reason = self._check()
        self.assertEqual(state, "invalid")
        self.assertIn("未通过", reason)

    def test_frame_skipped_receipt_rejected(self):
        self._write(frame_checked=False)
        state, reason = self._check()
        self.assertEqual(state, "invalid")
        self.assertIn("抽帧", reason)

    def test_expired_receipt_rejected(self):
        old = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=80)
        self._write(generated_at=old.isoformat(timespec="seconds"))
        state, reason = self._check()
        self.assertEqual(state, "invalid")
        self.assertIn("过期", reason)

    def test_future_receipt_rejected(self):
        future = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=2)
        self._write(generated_at=future.isoformat(timespec="seconds"))
        state, _ = self._check()
        self.assertEqual(state, "invalid")

    def test_corrupt_receipt_rejected(self):
        path = self._write()
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("{not json")
        state, _ = self._check()
        self.assertEqual(state, "invalid")

    def test_rejects_illegal_key_in_receipt_path(self):
        with self.assertRaises(ValueError):
            publish_gate.receipt_path("本周", "2026-12-21至12-27", "../escape")

    def test_publish_lib_delegates_to_receipt(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, "publish_lib.py"), encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("publish_gate.check_receipt", text)
        self.assertIn('state == "invalid"', text)


class StrictPreflightTimeoutTests(unittest.TestCase):
    """F13：超时类型严格，且在启动子进程前失败。"""

    def test_accepts_plain_int(self):
        self.assertEqual(content_module._strict_timeout(900), 900)
        self.assertEqual(content_module._strict_timeout(1), 1)
        self.assertEqual(content_module._strict_timeout(7200), 7200)

    def test_rejects_bool_float_string(self):
        for bad in (True, False, 7200.9, 900.0, "900", None):
            with self.assertRaises(HumanInterventionRequired, msg=repr(bad)):
                content_module._strict_timeout(bad)

    def test_rejects_out_of_range(self):
        for bad in (0, -1, 7201):
            with self.assertRaises(HumanInterventionRequired, msg=repr(bad)):
                content_module._strict_timeout(bad)

    def test_run_preflight_fails_before_spawning(self):
        calls = []

        def fake_run(*args, **kwargs):  # pragma: no cover - 不应被调用
            calls.append((args, kwargs))
            raise AssertionError("子进程不应被启动")

        original = content_module.subprocess.run
        content_module.subprocess.run = fake_run
        try:
            for bad in (True, 900.5, "900"):
                with self.assertRaises(HumanInterventionRequired):
                    run_preflight(["echo"], os.getcwd(), bad)
        finally:
            content_module.subprocess.run = original
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
