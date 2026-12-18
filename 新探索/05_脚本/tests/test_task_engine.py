# -*- coding: utf-8 -*-
"""任务中心单元测试：仅使用 Python 标准库，可在无生产素材环境运行。"""
import os
import sys
import tempfile
import unittest

SCRIPTS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

from core.tasks.models import (
    WorkflowStep, TASK_COMPLETED, TASK_FAILED, TASK_NEEDS_HUMAN,
    HumanInterventionRequired,
)
from core.tasks.store import TaskStore
from core.workflow.runner import WorkflowRunner
from core.evidence.validate import require_publishable_evidence
from core.workflow.content import build_content_steps, file_sha256
from core.workflow.weekly import build_week_steps
from core.workflow.ids import content_task_id, weekly_task_id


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


if __name__ == "__main__":
    unittest.main()
