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


class TaskEngineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = TaskStore(os.path.join(self.temp.name, "tasks.sqlite3"))
        self.runner = WorkflowRunner(self.store)

    def tearDown(self):
        self.temp.cleanup()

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

    def test_illegal_transition_is_rejected(self):
        task = self.store.create_task("transition_test", {})
        with self.assertRaises(ValueError):
            self.store.set_task_status(task["task_id"], "completed")


if __name__ == "__main__":
    unittest.main()
