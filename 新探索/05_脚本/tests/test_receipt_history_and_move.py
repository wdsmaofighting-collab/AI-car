# -*- coding: utf-8 -*-
"""PROD-SAFETY-008 验收：回执历史不可变归档、跨卷安全落定、视频目录唯一来源。

全部使用临时目录与合成文件；不读写真实成片/素材，不启动浏览器，不访问网络。
"""
import datetime
import errno
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import publish_gate  # noqa: E402
from core.paths import (  # noqa: E402
    AtomicPublishUnsupported, ImageTargetExists, atomic_move_no_overwrite,
    is_transient_target, list_transient_files, part_path, settle_target,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PERIOD = "本周"
WEEK = "2026-12-21至12-27"
KEY = "2026-12-21_0700"
VIDEO_NAME = "条目.mp4"

_WORKER = r"""
import sys
sys.path.insert(0, r"{root}")
from core import publish_gate
runtime, video, report, key = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
try:
    publish_gate.write_receipt(
        task_id="content-" + key, period="{period}", week="{week}", key=key,
        video_path=video, report_path=report, runtime=runtime,
        generated_at="2026-12-18T05:00:00+00:00")
except Exception as exc:
    print("ERR", type(exc).__name__, exc)
    sys.exit(3)
print("OK")
"""


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _read(path):
    with open(path, "rb") as fh:
        return fh.read()


def _write(path, data=b"payload"):
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(data)
    return path


class ReceiptHistoryTests(unittest.TestCase):
    """A：同 key 重写必须先把旧回执归档，历史不可覆盖、不可被 checker 消费。"""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="p8_hist_")
        self.runtime = os.path.join(self.root, "runtime")
        self.video = _write(os.path.join(self.root, "v.mp4"), b"video-1")
        self.report = os.path.join(self.root, "report.json")
        with open(self.report, "w", encoding="utf-8") as fh:
            json.dump({"frame_checked": True,
                       "items": {KEY: {"ok": True, "fails": []}}}, fh)

    def _write_receipt(self, task_id="content-a"):
        return publish_gate.write_receipt(
            task_id=task_id, period=PERIOD, week=WEEK, key=KEY,
            video_path=self.video, report_path=self.report,
            runtime=self.runtime, generated_at="2026-12-18T05:00:00+00:00")

    def test_mechanism_marker_initialization_is_multiprocess_safe(self):
        runtime = self.runtime
        # The lock-free mutation must reach the writer-count assertion rather
        # than fail earlier because the runtime parent directory is absent.
        os.makedirs(runtime, exist_ok=True)
        root = ROOT
        script = r"""
import os
import sys
import time
sys.path.insert(0, r"{root}")
from core import publish_gate
runtime = sys.argv[1]
original = publish_gate._atomic_write_json
def delayed_atomic_write(path, payload):
    if path == publish_gate.mechanism_path(runtime):
        marker = os.path.join(runtime, "mechanism-writer-" + str(os.getpid()))
        with open(marker, "w", encoding="ascii") as stream:
            stream.write("entered")
        time.sleep(0.4)
    return original(path, payload)
publish_gate._atomic_write_json = delayed_atomic_write
try:
    publish_gate.enable_mechanism(runtime)
    assert publish_gate.mechanism_state(runtime) == "enabled"
except Exception as exc:
    print("ERR", type(exc).__name__, exc)
    sys.exit(3)
finally:
    publish_gate._atomic_write_json = original
print("OK")
""".format(root=root)
        processes = [
            subprocess.Popen(
                [sys.executable, "-c", script, runtime],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            for _ in range(8)
        ]
        results = [proc.communicate(timeout=20)[0] for proc in processes]
        codes = [proc.returncode for proc in processes]
        self.assertEqual(codes, [0] * len(processes), results)
        self.assertEqual(publish_gate.mechanism_state(runtime), "enabled")
        writers = [name for name in os.listdir(runtime)
                   if name.startswith("mechanism-writer-")]
        self.assertEqual(
            len(writers), 1,
            "并发初始化必须只有一个进程进入标记写入临界区：%r" % writers)

    def test_key_lock_retries_windows_permission_error_during_contention(self):
        lock_path = publish_gate.receipt_path(
            PERIOD, WEEK, KEY, self.runtime) + publish_gate.LOCK_SUFFIX
        os.makedirs(os.path.dirname(lock_path), exist_ok=True)
        _write(lock_path, b"held-by-other-process")
        real_open = os.open
        attempts = []

        def contend_once(path, flags, mode=0o777):
            if path == lock_path and not attempts:
                attempts.append("permission-error")
                raise PermissionError(errno.EACCES, "sharing violation", path)
            if path == lock_path and os.path.exists(path):
                # Simulate the competing process releasing its lock between
                # our retry attempts.
                os.unlink(path)
                attempts.append("released")
            return real_open(path, flags, mode)

        with mock.patch("core.publish_gate.os.open", side_effect=contend_once):
            with publish_gate._key_lock(
                    publish_gate.receipt_path(PERIOD, WEEK, KEY, self.runtime),
                    self.runtime, timeout=1.0):
                self.assertTrue(os.path.exists(lock_path))
        self.assertEqual(attempts, ["permission-error", "released"])
        self.assertFalse(os.path.exists(lock_path), "锁退出后不得残留")

    def test_key_lock_retries_file_exists_even_if_lock_disappears(self):
        lock_path = publish_gate.receipt_path(
            PERIOD, WEEK, KEY, self.runtime) + publish_gate.LOCK_SUFFIX
        os.makedirs(os.path.dirname(lock_path), exist_ok=True)
        _write(lock_path, b"held-by-other-process")
        real_open = os.open
        attempts = []

        def disappear_after_exclusive_conflict(path, flags, mode=0o777):
            if path == lock_path and not attempts:
                attempts.append("file-exists")
                os.unlink(path)
                raise FileExistsError(errno.EEXIST, "file exists", path)
            if path == lock_path:
                attempts.append("reacquired")
            return real_open(path, flags, mode)

        with mock.patch("core.publish_gate.os.open",
                        side_effect=disappear_after_exclusive_conflict):
            with publish_gate._key_lock(
                    publish_gate.receipt_path(PERIOD, WEEK, KEY, self.runtime),
                    self.runtime, timeout=1.0):
                self.assertTrue(os.path.exists(lock_path))
        self.assertEqual(attempts, ["file-exists", "reacquired"])
        self.assertFalse(os.path.exists(lock_path), "锁退出后不得残留")

    def test_key_lock_permission_error_without_lock_path_fails_closed(self):
        lock_path = publish_gate.receipt_path(
            PERIOD, WEEK, KEY, self.runtime) + publish_gate.LOCK_SUFFIX
        real_open = os.open

        def denied_open(path, flags, mode=0o777):
            if path == lock_path:
                raise PermissionError(errno.EACCES, "access denied", path)
            return real_open(path, flags, mode)

        with mock.patch("core.publish_gate.os.open", side_effect=denied_open):
            with self.assertRaises(PermissionError):
                with publish_gate._key_lock(
                        publish_gate.receipt_path(PERIOD, WEEK, KEY, self.runtime),
                        self.runtime, timeout=0.1):
                    self.fail("权限错误不得进入临界区")

    def test_first_write_has_no_history(self):
        self._write_receipt()
        self.assertEqual(
            publish_gate.receipt_history_entries(PERIOD, WEEK, KEY, self.runtime), [])

    def test_second_write_archives_previous_bytes(self):
        self._write_receipt("content-a")
        current = publish_gate.receipt_path(PERIOD, WEEK, KEY, self.runtime)
        before = _sha(current)
        self._write_receipt("content-b")
        entries = publish_gate.receipt_history_entries(PERIOD, WEEK, KEY, self.runtime)
        self.assertEqual(len(entries), 1)
        self.assertEqual(_sha(entries[0]), before, "归档必须是旧回执的原始字节")
        with open(current, encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["task_id"], "content-b")

    def test_archived_payload_keeps_full_identity(self):
        self._write_receipt("content-a")
        self._write_receipt("content-b")
        entries = publish_gate.receipt_history_entries(PERIOD, WEEK, KEY, self.runtime)
        with open(entries[0], encoding="utf-8") as fh:
            data = json.load(fh)
        for field in ("task_id", "period", "week", "key", "video_path",
                      "video_sha256", "report_sha256", "generated_at"):
            self.assertIn(field, data)
        self.assertEqual(data["task_id"], "content-a")
        self.assertEqual(data["video_sha256"], _sha(self.video))

    def test_history_name_collision_does_not_overwrite(self):
        folder = publish_gate.receipt_history_dir(PERIOD, WEEK, KEY, self.runtime)
        os.makedirs(folder, exist_ok=True)
        self._write_receipt("content-a")
        current = publish_gate.receipt_path(PERIOD, WEEK, KEY, self.runtime)
        digest = _sha(current)
        moment = datetime.datetime(2026, 12, 18, 5, 0, 0)
        first, first_digest = publish_gate.archive_receipt(
            PERIOD, WEEK, KEY, runtime=self.runtime, moment=moment)
        self.assertEqual(first_digest, digest)
        stem = os.path.basename(first)[: -len(".json")]
        occupied = []
        for suffix in ("", "-1", "-2"):
            occupied.append(_write(os.path.join(folder, stem + suffix + ".json"),
                                   b"occupied"))
        second, second_digest = publish_gate.archive_receipt(
            PERIOD, WEEK, KEY, runtime=self.runtime, moment=moment)
        self.assertEqual(os.path.basename(second), stem + "-3.json")
        self.assertEqual(second_digest, digest)
        for path in occupied:
            self.assertEqual(_read(path), b"occupied", "历史不得被覆盖")

    def test_archive_failure_is_fail_closed(self):
        self._write_receipt("content-a")
        current = publish_gate.receipt_path(PERIOD, WEEK, KEY, self.runtime)
        before = _sha(current)
        original = publish_gate.archive_receipt

        def boom(*_args, **_kwargs):
            raise RuntimeError("模拟归档失败")

        publish_gate.archive_receipt = boom
        try:
            with self.assertRaises(RuntimeError):
                self._write_receipt("content-b")
        finally:
            publish_gate.archive_receipt = original
        self.assertEqual(_sha(current), before, "归档失败时当前回执必须保持原样")
        state, _ = publish_gate.check_receipt(
            KEY, PERIOD, WEEK, self.video, runtime=self.runtime)
        self.assertEqual(state, "ok")

    def test_current_write_failure_keeps_old_receipt_and_history(self):
        self._write_receipt("content-a")
        current = publish_gate.receipt_path(PERIOD, WEEK, KEY, self.runtime)
        before = _sha(current)
        original = publish_gate._atomic_write_json

        def boom(_path, _payload):
            raise OSError("模拟新回执写入失败")

        publish_gate._atomic_write_json = boom
        try:
            with self.assertRaises(OSError):
                self._write_receipt("content-b")
        finally:
            publish_gate._atomic_write_json = original
        self.assertEqual(_sha(current), before, "新回执写入失败不得破坏当前回执")
        entries = publish_gate.receipt_history_entries(PERIOD, WEEK, KEY, self.runtime)
        self.assertEqual(len(entries), 1, "旧证据已归档，不应丢失")

    def test_leftover_tmp_is_not_consumed_or_archived(self):
        self._write_receipt("content-a")
        current = publish_gate.receipt_path(PERIOD, WEEK, KEY, self.runtime)
        _write(current + ".deadbeef.tmp", b"{}")
        state, _ = publish_gate.check_receipt(
            KEY, PERIOD, WEEK, self.video, runtime=self.runtime)
        self.assertEqual(state, "ok")
        self.assertEqual(
            publish_gate.receipt_history_entries(PERIOD, WEEK, KEY, self.runtime), [])

    def test_checker_ignores_history_directory(self):
        publish_gate.enable_mechanism(self.runtime)
        folder = publish_gate.receipt_history_dir(PERIOD, WEEK, KEY, self.runtime)
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "forged.json"), "w", encoding="utf-8") as fh:
            json.dump({"schema": 1, "task_id": "forged", "key": KEY,
                       "period": PERIOD, "week": WEEK, "passed": True,
                       "frame_checked": True, "video_path": self.video,
                       "video_sha256": _sha(self.video), "report_path": self.report,
                       "report_sha256": _sha(self.report),
                       "generated_at": "2026-12-18T05:00:00+00:00"}, fh)
        state, reason = publish_gate.check_receipt(
            KEY, PERIOD, WEEK, self.video, runtime=self.runtime)
        self.assertEqual(state, "invalid", "历史目录里的回执不得被当作当前回执")
        self.assertIn("没有回执", reason)

    def test_multiprocess_same_key_no_history_loss(self):
        script = os.path.join(self.root, "worker.py")
        with open(script, "w", encoding="utf-8") as fh:
            fh.write(_WORKER.format(root=ROOT, period=PERIOD, week=WEEK))
        procs = [subprocess.Popen(
            [sys.executable, script, self.runtime, self.video, self.report, KEY],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE) for _ in range(4)]
        results = [p.communicate(timeout=180) for p in procs]
        codes = [p.returncode for p in procs]
        self.assertEqual(codes, [0, 0, 0, 0],
                         "并发写同一 key 必须串行化成功：%r" % (results,))
        entries = publish_gate.receipt_history_entries(PERIOD, WEEK, KEY, self.runtime)
        self.assertEqual(len(entries), 3, "4 次写入应留下 3 份历史，互不覆盖")
        for path in entries:
            with open(path, encoding="utf-8") as fh:
                self.assertEqual(json.load(fh)["key"], KEY)
        self.assertFalse([n for n in os.listdir(os.path.dirname(
            publish_gate.receipt_path(PERIOD, WEEK, KEY, self.runtime)))
            if n.endswith(publish_gate.LOCK_SUFFIX)], "锁文件不得残留")

    def test_lock_timeout_fails_closed(self):
        current = publish_gate.receipt_path(PERIOD, WEEK, KEY, self.runtime)
        os.makedirs(os.path.dirname(current), exist_ok=True)
        _write(current + publish_gate.LOCK_SUFFIX, b"held")
        with self.assertRaises(RuntimeError):
            self._write_receipt("content-x")
        self.assertFalse(os.path.exists(current), "持锁超时不得写出半成品回执")


class CrossVolumeSettleTests(unittest.TestCase):
    """B：跨卷落定必须是"临时文件→校验→原子无覆盖定名"，中途不可见最终目标。"""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="p8_move_")
        self.src_dir = os.path.join(self.root, "src")
        self.dst_dir = os.path.join(self.root, "dst")
        os.makedirs(self.src_dir)
        os.makedirs(self.dst_dir)
        self.payload = b"x" * 4096
        self.src = _write(os.path.join(self.src_dir, "a.bin"), self.payload)
        self.dst = os.path.join(self.dst_dir, "a.bin")

    def _fake_cross_device(self, real_link):
        """只让"从源卷到目标卷"的 link 失败，目标卷内部 tmp→dst 的 link 保持真实。"""
        dst_dir = self.dst_dir

        def fake_link(src, dst, *args, **kwargs):
            if os.path.dirname(os.path.abspath(src)) != dst_dir:
                raise OSError(errno.EXDEV, "Invalid cross-device link")
            return real_link(src, dst, *args, **kwargs)

        return fake_link

    def test_same_volume_link_path_moves_source(self):
        atomic_move_no_overwrite(self.src, self.dst)
        self.assertFalse(os.path.exists(self.src))
        self.assertEqual(_sha(self.dst), hashlib.sha256(self.payload).hexdigest())

    def test_cross_volume_copy_path_leaves_no_part_file(self):
        real_link = os.link
        os.link = self._fake_cross_device(real_link)
        try:
            atomic_move_no_overwrite(self.src, self.dst)
        finally:
            os.link = real_link
        self.assertEqual(_sha(self.dst), hashlib.sha256(self.payload).hexdigest())
        self.assertFalse(os.path.exists(self.src), "落定成功后才可删源")
        self.assertEqual(list_transient_files(self.dst_dir), [])

    def test_copy_is_never_visible_as_final_target(self):
        import core.paths as paths

        real_link, real_copy = os.link, paths._copy_to
        seen = []

        def slow_copy(path, src):
            def watch():
                for _ in range(200):
                    if os.path.exists(self.dst):
                        seen.append(os.path.getsize(self.dst))
                    threading.Event().wait(0.002)

            watcher = threading.Thread(target=watch)
            watcher.start()
            try:
                total = real_copy(path, src)
                threading.Event().wait(0.15)
                return total
            finally:
                watcher.join()

        os.link = self._fake_cross_device(real_link)
        paths._copy_to = slow_copy
        try:
            atomic_move_no_overwrite(self.src, self.dst)
        finally:
            os.link = real_link
            paths._copy_to = real_copy
        self.assertEqual(seen, [], "复制期间最终目标不得出现")
        self.assertEqual(_sha(self.dst), hashlib.sha256(self.payload).hexdigest())

    def test_existing_target_blocks_and_keeps_bytes(self):
        _write(self.dst, b"keep-me")
        before = _sha(self.dst)
        with self.assertRaises(ImageTargetExists):
            atomic_move_no_overwrite(self.src, self.dst)
        self.assertEqual(_sha(self.dst), before)
        self.assertTrue(os.path.exists(self.src), "拒绝时不得动源文件")

    def test_cross_volume_existing_target_blocks(self):
        _write(self.dst, b"keep-me")
        before = _sha(self.dst)
        real_link = os.link
        os.link = self._fake_cross_device(real_link)
        try:
            with self.assertRaises(ImageTargetExists):
                atomic_move_no_overwrite(self.src, self.dst)
        finally:
            os.link = real_link
        self.assertEqual(_sha(self.dst), before)
        self.assertEqual(list_transient_files(self.dst_dir), [])

    def test_mid_copy_failure_leaves_nothing_behind(self):
        import core.paths as paths

        real_link, real_copy = os.link, paths._copy_to

        def broken_copy(path, _src):
            _write(path, b"half")
            raise OSError(errno.ENOSPC, "No space left on device")

        os.link = self._fake_cross_device(real_link)
        paths._copy_to = broken_copy
        try:
            with self.assertRaises(OSError):
                atomic_move_no_overwrite(self.src, self.dst)
        finally:
            os.link = real_link
            paths._copy_to = real_copy
        self.assertFalse(os.path.exists(self.dst))
        self.assertEqual(list_transient_files(self.dst_dir), [])
        self.assertTrue(os.path.exists(self.src), "失败不得丢源")

    def test_checksum_mismatch_refuses_to_settle(self):
        import core.paths as paths

        real_link, real_copy = os.link, paths._copy_to

        def truncated_copy(path, _src):
            _write(path, b"x" * 10)
            return 10

        os.link = self._fake_cross_device(real_link)
        paths._copy_to = truncated_copy
        try:
            with self.assertRaises(RuntimeError):
                atomic_move_no_overwrite(self.src, self.dst)
        finally:
            os.link = real_link
            paths._copy_to = real_copy
        self.assertFalse(os.path.exists(self.dst))
        self.assertTrue(os.path.exists(self.src))

    def test_unsupported_filesystem_refuses_instead_of_guessing(self):
        real_link = os.link

        def always_exdev(src, dst, *args, **kwargs):
            raise OSError(errno.EXDEV, "Invalid cross-device link")

        os.link = always_exdev
        try:
            with self.assertRaises(AtomicPublishUnsupported):
                atomic_move_no_overwrite(self.src, self.dst)
        finally:
            os.link = real_link
        self.assertFalse(os.path.exists(self.dst), "不得伪称成功")
        self.assertTrue(os.path.exists(self.src))
        self.assertEqual(list_transient_files(self.dst_dir), [])

    def test_settle_uses_same_no_overwrite_semantics(self):
        _write(self.dst, b"existing")
        with self.assertRaises(ImageTargetExists):
            settle_target(self.src, self.dst)
        self.assertEqual(_sha(self.dst), hashlib.sha256(b"existing").hexdigest())

    def test_part_name_is_identifiable(self):
        name = part_path(self.dst)
        self.assertTrue(is_transient_target(name))
        self.assertEqual(os.path.dirname(name), self.dst_dir)
        self.assertFalse(is_transient_target(self.dst))

    def test_real_cross_device_when_a_second_filesystem_exists(self):
        """有第二块可写文件系统时做真实跨卷落定（Linux 用 /dev/shm，其它平台跳过）。"""
        candidates = ["/dev/shm", "/run/shm", "/tmp"]
        other = None
        for base in candidates:
            if not os.path.isdir(base) or not os.access(base, os.W_OK):
                continue
            probe = tempfile.mkdtemp(prefix="p8_xdev_", dir=base)
            if os.stat(probe).st_dev != os.stat(self.dst_dir).st_dev:
                other = probe
                break
            os.rmdir(probe)
        if other is None:
            self.skipTest("本机只有一个文件系统，无法真实跨卷；已用故障注入覆盖")

        payload = os.urandom(65536)
        src = _write(os.path.join(other, "跨卷.bin"), payload)
        dst = os.path.join(self.dst_dir, "跨卷.bin")
        try:
            atomic_move_no_overwrite(src, dst)
            self.assertFalse(os.path.exists(src))
            self.assertEqual(_sha(dst), hashlib.sha256(payload).hexdigest())
            self.assertEqual(list_transient_files(self.dst_dir), [])

            again = _write(os.path.join(other, "再跨卷.bin"), b"second")
            target = os.path.join(self.dst_dir, "再跨卷.bin")
            _write(target, b"occupied")
            with self.assertRaises(ImageTargetExists):
                atomic_move_no_overwrite(again, target)
            self.assertEqual(_read(target), b"occupied", "已存在目标不得被覆盖")
            self.assertTrue(os.path.exists(again))
        finally:
            for path in (src, dst, os.path.join(self.dst_dir, "再跨卷.bin")):
                if os.path.exists(path):
                    os.unlink(path)
            shutil.rmtree(other, ignore_errors=True)


class VideoDirSingleSourceTests(unittest.TestCase):
    """C：视频目录只有唯一来源，歧义一律 fail closed。"""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="p8_vid_")
        self.out = os.path.join(self.root, "本周_2026-12-21至12-27")
        self.videodir = os.path.join(self.out, "新形态")
        os.makedirs(self.videodir)
        os.environ.pop("CAR_VIDEODIR", None)

    def tearDown(self):
        os.environ.pop("CAR_VIDEODIR", None)

    def test_default_videodir_is_out_newform(self):
        import publish_lib
        ctx = publish_lib.resolve_context("本周", WEEK, self.out)
        self.assertEqual(ctx["videodir"], os.path.normpath(self.videodir))
        target = _write(os.path.join(self.videodir, VIDEO_NAME), b"v")
        self.assertEqual(publish_lib._video_path(VIDEO_NAME, ctx), target)

    def test_explicit_videodir_wins(self):
        import publish_lib
        other = os.path.join(self.root, "自定义")
        target = _write(os.path.join(other, VIDEO_NAME), b"custom")
        ctx = publish_lib.resolve_context("本周", WEEK, self.out, videodir=other)
        self.assertEqual(publish_lib._video_path(VIDEO_NAME, ctx), target)

    def test_env_videodir_used_when_no_explicit(self):
        import publish_lib
        other = os.path.join(self.root, "envdir")
        target = _write(os.path.join(other, VIDEO_NAME), b"env")
        os.environ["CAR_VIDEODIR"] = other
        ctx = publish_lib.resolve_context("本周", WEEK, self.out)
        self.assertEqual(publish_lib._video_path(VIDEO_NAME, ctx), target)

    def test_relative_videodir_rejected(self):
        import publish_lib
        with self.assertRaises(ValueError):
            publish_lib.resolve_context("本周", WEEK, self.out, videodir="新形态")

    def test_same_name_in_legacy_dir_fails_closed(self):
        import publish_lib
        _write(os.path.join(self.videodir, VIDEO_NAME), b"v")
        _write(os.path.join(self.out, "_发布版", VIDEO_NAME), b"other")
        ctx = publish_lib.resolve_context("本周", WEEK, self.out)
        with self.assertRaises(ValueError) as err:
            publish_lib._video_path(VIDEO_NAME, ctx)
        self.assertIn("非指定目录", str(err.exception))

    def test_missing_in_videodir_but_present_elsewhere_fails_closed(self):
        import publish_lib
        _write(os.path.join(self.out, VIDEO_NAME), b"root-copy")
        ctx = publish_lib.resolve_context("本周", WEEK, self.out)
        with self.assertRaises(ValueError):
            publish_lib._video_path(VIDEO_NAME, ctx)

    def test_explicit_dir_does_not_fall_back_to_default(self):
        import publish_lib
        other = os.path.join(self.root, "自定义")
        os.makedirs(other)
        _write(os.path.join(self.videodir, VIDEO_NAME), b"v")
        ctx = publish_lib.resolve_context("本周", WEEK, self.out, videodir=other)
        with self.assertRaises(ValueError):
            publish_lib._video_path(VIDEO_NAME, ctx)

    def test_missing_everywhere_returns_single_path(self):
        import publish_lib
        ctx = publish_lib.resolve_context("本周", WEEK, self.out)
        self.assertEqual(publish_lib._video_path(VIDEO_NAME, ctx),
                         os.path.join(self.videodir, VIDEO_NAME))


class VideoGateConsistencyTests(unittest.TestCase):
    """C+回执：预检报告、回执 video_path、发布入口必须同一文件身份。"""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="p8_gate_")
        self.out = os.path.join(self.root, "本周_2026-12-21至12-27")
        self.videodir = os.path.join(self.out, "新形态")
        os.makedirs(self.videodir)
        self.runtime = os.path.join(self.root, "runtime")
        os.environ["AI_CAR_RUNTIME_DIR"] = self.runtime
        self.video = _write(os.path.join(self.videodir, VIDEO_NAME), b"mp4-bytes")
        self.report = os.path.join(self.root, "preflight.json")
        with open(self.report, "w", encoding="utf-8") as fh:
            json.dump({"frame_checked": True,
                       "items": {KEY: {"ok": True, "fails": []}}}, fh)
        self.rec = {"日期": "2026-12-21", "时点": "07:00",
                    "短标题": "国产车企销量十强", "视频文件名": VIDEO_NAME}

    def tearDown(self):
        os.environ.pop("AI_CAR_RUNTIME_DIR", None)
        os.environ.pop("CAR_VIDEODIR", None)

    def _receipt(self):
        return publish_gate.write_receipt(
            task_id="content-x", period=PERIOD, week=WEEK, key=KEY,
            video_path=self.video, report_path=self.report, runtime=self.runtime)

    def _gate(self, ctx=None):
        import publish_lib
        return publish_lib._preflight_gate(self.rec, ctx or {
            "period": PERIOD, "week": WEEK, "out": self.out,
            "videodir": self.videodir,
        })

    def test_gate_passes_with_videodir_receipt(self):
        self._receipt()
        self.assertEqual(self._gate(), "")

    def test_gate_fails_when_video_dir_drifts(self):
        self._receipt()
        other = os.path.join(self.root, "别的目录")
        os.makedirs(other)
        self.assertTrue(self._gate({"period": PERIOD, "week": WEEK,
                                    "out": self.out, "videodir": other}))

    def test_gate_blocks_when_same_name_in_legacy_dir(self):
        self._receipt()
        _write(os.path.join(self.out, "_发布版", VIDEO_NAME), b"another")
        msg = self._gate()
        self.assertTrue(msg)
        self.assertIn("回执", msg)

    def test_do_one_gate_uses_same_path_as_receipt(self):
        self._receipt()
        import publish_lib
        out = publish_lib.do_one(self.rec, ctx={
            "period": PERIOD, "week": WEEK, "out": self.out,
            "videodir": self.videodir,
        })
        self.assertFalse(out.startswith("FAIL(preflight)"), out)

    def test_do_one_blocks_without_receipt(self):
        import publish_lib
        out = publish_lib.do_one(self.rec, ctx={
            "period": PERIOD, "week": WEEK, "out": self.out,
            "videodir": self.videodir,
        })
        self.assertTrue(out.startswith("FAIL(preflight)"), out)


if __name__ == "__main__":
    unittest.main()
