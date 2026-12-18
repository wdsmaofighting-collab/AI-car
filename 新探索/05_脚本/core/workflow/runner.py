# -*- coding: utf-8 -*-
"""可恢复的顺序工作流执行器。

注意：对外部副作用采用 at-least-once 语义。若进程在外部操作成功后、
步骤结果落库前崩溃，恢复时会再次调用 handler。handler 应使用上下文中的
idempotency_key 实现幂等；不能把 SQLite 事务误认为外部 API 的 exactly-once。
"""
from core.tasks.models import (
    WorkflowResult, TASK_RUNNING, TASK_COMPLETED, TASK_FAILED,
    TASK_NEEDS_HUMAN, STEP_SUCCEEDED, HumanInterventionRequired,
)


class WorkflowRunner:
    def __init__(self, store):
        self.store = store

    def run(self, task_id, steps, resume=True):
        lease_token = self.store.acquire_task_lease(task_id)
        try:
            return self._run_locked(task_id, steps, resume, lease_token)
        finally:
            self.store.release_task_lease(task_id, lease_token)

    def _run_locked(self, task_id, steps, resume, lease_token):
        task = self.store.get_task(task_id)
        if task is None:
            raise KeyError("任务不存在：%s" % task_id)
        if task["status"] == TASK_COMPLETED:
            return WorkflowResult(task_id, TASK_COMPLETED, task.get("result") or {})
        names = [step.name for step in steps]
        if len(names) != len(set(names)):
            raise ValueError("同一工作流内 step.name 必须唯一")
        if task["status"] == TASK_FAILED and not resume:
            raise ValueError("任务已失败；需显式允许 resume 才能重试")
        if task["status"] == TASK_NEEDS_HUMAN:
            raise ValueError("任务需要人工处理，不能自动越过人工闸门")
        self.store.set_task_status(task_id, TASK_RUNNING)

        outputs = {}
        for index, step in enumerate(steps):
            self.store.renew_task_lease(task_id, lease_token)
            row = self.store.ensure_step(
                task_id, step.name, index, version=step.version,
                input_data={"task_kind": task["kind"]},
            )
            if row["status"] == STEP_SUCCEEDED:
                outputs[step.name] = row.get("output")
                continue

            last_error = None
            initial_step_status = row["status"]
            for attempt in range(step.max_attempts):
                row = self.store.start_step(task_id, step.name)
                context = {
                    "task_id": task_id,
                    "task_kind": task["kind"],
                    "payload": task["payload"],
                    "outputs": dict(outputs),
                    "step_name": step.name,
                    "step_attempt": row["attempts"],
                    "idempotency_key": row["idempotency_key"],
                    "recovered_from_running": (
                        initial_step_status == "running" and attempt == 0
                    ),
                    "renew_lease": lambda: self.store.renew_task_lease(
                        task_id, lease_token
                    ),
                }
                try:
                    output = step.handler(context)
                    # 先确保输出可以 JSON 序列化，再写入完成状态。
                    import json
                    output = json.loads(
                        json.dumps(output, ensure_ascii=False, default=str)
                    )
                    self.store.finish_step(task_id, step.name, output)
                    outputs[step.name] = output
                    last_error = None
                    break
                except HumanInterventionRequired as exc:
                    self.store.fail_step(task_id, step.name, str(exc), needs_human=True)
                    self.store.set_task_status(task_id, TASK_NEEDS_HUMAN, error=str(exc))
                    return WorkflowResult(
                        task_id, TASK_NEEDS_HUMAN, outputs,
                        failed_step=step.name, error=str(exc),
                    )
                except Exception as exc:  # noqa: BLE001
                    last_error = "%s: %s" % (type(exc).__name__, exc)
                    self.store.fail_step(task_id, step.name, last_error)

            if last_error is not None:
                self.store.set_task_status(task_id, TASK_FAILED, error=last_error)
                return WorkflowResult(
                    task_id, TASK_FAILED, outputs,
                    failed_step=step.name, error=last_error,
                )

        self.store.set_task_status(task_id, TASK_COMPLETED, result=outputs)
        return WorkflowResult(task_id, TASK_COMPLETED, outputs)
