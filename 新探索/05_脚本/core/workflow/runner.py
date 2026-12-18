# -*- coding: utf-8 -*-
"""可恢复的顺序工作流执行器。

注意：对外部副作用采用 at-least-once 语义。若进程在外部操作成功后、
步骤结果落库前崩溃，恢复时会再次调用 handler。handler 应使用上下文中的
idempotency_key 实现幂等；不能把 SQLite 事务误认为外部 API 的 exactly-once。

可靠性约定：
- 持有租约才允许写库；租约带单调 generation，过期或被他进程接管后本进程的
  任务/步骤/产物写入会被拒绝（LeaseLost）。
- 后台心跳在步骤执行期间续租，避免长子任务把父租约熬过期。
"""
import json
import threading

from core.tasks.models import (
    WorkflowResult, TASK_RUNNING, TASK_COMPLETED, TASK_FAILED,
    TASK_NEEDS_HUMAN, STEP_SUCCEEDED, HumanInterventionRequired, LeaseLost,
)

DEFAULT_LEASE_SECONDS = 3600
DEFAULT_HEARTBEAT_INTERVAL = 30.0


class LeaseHeartbeat:
    """轻量租约心跳：后台线程定期续租，失败即停止并记录原因。

    只做一条 UPDATE，不引入高并发；线程为 daemon 且 stop() 会 join，
    保证任务结束后不会残留后台线程。
    """

    def __init__(self, store, lease, interval=None, lease_seconds=None):
        self.store = store
        self.lease = lease
        self.interval = float(interval or DEFAULT_HEARTBEAT_INTERVAL)
        if self.interval <= 0:
            raise ValueError("心跳间隔必须大于 0")
        self.lease_seconds = lease_seconds
        self._stop = threading.Event()
        self._thread = None
        self._error = None
        self._lock = threading.Lock()

    @property
    def renewals(self):
        with self._lock:
            return getattr(self, "_renewals", 0)

    def start(self):
        if self._thread is not None:
            return self
        self._thread = threading.Thread(
            target=self._loop, name="ai-car-lease-heartbeat", daemon=True
        )
        self._thread.start()
        return self

    def _loop(self):
        while not self._stop.wait(self.interval):
            try:
                self.renew_once(check_first=False)
            except Exception as exc:  # noqa: BLE001 - 记录后停止，由主流程抛错
                with self._lock:
                    if self._error is None:
                        self._error = exc
                self._stop.set()
                return

    def renew_once(self, check_first=True):
        """同步续租一次；已失败的心跳不会重复写库。"""
        if check_first:
            self.check()
        renewed = self.store.renew_lease(self.lease, lease_seconds=self.lease_seconds)
        with self._lock:
            self.lease = renewed
            self._renewals = getattr(self, "_renewals", 0) + 1
        return renewed

    def check(self):
        with self._lock:
            error = self._error
        if error is not None:
            if isinstance(error, LeaseLost):
                raise LeaseLost("后台租约续期失败：%s" % error)
            raise LeaseLost("后台租约续期失败：%s: %s" % (type(error).__name__, error))
        return True

    def stop(self):
        self._stop.set()
        thread = self._thread
        self._thread = None
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=max(2.0, self.interval * 2))
        return self

    def __enter__(self):
        return self.start()

    def __exit__(self, exc_type, exc, tb):
        self.stop()
        return False


class WorkflowRunner:
    def __init__(self, store, lease_seconds=DEFAULT_LEASE_SECONDS,
                 heartbeat_interval=None):
        self.store = store
        self.lease_seconds = lease_seconds
        self.heartbeat_interval = heartbeat_interval

    def run(self, task_id, steps, resume=True):
        lease = self.store.acquire_lease(task_id, lease_seconds=self.lease_seconds)
        interval = self.heartbeat_interval
        if interval is None:
            interval = max(1.0, float(self.lease_seconds) / 6.0)
        heartbeat = LeaseHeartbeat(
            self.store, lease, interval=interval, lease_seconds=self.lease_seconds
        ).start()
        try:
            return self._run_locked(task_id, steps, resume, heartbeat)
        finally:
            heartbeat.stop()
            try:
                self.store.release_task_lease(
                    task_id, lease.token, generation=lease.generation
                )
            except LeaseLost:
                pass

    def _run_locked(self, task_id, steps, resume, heartbeat):
        lease = heartbeat.lease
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
        self.store.set_task_status(task_id, TASK_RUNNING, fence=lease)

        outputs = {}
        for index, step in enumerate(steps):
            heartbeat.renew_once()
            row = self.store.ensure_step(
                task_id, step.name, index, version=step.version,
                input_data={"task_kind": task["kind"]},
                fence=lease,
            )
            if row["status"] == STEP_SUCCEEDED:
                outputs[step.name] = row.get("output")
                continue

            last_error = None
            initial_step_status = row["status"]
            for attempt in range(step.max_attempts):
                row = self.store.start_step(task_id, step.name, fence=lease)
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
                    "fence": lease,
                    "lease_generation": lease.generation,
                    "renew_lease": heartbeat.renew_once,
                }
                try:
                    output = step.handler(context)
                    # 先确保输出可以 JSON 序列化，再写入完成状态。
                    output = json.loads(
                        json.dumps(output, ensure_ascii=False, default=str)
                    )
                    heartbeat.check()
                    self.store.finish_step(task_id, step.name, output, fence=lease)
                    outputs[step.name] = output
                    last_error = None
                    break
                except HumanInterventionRequired as exc:
                    self.store.fail_step(
                        task_id, step.name, str(exc), needs_human=True, fence=lease
                    )
                    self.store.set_task_status(
                        task_id, TASK_NEEDS_HUMAN, error=str(exc), fence=lease
                    )
                    return WorkflowResult(
                        task_id, TASK_NEEDS_HUMAN, outputs,
                        failed_step=step.name, error=str(exc),
                    )
                except LeaseLost:
                    # 租约已失效时不允许再写任何状态，交由接手者处理。
                    raise
                except Exception as exc:  # noqa: BLE001
                    last_error = "%s: %s" % (type(exc).__name__, exc)
                    self.store.fail_step(task_id, step.name, last_error, fence=lease)

            if last_error is not None:
                self.store.set_task_status(
                    task_id, TASK_FAILED, error=last_error, fence=lease
                )
                return WorkflowResult(
                    task_id, TASK_FAILED, outputs,
                    failed_step=step.name, error=last_error,
                )

        self.store.set_task_status(task_id, TASK_COMPLETED, result=outputs, fence=lease)
        return WorkflowResult(task_id, TASK_COMPLETED, outputs)
