# -*- coding: utf-8 -*-
"""任务中心单元测试：仅使用 Python 标准库，可在无生产素材环境运行。"""
import os
import sys
import tempfile
import threading
import time
import unittest

SCRIPTS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

from core.tasks.models import (
    WorkflowStep, TASK_COMPLETED, TASK_FAILED, TASK_NEEDS_HUMAN,
    HumanInterventionRequired, TaskStateConflict, LeaseLost, StepInputConflict,
)
from core.tasks.store import TaskStore
from core.workflow.runner import WorkflowRunner, LeaseHeartbeat
from core.evidence.validate import require_publishable_evidence
from core.workflow import content as content_module
from core.workflow.content import (
    build_content_steps, file_sha256, frozen_output_paths, preflight_timeout,
    run_preflight, evaluate_failed_compose, _paths,
)
from core.workflow.weekly import build_week_steps, produce_week
from core.workflow.ids import content_task_id, weekly_task_id
from core.workflow.snapshot import output_roots, rebuild_salt, snapshot_salt


class TaskEngineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = TaskStore(os.path.join(self.temp.name, "tasks.sqlite3"))
        self.runner = WorkflowRunner(self.store)

    def tearDown(self):
        self.temp.cleanup()

    def test_schedule_snapshot_hash_changes_when_file_changes(self):
        path = os.path.join(self.temp.name, "schedule.csv")
        with open(path, "wb") as f:
            f.write(b"date,time\\n2026-12-21,07:00\\n")
        first = file_sha256(path)
        with open(path, "wb") as f:
            f.write(b"date,time\\n2026-12-21,11:00\\n")
        second = file_sha256(path)
        self.assertNotEqual(first, second)

    def test_task_ids_are_stable_per_week_and_content_key(self):
        self.assertEqual(
            content_task_id("本周", "2026-12-21至12-27", "2026-12-21_0700"),
            content_task_id("本周", "2026-12-21至12-27", "2026-12-21_0700"),
        )
        self.assertNotEqual(
            content_task_id("本周", "2026-12-21至12-27", "2026-12-21_0700"),
            content_task_id("本周", "2026-12-21至12-27", "2026-12-21_1100"),
        )
        self.assertEqual(
            weekly_task_id("本周", "2026-12-21至12-27"),
            weekly_task_id("本周", "2026-12-21至12-27"),
        )
        self.assertNotEqual(
            weekly_task_id("本周", "2026-12-21至12-27"),
            weekly_task_id("下周", "2026-12-21至12-27"),
        )

    def test_task_execution_lease_prevents_parallel_runs(self):
        task = self.store.create_task("lease_test", {})
        token = self.store.acquire_task_lease(task["task_id"])
        with self.assertRaises(RuntimeError):
            self.store.acquire_task_lease(task["task_id"])
        self.store.renew_task_lease(task["task_id"], token)
        self.assertEqual(
            self.store.get_task_lease(task["task_id"])["owner_token"], token
        )
        self.assertTrue(self.store.release_task_lease(task["task_id"], token))
        token2 = self.store.acquire_task_lease(task["task_id"])
        self.assertTrue(self.store.force_release_task_lease(task["task_id"]))
        self.assertFalse(self.store.release_task_lease(task["task_id"], token2))

    def test_task_lifecycle_and_artifact(self):
        task = self.store.create_task("unit_test", {"topic": "销量观察"})
        self.assertEqual(task["status"], "pending")
        self.store.set_task_status(task["task_id"], "running")
        self.store.set_task_status(task["task_id"], "completed", result={"ok": True})
        self.assertEqual(self.store.get_task(task["task_id"])["result"], {"ok": True})
        artifact = self.store.add_artifact(
            task["task_id"], "script", "output/script.json",
            metadata={"encoding": "utf-8"},
        )
        self.assertEqual(artifact["kind"], "script")
        self.assertEqual(len(self.store.list_artifacts(task["task_id"])), 1)

    def test_workflow_skips_completed_steps_on_resume(self):
        task = self.store.create_task("resume_test", {})
        calls = {"first": 0, "second": 0}

        def first(ctx):
            calls["first"] += 1
            return {"value": 7}

        def second(ctx):
            calls["second"] += 1
            return {"received": ctx["outputs"]["first"]["value"]}

        steps = [
            WorkflowStep("first", first),
            WorkflowStep("second", second),
        ]
        result = self.runner.run(task["task_id"], steps)
        self.assertEqual(result.status, TASK_COMPLETED)
        self.assertEqual(calls, {"first": 1, "second": 1})
        result2 = self.runner.run(task["task_id"], steps)
        self.assertEqual(result2.status, TASK_COMPLETED)
        self.assertEqual(calls, {"first": 1, "second": 1})

    def test_failed_step_retries_then_resumes_without_repeating_success(self):
        task = self.store.create_task("retry_test", {})
        calls = {"one": 0, "two": 0}

        def one(ctx):
            calls["one"] += 1
            return {"ok": 1}

        def two(ctx):
            calls["two"] += 1
            if calls["two"] == 1:
                raise RuntimeError("temporary")
            return {"ok": 2}

        steps = [
            WorkflowStep("one", one),
            WorkflowStep("two", two, max_attempts=1),
        ]
        failed = self.runner.run(task["task_id"], steps)
        self.assertEqual(failed.status, TASK_FAILED)
        self.assertEqual(calls, {"one": 1, "two": 1})

        resumed = self.runner.run(task["task_id"], [
            WorkflowStep("one", one),
            WorkflowStep("two", two, max_attempts=2),
        ])
        self.assertEqual(resumed.status, TASK_COMPLETED)
        self.assertEqual(calls, {"one": 1, "two": 2})

    def test_human_gate_stops_workflow(self):
        task = self.store.create_task("human_gate", {})
        def blocked(ctx):
            raise HumanInterventionRequired("证据口径冲突")
        result = self.runner.run(task["task_id"], [
            WorkflowStep("blocked", blocked),
            WorkflowStep("must_not_run", lambda ctx: {"bad": True}),
        ])
        self.assertEqual(result.status, TASK_NEEDS_HUMAN)
        self.assertIsNone(self.store.get_step(task["task_id"], "must_not_run"))

    def test_evidence_traceability_and_publish_gate(self):
        task = self.store.create_task("evidence_test", {})
        evidence = self.store.add_evidence(
            task["task_id"], metric="monthly_sales", value=12500,
            source_ref="https://example.com/report", observed_at="2026-12-18",
            period="2026-11", unit="辆", definition="乘用车零售销量",
            status="verified",
        )
        self.assertEqual(evidence["value"], 12500)
        records = self.store.list_evidence(task["task_id"])
        self.assertEqual(require_publishable_evidence(records), [])
        provisional = dict(records[0])
        provisional["status"] = "provisional"
        self.assertTrue(require_publishable_evidence([provisional]))

    def test_evidence_gate_rejects_malformed_records_without_crashing(self):
        problems = require_publishable_evidence([None])
        self.assertTrue(problems)
        self.assertIn("证据记录必须是 object", problems[0])

    def test_human_gate_can_only_resume_after_explicit_resolution(self):
        task = self.store.create_task("human_resume", {})
        calls = {"count": 0}
        def gated(ctx):
            calls["count"] += 1
            if calls["count"] == 1:
                raise HumanInterventionRequired("来源冲突")
            return {"resolved": True}
        steps = [WorkflowStep("verify", gated, max_attempts=1)]
        first = self.runner.run(task["task_id"], steps)
        self.assertEqual(first.status, TASK_NEEDS_HUMAN)
        with self.assertRaises(ValueError):
            self.runner.run(task["task_id"], steps)
        self.store.resolve_human_step(
            task["task_id"], "verify",
            {"reviewed_by": "user", "reuse_existing": True},
        )
        self.assertEqual(
            self.store.get_task(task["task_id"])["payload"]["approved_existing"],
            ["verify"],
        )
        second = self.runner.run(task["task_id"], steps)
        self.assertEqual(second.status, TASK_COMPLETED)
        self.assertEqual(calls["count"], 2)

    def test_interrupted_running_step_is_retried_on_resume(self):
        task = self.store.create_task("interrupted_test", {})
        calls = {"count": 0}
        def interrupted(ctx):
            calls["count"] += 1
            if calls["count"] == 1:
                self.assertFalse(ctx["recovered_from_running"])
                raise KeyboardInterrupt()
            self.assertTrue(ctx["recovered_from_running"])
            return {"recovered": True}
        steps = [WorkflowStep("render", interrupted, max_attempts=2)]
        with self.assertRaises(KeyboardInterrupt):
            self.runner.run(task["task_id"], steps)
        self.assertEqual(self.store.get_task(task["task_id"])["status"], "running")
        result = self.runner.run(task["task_id"], steps)
        self.assertEqual(result.status, TASK_COMPLETED)
        self.assertEqual(calls["count"], 2)

    def test_duplicate_step_names_are_rejected(self):
        task = self.store.create_task("duplicate_step", {})
        steps = [
            WorkflowStep("same", lambda ctx: {}),
            WorkflowStep("same", lambda ctx: {}),
        ]
        with self.assertRaises(ValueError):
            self.runner.run(task["task_id"], steps)

    def test_content_workflow_step_contract(self):
        steps = build_content_steps(self.store)
        self.assertEqual(
            [step.name for step in steps],
            ["validate_input", "render_image", "compose_video", "quality_gate"],
        )
        self.assertEqual([step.max_attempts for step in steps], [1, 1, 2, 1])

    def test_weekly_workflow_step_contract(self):
        steps = build_week_steps(self.store)
        self.assertEqual(
            [step.name for step in steps],
            ["validate_week", "produce_week", "week_quality_gate"],
        )
        self.assertEqual([step.max_attempts for step in steps], [1, 1, 1])

    def test_illegal_transition_is_rejected(self):
        task = self.store.create_task("transition_test", {})
        with self.assertRaises(ValueError):
            self.store.set_task_status(task["task_id"], "completed")


class StateTransitionCasTests(unittest.TestCase):
    """F3：状态迁移必须是原子 CAS，竞争时只有一个赢家。"""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp.name, "tasks.sqlite3")
        self.store = TaskStore(self.db_path)

    def tearDown(self):
        self.temp.cleanup()

    def test_expected_status_mismatch_raises_conflict(self):
        task = self.store.create_task("cas", {})
        self.store.set_task_status(task["task_id"], "running")
        with self.assertRaises(TaskStateConflict):
            self.store.set_task_status(
                task["task_id"], "completed", expected_status="pending"
            )
        self.assertEqual(self.store.get_task(task["task_id"])["status"], "running")

    def test_concurrent_transitions_have_exactly_one_winner(self):
        task = self.store.create_task("cas_race", {})
        self.store.set_task_status(task["task_id"], "running")
        barrier = threading.Barrier(2)
        outcomes = []
        lock = threading.Lock()

        def worker(target):
            store = TaskStore(self.db_path)
            barrier.wait()
            try:
                store.set_task_status(
                    task["task_id"], target, expected_status="running"
                )
                with lock:
                    outcomes.append((target, "ok"))
            except TaskStateConflict:
                with lock:
                    outcomes.append((target, "conflict"))

        threads = [
            threading.Thread(target=worker, args=("completed",)),
            threading.Thread(target=worker, args=("failed",)),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)
        self.assertEqual(sorted(state for _, state in outcomes), ["conflict", "ok"])
        winner = [target for target, state in outcomes if state == "ok"][0]
        self.assertEqual(self.store.get_task(task["task_id"])["status"], winner)
        # 只有一个赢家写状态事件（外加最初的 pending->running 与创建事件）。
        transitions = [
            event for event in self.store.list_events(task["task_id"])
            if event["event_type"] == "task_status"
        ]
        self.assertEqual(len(transitions), 2)


class LeaseFencingTests(unittest.TestCase):
    """F4：租约 generation 单调递增，过期/被接管的执行者不能再写。"""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = TaskStore(os.path.join(self.temp.name, "tasks.sqlite3"))

    def tearDown(self):
        self.temp.cleanup()

    def test_generation_is_monotonic_across_reacquire(self):
        task = self.store.create_task("fence", {})
        first = self.store.acquire_lease(task["task_id"])
        self.store.release_task_lease(
            task["task_id"], first.token, generation=first.generation
        )
        second = self.store.acquire_lease(task["task_id"])
        self.assertGreater(second.generation, first.generation)
        # force_release 不会回退 generation，避免旧代次复活。
        self.store.force_release_task_lease(task["task_id"])
        third = self.store.acquire_lease(task["task_id"])
        self.assertGreater(third.generation, second.generation)

    def test_stale_holder_cannot_write_after_takeover(self):
        task = self.store.create_task("fence_takeover", {})
        task_id = task["task_id"]
        stale = self.store.acquire_lease(task_id)
        self.store.force_release_task_lease(task_id)
        current = self.store.acquire_lease(task_id)

        with self.assertRaises(LeaseLost):
            self.store.renew_lease(stale)
        with self.assertRaises(LeaseLost):
            self.store.set_task_status(task_id, "running", fence=stale)
        with self.assertRaises(LeaseLost):
            self.store.start_step(task_id, "render", fence=stale)
        with self.assertRaises(LeaseLost):
            self.store.add_artifact(
                task_id, "image", "x.png", fence=stale, metadata={"sha256": "0"}
            )

        self.store.set_task_status(task_id, "running", fence=current)
        self.store.ensure_step(task_id, "render", 0, fence=current)
        self.store.start_step(task_id, "render", fence=current)
        self.store.finish_step(task_id, "render", {}, fence=current)
        self.store.set_task_status(task_id, "completed", fence=current)
        self.assertEqual(self.store.get_task(task_id)["status"], TASK_COMPLETED)

    def test_finish_step_requires_running_status(self):
        task = self.store.create_task("step_cas", {})
        task_id = task["task_id"]
        lease = self.store.acquire_lease(task_id)
        self.store.set_task_status(task_id, "running", fence=lease)
        self.store.ensure_step(task_id, "render", 0, fence=lease)
        with self.assertRaises(TaskStateConflict):
            self.store.finish_step(task_id, "render", {}, fence=lease)

    def test_expired_lease_renewal_is_rejected(self):
        task = self.store.create_task("fence_expire", {})
        task_id = task["task_id"]
        lease = self.store.acquire_lease(task_id, lease_seconds=1)
        time.sleep(1.2)
        with self.assertRaises(LeaseLost):
            self.store.renew_lease(lease)


class HeartbeatTests(unittest.TestCase):
    """F5：后台心跳保证长步骤期间租约不过期，失败即停且不留残留线程。"""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = TaskStore(os.path.join(self.temp.name, "tasks.sqlite3"))

    def tearDown(self):
        self.temp.cleanup()

    def test_long_step_keeps_lease_alive_with_heartbeat(self):
        task = self.store.create_task("hb_long", {})
        runner = WorkflowRunner(self.store, lease_seconds=1, heartbeat_interval=0.2)

        def slow(ctx):
            time.sleep(1.5)          # 超过 1 秒租约
            ctx["renew_lease"]()     # 心跳已续租，这里不应抛错
            return {"ok": True}

        result = runner.run(task["task_id"], [WorkflowStep("slow", slow)])
        self.assertEqual(result.status, TASK_COMPLETED)

    def test_expired_lease_without_heartbeat_aborts_step(self):
        task = self.store.create_task("hb_missing", {})
        runner = WorkflowRunner(self.store, lease_seconds=1, heartbeat_interval=60)

        def slow(ctx):
            time.sleep(1.3)
            ctx["renew_lease"]()
            return {"ok": True}

        with self.assertRaises(LeaseLost):
            runner.run(task["task_id"], [WorkflowStep("slow", slow)])
        self.assertNotEqual(
            self.store.get_task(task["task_id"])["status"], TASK_COMPLETED
        )

    def test_lost_lease_aborts_workflow_without_releasing_new_owner(self):
        task = self.store.create_task("hb_lost", {})
        task_id = task["task_id"]
        captured = {}

        def stolen(ctx):
            self.store.force_release_task_lease(task_id)
            captured["other"] = self.store.acquire_lease(task_id)
            time.sleep(0.3)
            ctx["renew_lease"]()   # 旧代次必须失败
            return {"ok": True}

        runner = WorkflowRunner(self.store, heartbeat_interval=0.1)
        with self.assertRaises(LeaseLost):
            runner.run(task_id, [WorkflowStep("stolen", stolen)])

        lease = self.store.get_task_lease(task_id)
        self.assertIsNotNone(lease, "旧执行者不得释放新持有者的租约")
        self.assertEqual(lease["owner_token"], captured["other"].token)
        self.assertNotEqual(self.store.get_task(task_id)["status"], TASK_COMPLETED)

    def test_heartbeat_stops_and_stops_renewing(self):
        task = self.store.create_task("hb_stop", {})
        lease = self.store.acquire_lease(task["task_id"])
        heartbeat = LeaseHeartbeat(self.store, lease, interval=0.05)
        heartbeat.start()
        time.sleep(0.25)
        self.assertGreater(heartbeat.renewals, 0)
        heartbeat.stop()
        count = heartbeat.renewals
        self.assertFalse([
            thread for thread in threading.enumerate()
            if thread.name == "ai-car-lease-heartbeat" and thread.is_alive()
        ])
        time.sleep(0.15)
        self.assertEqual(heartbeat.renewals, count, "停止后不得继续续租")

    def test_runner_leaves_no_heartbeat_thread(self):
        task = self.store.create_task("hb_runner", {})
        runner = WorkflowRunner(self.store, heartbeat_interval=0.05)
        runner.run(task["task_id"], [WorkflowStep("quick", lambda ctx: {"ok": 1})])
        self.assertFalse([
            thread for thread in threading.enumerate()
            if thread.name == "ai-car-lease-heartbeat" and thread.is_alive()
        ])


class ArtifactProvenanceTests(unittest.TestCase):
    """F2：只凭"文件存在"不能复用；必须有人工授权或 SHA256 归属证据。"""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = TaskStore(os.path.join(self.temp.name, "tasks.sqlite3"))
        self.task = self.store.create_task("content_production", {})

    def tearDown(self):
        self.temp.cleanup()

    def _write(self, name, payload):
        path = os.path.join(self.temp.name, name)
        with open(path, "wb") as handle:
            handle.write(payload)
        return path

    def test_registered_sha256_allows_reuse(self):
        path = self._write("image.png", b"v1")
        self.store.add_artifact(
            self.task["task_id"], "image", path, step_name="render_image",
            metadata={"sha256": file_sha256(path)},
        )
        ok, reason = content_module.evaluate_existing_artifact(
            self.store, self.task["task_id"], "render_image", {}, "image", path
        )
        self.assertTrue(ok)
        self.assertEqual(reason, "artifact_sha256_match")

    def test_leftover_file_before_task_start_requires_human(self):
        path = self._write("legacy.png", b"old")
        ok, reason = content_module.evaluate_existing_artifact(
            self.store, self.task["task_id"], "render_image", {}, "image", path
        )
        self.assertFalse(ok)
        self.assertEqual(reason, "no_provenance")
        with self.assertRaises(HumanInterventionRequired):
            content_module._require_reuse_approval(
                self.store, self.task["task_id"], "render_image", {}, "image", path
            )

    def test_written_but_unregistered_intermediate_requires_human(self):
        path = self._write("temp.mp4", b"video-bytes")
        ok, reason = content_module.evaluate_existing_artifact(
            self.store, self.task["task_id"], "compose_video", {},
            "video_intermediate", path,
        )
        self.assertFalse(ok)
        self.assertEqual(reason, "no_provenance")
        with self.assertRaises(HumanInterventionRequired):
            content_module._require_reuse_approval(
                self.store, self.task["task_id"], "compose_video", {},
                "video_intermediate", path,
            )

    def test_externally_replaced_file_is_rejected(self):
        path = self._write("replace.png", b"v1")
        self.store.add_artifact(
            self.task["task_id"], "image", path, step_name="render_image",
            metadata={"sha256": file_sha256(path)},
        )
        with open(path, "wb") as handle:
            handle.write(b"v2-external")
        ok, reason = content_module.evaluate_existing_artifact(
            self.store, self.task["task_id"], "render_image", {}, "image", path
        )
        self.assertFalse(ok)
        self.assertEqual(reason, "artifact_sha256_mismatch")

    def test_human_approval_allows_reuse_without_artifact(self):
        path = self._write("approved.mp4", b"video")
        payload = {"approved_existing": ["compose_video"]}
        ok, reason = content_module.evaluate_existing_artifact(
            self.store, self.task["task_id"], "compose_video", payload,
            "video", path,
        )
        self.assertTrue(ok)
        self.assertEqual(reason, "human_approved")

    def test_recovered_from_running_is_not_a_reuse_authorization(self):
        source = open(content_module.__file__, "r", encoding="utf-8").read()
        self.assertNotIn("recovered_from_running", source)
        path = self._write("resume.png", b"leftover")
        with self.assertRaises(HumanInterventionRequired):
            content_module._require_reuse_approval(
                self.store, self.task["task_id"], "render_image", {}, "image", path
            )


class WeeklyChildGateTests(unittest.TestCase):
    """F6：子任务转人工时父任务同步转人工，解锁后可续跑且不重复已完成子任务。"""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = TaskStore(os.path.join(self.temp.name, "tasks.sqlite3"))
        self.runner = WorkflowRunner(self.store)
        self.schedule = os.path.join(self.temp.name, "schedule.csv")
        with open(self.schedule, "wb") as handle:
            handle.write(b"date,time\n2026-12-21,07:00\n")
        self.digest = file_sha256(self.schedule)
        self.week = "2026-12-21至12-27"
        self.keys = ["k1", "k2", "k3"]

    def tearDown(self):
        self.temp.cleanup()

    def _steps(self, executed, calls):
        def factory(store):
            def first(ctx):
                executed.append(ctx["payload"]["key"])
                return {"ok": ctx["payload"]["key"]}

            def second(ctx):
                key = ctx["payload"]["key"]
                calls[key] = calls.get(key, 0) + 1
                if key == "k2" and calls[key] == 1:
                    raise HumanInterventionRequired("证据来源冲突")
                return {"ok": key}

            return [
                WorkflowStep("first", first, max_attempts=1),
                WorkflowStep("second", second, max_attempts=1),
            ]

        return [
            WorkflowStep(
                "validate_week",
                lambda ctx: {
                    "items": len(self.keys), "keys": list(self.keys),
                    "schedule_sha256": self.digest,
                },
                max_attempts=1,
            ),
            WorkflowStep(
                "produce_week",
                lambda ctx: produce_week(self.store, ctx, factory),
                max_attempts=1,
            ),
        ]

    def test_child_human_gate_marks_parent_needs_human_then_resumes(self):
        executed = []
        calls = {}
        steps = self._steps(executed, calls)
        parent = self.store.create_task(
            "weekly_production",
            {"schedule_path": self.schedule, "week": self.week, "period": "本周",
             "output_paths": {
                 "imgdir": os.path.join(self.temp.name, "imgs"),
                 "outdir": os.path.join(self.temp.name, "videos"),
             }},
        )
        parent_id = parent["task_id"]

        first = self.runner.run(parent_id, steps)
        self.assertEqual(first.status, TASK_NEEDS_HUMAN)
        self.assertEqual(first.failed_step, "produce_week")
        child_k2 = content_task_id("本周", self.week, "k2")
        self.assertIn(child_k2, first.error)
        self.assertIn("k2", first.error)
        self.assertIn("证据来源冲突", first.error)
        self.assertEqual(self.store.get_task(child_k2)["status"], TASK_NEEDS_HUMAN)

        self.store.resolve_human_step(child_k2, "second", {"reviewed_by": "user"})
        self.store.resolve_human_step(parent_id, "produce_week", {})

        second = self.runner.run(parent_id, steps)
        self.assertEqual(second.status, TASK_COMPLETED)
        self.assertEqual(executed, ["k1", "k2", "k3"])
        self.assertEqual(calls["k2"], 2, "解锁后只应重试失败的那一步")
        self.assertEqual(self.store.get_task(parent_id)["status"], TASK_COMPLETED)


class MigrationTests(unittest.TestCase):
    """F4 迁移：user_version=1 的旧库必须原地升级，不重建、不清数据。"""

    V1_DDL = """
        CREATE TABLE tasks (
            task_id TEXT PRIMARY KEY,
            kind TEXT NOT NULL,
            status TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            result_json TEXT,
            error TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            started_at TEXT,
            finished_at TEXT
        );
        CREATE TABLE task_leases (
            task_id TEXT PRIMARY KEY,
            owner_token TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
    """

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp.name, "legacy.sqlite3")

    def tearDown(self):
        self.temp.cleanup()

    def test_v1_database_is_upgraded_in_place(self):
        import sqlite3

        conn = sqlite3.connect(self.db_path)
        conn.executescript(self.V1_DDL)
        conn.execute(
            """INSERT INTO tasks(task_id, kind, status, payload_json, created_at, updated_at)
               VALUES ('legacy-task', 'content_production', 'pending', '{}',
                       '2026-12-01T00:00:00+00:00', '2026-12-01T00:00:00+00:00')"""
        )
        conn.execute("PRAGMA user_version=1")
        conn.commit()
        conn.close()

        store = TaskStore(self.db_path)
        with store._connect() as check:
            self.assertEqual(
                check.execute("PRAGMA user_version").fetchone()[0], 3
            )
            task_columns = {
                row["name"] for row in check.execute("PRAGMA table_info(tasks)")
            }
            lease_columns = {
                row["name"] for row in check.execute("PRAGMA table_info(task_leases)")
            }
            step_columns = {
                row["name"] for row in check.execute("PRAGMA table_info(task_steps)")
            }
        self.assertIn("lease_generation", task_columns)
        self.assertIn("generation", lease_columns)
        self.assertIn("input_digest", step_columns)
        self.assertEqual(store.get_task("legacy-task")["status"], "pending")

        lease = store.acquire_lease("legacy-task")
        self.assertGreaterEqual(lease.generation, 1)
        self.assertEqual(store.get_task_lease("legacy-task")["generation"], lease.generation)
        # 重复初始化必须幂等，不清空已有任务与租约。
        TaskStore(self.db_path)
        self.assertIsNotNone(store.get_task("legacy-task"))
        self.assertEqual(
            store.get_task_lease("legacy-task")["owner_token"], lease.token
        )


class ProductionSafetyTests(unittest.TestCase):
    """F7/F9/F10/F11/F12/F13：快照、冻结路径、报告位置、失败现场、输入摘要、超时。"""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = self.temp.name

    def tearDown(self):
        self.temp.cleanup()

    # ---- F12：步骤输入摘要 ----
    def test_same_step_input_is_reusable(self):
        store = TaskStore(os.path.join(self.root, "t.sqlite3"))
        task = store.create_task("content_production", {"k": 1})
        first = store.ensure_step(task["task_id"], "render_image", 1,
                                  input_data={"a": 1, "b": [1, 2]})
        again = store.ensure_step(task["task_id"], "render_image", 1,
                                  input_data={"b": [1, 2], "a": 1})
        self.assertEqual(first["input_digest"], again["input_digest"])

    def test_changed_step_input_is_rejected(self):
        store = TaskStore(os.path.join(self.root, "t.sqlite3"))
        task = store.create_task("content_production", {"k": 1})
        store.ensure_step(task["task_id"], "render_image", 1,
                          input_data={"form_id": "compare"})
        with self.assertRaises(StepInputConflict):
            store.ensure_step(task["task_id"], "render_image", 1,
                              input_data={"form_id": "recall"})

    def test_legacy_step_without_digest_is_backfilled_once(self):
        store = TaskStore(os.path.join(self.root, "t.sqlite3"))
        task = store.create_task("content_production", {"k": 1})
        with store._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                """INSERT INTO task_steps
                   (task_id, step_name, step_order, status, idempotency_key,
                    input_json, input_digest, updated_at)
                   VALUES (?, 'render_image', 1, 'pending', ?, '{}', '', '2026-12-18')""",
                (task["task_id"], __import__("hashlib").sha256(
                    ("%s:render_image:1" % task["task_id"]).encode("utf-8")
                ).hexdigest()),
            )
        step = store.ensure_step(task["task_id"], "render_image", 1,
                                 input_data={"form_id": "compare"})
        self.assertTrue(step["input_digest"])
        with self.assertRaises(StepInputConflict):
            store.ensure_step(task["task_id"], "render_image", 1,
                              input_data={"form_id": "recall"})

    def test_legacy_completed_step_without_digest_needs_human(self):
        store = TaskStore(os.path.join(self.root, "t.sqlite3"))
        task = store.create_task("content_production", {"k": 1})
        with store._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                """INSERT INTO task_steps
                   (task_id, step_name, step_order, status, idempotency_key,
                    input_json, input_digest, output_json, updated_at)
                   VALUES (?, 'compose_video', 2, 'done', ?, '{}', '',
                           '{"mp4": "old.mp4"}', '2026-12-18')""",
                (task["task_id"], __import__("hashlib").sha256(
                    ("%s:compose_video:1" % task["task_id"]).encode("utf-8")
                ).hexdigest()),
            )
        with self.assertRaises(HumanInterventionRequired):
            store.ensure_step(task["task_id"], "compose_video", 2,
                              input_data={"form_id": "compare"})

    # ---- F7：快照不可原地改写 ----
    def test_rebuild_requires_explicit_confirmation(self):
        digest = "a" * 64

        class Args(object):
            rebuild_task = True
            confirm_snapshot = None

        with self.assertRaises(SystemExit):
            rebuild_salt(Args(), digest)

        Args.confirm_snapshot = "b" * 64
        with self.assertRaises(SystemExit):
            rebuild_salt(Args(), digest)

        Args.confirm_snapshot = digest
        self.assertEqual(rebuild_salt(Args(), digest), snapshot_salt(digest))

    def test_confirm_snapshot_without_rebuild_is_refused(self):
        class Args(object):
            rebuild_task = False
            confirm_snapshot = "a" * 64

        with self.assertRaises(SystemExit):
            rebuild_salt(Args(), "a" * 64)

    def test_snapshot_salt_yields_new_task_id_and_keeps_old(self):
        plain = content_task_id("本周", "2026-12-21至12-27", "2026-12-21_0700")
        salted = content_task_id("本周", "2026-12-21至12-27", "2026-12-21_0700",
                                 snapshot="abcdef123456")
        self.assertNotEqual(plain, salted)
        self.assertEqual(
            weekly_task_id("本周", "w", snapshot="abcdef123456"),
            weekly_task_id("本周", "w", snapshot="abcdef123456"),
        )
        self.assertNotEqual(weekly_task_id("本周", "w"),
                            weekly_task_id("本周", "w", snapshot="abcdef123456"))

    # ---- F9：产物根目录冻结 ----
    def test_frozen_output_paths_required(self):
        with self.assertRaises(HumanInterventionRequired):
            frozen_output_paths({"key": "k"})
        with self.assertRaises(HumanInterventionRequired):
            frozen_output_paths({"output_paths": {"imgdir": "rel", "outdir": "rel"}})

    def test_paths_ignore_environment_period(self):
        payload = {
            "key": "k", "schedule_path": "s.csv",
            "output_paths": {
                "imgdir": os.path.join(self.root, "imgs"),
                "outdir": os.path.join(self.root, "videos"),
            },
        }
        rec = {"成图": "a.png", "视频文件名": "a.mp4"}
        old_period = os.environ.get("CAR_PERIOD")
        old_week = os.environ.get("CAR_WEEK")
        try:
            os.environ["CAR_PERIOD"] = "下周"
            os.environ["CAR_WEEK"] = "2099-01-01至01-07"
            paths = _paths(payload, rec)
        finally:
            for name, value in (("CAR_PERIOD", old_period), ("CAR_WEEK", old_week)):
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value
        self.assertEqual(paths["image_path"],
                         os.path.join(self.root, "imgs", "a.png"))
        self.assertEqual(paths["video_path"],
                         os.path.join(self.root, "videos", "新形态", "a.mp4"))
        self.assertNotIn("2099", paths["video_path"])

    def test_output_roots_are_absolute(self):
        roots = output_roots(self.root, "本周", "2026-12-21至12-27")
        self.assertTrue(os.path.isabs(roots["imgdir"]))
        self.assertTrue(os.path.isabs(roots["outdir"]))
        self.assertIn("03_对比方案", roots["imgdir"])
        self.assertIn("04_成片", roots["outdir"])

    # ---- F10：预检报告不进仓库 ----
    def test_task_report_path_is_outside_repository(self):
        from core import config as C

        old = os.environ.get("AI_CAR_RUNTIME_DIR")
        try:
            os.environ["AI_CAR_RUNTIME_DIR"] = os.path.join(self.root, "runtime")
            path = C.task_report_path("abc123", "preflight.json")
        finally:
            if old is None:
                os.environ.pop("AI_CAR_RUNTIME_DIR", None)
            else:
                os.environ["AI_CAR_RUNTIME_DIR"] = old
        self.assertTrue(path.startswith(os.path.join(self.root, "runtime")))
        self.assertNotIn("_preflight.json", path)
        self.assertTrue(path.endswith(os.path.join("reports", "abc123", "preflight.json")))

    def test_task_report_path_rejects_path_traversal(self):
        from core import config as C

        with self.assertRaises(ValueError):
            C.task_report_path("../../etc", "preflight.json")
        with self.assertRaises(ValueError):
            C.task_report_path("", "preflight.json")

    def test_preflight_report_argument_writes_given_path(self):
        import subprocess
        scripts = SCRIPTS
        sched = os.path.join(self.root, "empty.csv")
        outdir = os.path.join(self.root, "out")
        os.makedirs(outdir)
        with open(sched, "w", encoding="utf-8") as handle:
            handle.write("日期,时点,形态\n")
        report = os.path.join(self.root, "reports", "x", "preflight.json")
        proc = subprocess.run(
            [sys.executable, os.path.join(scripts, "preflight.py"),
             "--sched", sched, "--outdir", outdir, "--new", "--report", report],
            cwd=scripts, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=120,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertTrue(os.path.isfile(report))
        self.assertFalse(os.path.exists(os.path.join(outdir, "_preflight.json")))

    # ---- F11：失败现场永不自动删除 ----
    def test_failed_compose_never_deletes_files(self):
        path = os.path.join(self.root, "small.mp4")
        with open(path, "wb") as handle:
            handle.write(b"x" * 10)
        scene = evaluate_failed_compose(path)
        self.assertTrue(os.path.isfile(path))
        self.assertTrue(scene["needs_human"])
        self.assertEqual(scene["bytes"], 10)

    def test_failed_compose_missing_file(self):
        scene = evaluate_failed_compose(os.path.join(self.root, "missing.mp4"))
        self.assertFalse(scene["needs_human"])
        self.assertEqual(scene["bytes"], 0)

    # ---- F13：预检超时 ----
    def test_preflight_timeout_env(self):
        old = os.environ.get("AI_CAR_PREFLIGHT_TIMEOUT")
        try:
            os.environ.pop("AI_CAR_PREFLIGHT_TIMEOUT", None)
            self.assertEqual(preflight_timeout(900), 900)
            os.environ["AI_CAR_PREFLIGHT_TIMEOUT"] = "30"
            self.assertEqual(preflight_timeout(900), 30)
            os.environ["AI_CAR_PREFLIGHT_TIMEOUT"] = "abc"
            with self.assertRaises(HumanInterventionRequired):
                preflight_timeout(900)
            os.environ["AI_CAR_PREFLIGHT_TIMEOUT"] = "0"
            with self.assertRaises(HumanInterventionRequired):
                preflight_timeout(900)
        finally:
            if old is None:
                os.environ.pop("AI_CAR_PREFLIGHT_TIMEOUT", None)
            else:
                os.environ["AI_CAR_PREFLIGHT_TIMEOUT"] = old

    def test_run_preflight_timeout_becomes_human_gate(self):
        cmd = [sys.executable, "-c", "import time; time.sleep(10)"]
        started = time.time()
        with self.assertRaises(HumanInterventionRequired):
            run_preflight(cmd, self.root, 1)
        self.assertLess(time.time() - started, 9)


class PreflightTimeoutLimitTests(unittest.TestCase):
    """F13 补齐：严格正整数解析、硬上限、bytes 诊断保留。"""

    ENV = "AI_CAR_PREFLIGHT_TIMEOUT"

    def setUp(self):
        self._old = os.environ.get(self.ENV)
        os.environ.pop(self.ENV, None)

    def tearDown(self):
        if self._old is None:
            os.environ.pop(self.ENV, None)
        else:
            os.environ[self.ENV] = self._old

    def test_defaults_and_cap_constant(self):
        from core.workflow.content import DEFAULT_CONTENT_PREFLIGHT_TIMEOUT, PREFLIGHT_TIMEOUT_MAX
        from core.workflow.weekly import DEFAULT_WEEK_PREFLIGHT_TIMEOUT

        self.assertEqual(PREFLIGHT_TIMEOUT_MAX, 7200)
        self.assertEqual(DEFAULT_CONTENT_PREFLIGHT_TIMEOUT, 900)
        self.assertEqual(DEFAULT_WEEK_PREFLIGHT_TIMEOUT, 1800)
        self.assertEqual(preflight_timeout(DEFAULT_CONTENT_PREFLIGHT_TIMEOUT), 900)
        self.assertEqual(preflight_timeout(DEFAULT_WEEK_PREFLIGHT_TIMEOUT), 1800)

    def test_valid_integers(self):
        for raw, expected in (("1", 1), ("60", 60), ("7200", 7200)):
            os.environ[self.ENV] = raw
            self.assertEqual(preflight_timeout(900), expected)

    def test_boundary_max_accepted(self):
        os.environ[self.ENV] = "7200"
        self.assertEqual(preflight_timeout(900), 7200)

    def test_over_max_rejected(self):
        os.environ[self.ENV] = "7201"
        with self.assertRaises(HumanInterventionRequired) as ctx:
            preflight_timeout(900)
        self.assertIn("7200", str(ctx.exception))

    def test_zero_and_negative_rejected(self):
        for raw in ("0", "-1", "-7200"):
            os.environ[self.ENV] = raw
            with self.assertRaises(HumanInterventionRequired):
                preflight_timeout(900)

    def test_decimal_and_scientific_rejected(self):
        for raw in ("60.5", "60.0", "0.5", "1e3", "7.2E3", "1E+3"):
            os.environ[self.ENV] = raw
            with self.assertRaises(HumanInterventionRequired):
                preflight_timeout(900)

    def test_whitespace_and_sign_rejected(self):
        for raw in (" 60", "60 ", "", "   ", "+60", "6 0"):
            os.environ[self.ENV] = raw
            with self.assertRaises(HumanInterventionRequired):
                preflight_timeout(900)

    def test_non_numeric_rejected(self):
        for raw in ("abc", "60s", "0x20", "７２００"):
            os.environ[self.ENV] = raw
            with self.assertRaises(HumanInterventionRequired):
                preflight_timeout(900)

    def test_invalid_default_rejected(self):
        for value in (0, -1, 7201, 60.5, True):
            with self.assertRaises(HumanInterventionRequired):
                preflight_timeout(value)

    def test_run_preflight_rejects_timeout_above_cap(self):
        started = time.time()
        with self.assertRaises(HumanInterventionRequired) as ctx:
            run_preflight([sys.executable, "-c", "pass"], os.getcwd(), 7201)
        self.assertLess(time.time() - started, 5, "越界超时应在启动子进程前被拒绝")
        self.assertIn("7200", str(ctx.exception))

    def test_run_preflight_rejects_zero_timeout(self):
        with self.assertRaises(HumanInterventionRequired):
            run_preflight([sys.executable, "-c", "pass"], os.getcwd(), 0)

    def test_timeout_message_keeps_bytes_output_tail(self):
        import subprocess as sp
        from unittest import mock

        exc = sp.TimeoutExpired(
            cmd=["preflight.py"], timeout=2,
            output=b"row 3 red: duration 10.4s",
            stderr=b"ffmpeg: moov atom not found",
        )
        with mock.patch("core.workflow.content.subprocess.run", side_effect=exc):
            with self.assertRaises(HumanInterventionRequired) as ctx:
                run_preflight(["preflight.py"], os.getcwd(), 2)
        message = str(ctx.exception)
        self.assertIn("duration 10.4s", message)
        self.assertIn("moov atom not found", message)

    def test_decode_stream_handles_bytes_and_str(self):
        from core.workflow.content import _decode_stream

        self.assertEqual(_decode_stream(b"ok"), "ok")
        self.assertEqual(_decode_stream(b"\xff\xfeabc"), "\ufffd\ufffdabc")
        self.assertEqual(_decode_stream("ok"), "ok")
        self.assertEqual(_decode_stream(None), "")


class WeeklyPreflightTimeoutTests(unittest.TestCase):
    """单条与整周共用同一上限逻辑。"""

    ENV = "AI_CAR_PREFLIGHT_TIMEOUT"

    def setUp(self):
        self._old = os.environ.get(self.ENV)
        os.environ.pop(self.ENV, None)

    def tearDown(self):
        if self._old is None:
            os.environ.pop(self.ENV, None)
        else:
            os.environ[self.ENV] = self._old

    def test_weekly_default_goes_through_same_resolver(self):
        from core.workflow.weekly import DEFAULT_WEEK_PREFLIGHT_TIMEOUT

        os.environ[self.ENV] = "1800"
        self.assertEqual(preflight_timeout(DEFAULT_WEEK_PREFLIGHT_TIMEOUT), 1800)
        os.environ[self.ENV] = "7201"
        with self.assertRaises(HumanInterventionRequired):
            preflight_timeout(DEFAULT_WEEK_PREFLIGHT_TIMEOUT)

    def test_weekly_module_uses_shared_helpers(self):
        from core.workflow import weekly as weekly_module

        with open(weekly_module.__file__, "r", encoding="utf-8") as handle:
            source = handle.read()
        self.assertIn("preflight_timeout(", source)
        self.assertIn("run_preflight(", source)
        self.assertIn("DEFAULT_WEEK_PREFLIGHT_TIMEOUT", source)


class WeeklyFrozenOutputTests(unittest.TestCase):
    """F9：整周生产必须把冻结的输出目录传给子任务，不用执行时环境变量。"""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = TaskStore(os.path.join(self.temp.name, "t.sqlite3"))
        self.runner = WorkflowRunner(self.store)
        self.schedule = os.path.join(self.temp.name, "s.csv")
        with open(self.schedule, "wb") as handle:
            handle.write(b"date,time\n")
        self.digest = file_sha256(self.schedule)

    def tearDown(self):
        self.temp.cleanup()

    def test_child_payload_carries_frozen_roots(self):
        roots = output_roots(self.temp.name, "本周", "2026-12-21至12-27")
        seen = []

        def factory(store):
            def record(ctx):
                seen.append(dict(ctx["payload"]["output_paths"]))
                return {"ok": True}
            return [WorkflowStep("first", record, max_attempts=1)]

        steps = [
            WorkflowStep("validate_week", lambda ctx: {
                "items": 1, "keys": ["k1"], "schedule_sha256": self.digest,
            }, max_attempts=1),
            WorkflowStep("produce_week",
                         lambda ctx: produce_week(self.store, ctx, factory),
                         max_attempts=1),
        ]
        parent = self.store.create_task("weekly_production", {
            "schedule_path": self.schedule, "week": "2026-12-21至12-27",
            "period": "本周", "output_paths": roots,
        })
        result = self.runner.run(parent["task_id"], steps)
        self.assertEqual(result.status, TASK_COMPLETED)
        self.assertEqual(seen, [roots])

    def test_weekly_without_frozen_roots_is_blocked(self):
        steps = [
            WorkflowStep("validate_week", lambda ctx: {
                "items": 1, "keys": ["k1"], "schedule_sha256": self.digest,
            }, max_attempts=1),
            WorkflowStep("produce_week",
                         lambda ctx: produce_week(self.store, ctx, None),
                         max_attempts=1),
        ]
        parent = self.store.create_task("weekly_production", {
            "schedule_path": self.schedule, "week": "2026-12-21至12-27",
            "period": "本周",
        })
        result = self.runner.run(parent["task_id"], steps)
        self.assertEqual(result.status, TASK_NEEDS_HUMAN)
        self.assertIn("输出目录", result.error)


class ScheduleSnapshotGuardTests(unittest.TestCase):
    """F7：排期快照不可原地改写；执行中/恢复时变化都必须停下转人工。"""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.schedule = os.path.join(self.temp.name, "s.csv")
        with open(self.schedule, "wb") as handle:
            handle.write(b"date,time\n2026-12-21,07:00\n")
        self.digest = file_sha256(self.schedule)

    def tearDown(self):
        self.temp.cleanup()

    def _mutate(self):
        with open(self.schedule, "wb") as handle:
            handle.write(b"date,time\n2026-12-21,11:00\n")

    def test_execution_detects_schedule_change(self):
        from core.workflow.content import _assert_schedule_unchanged

        _assert_schedule_unchanged(self.schedule, self.digest)
        self._mutate()
        with self.assertRaises(HumanInterventionRequired) as ctx:
            _assert_schedule_unchanged(self.schedule, self.digest)
        self.assertIn("--rebuild-task", str(ctx.exception))

    def test_resume_after_schedule_change_blocks(self):
        step = build_week_steps(TaskStore(
            os.path.join(self.temp.name, "t.sqlite3")
        ))[0]
        self._mutate()
        ctx = {
            "task_id": "t", "payload": {
                "schedule_path": self.schedule,
                "schedule_sha256": self.digest,
                "week": "2026-12-21至12-27",
            },
        }
        with self.assertRaises(HumanInterventionRequired):
            step.handler(ctx)

    def test_path_traversal_is_rejected(self):
        payload = {
            "key": "k", "schedule_path": "s.csv",
            "output_paths": {
                "imgdir": os.path.join(self.temp.name, "imgs"),
                "outdir": os.path.join(self.temp.name, "videos"),
            },
        }
        for rec in ({"成图": "../x.png", "视频文件名": "a.mp4"},
                    {"成图": "a.png", "视频文件名": "..\\a.mp4"},
                    {"成图": "a.jpg", "视频文件名": "a.mp4"}):
            with self.assertRaises(HumanInterventionRequired):
                _paths(payload, rec)


class PreflightReportIsolationTests(unittest.TestCase):
    """F10：质量报告不写进仓库，也不覆盖受跟踪的 _preflight.json。"""

    def test_content_workflow_writes_report_outside_repo(self):
        source = open(content_module.__file__, "r", encoding="utf-8").read()
        try:
            self.assertIn("--report", source)
            self.assertNotIn('os.path.join(meta["video_dir"], "_preflight.json")', source)
        finally:
            source = None

    def test_weekly_workflow_writes_report_outside_repo(self):
        from core.workflow import weekly as weekly_module

        with open(weekly_module.__file__, "r", encoding="utf-8") as handle:
            source = handle.read()
        self.assertIn("--report", source)
        self.assertNotIn('os.path.join(outdir, "_preflight.json")', source)


if __name__ == "__main__":
    unittest.main()
