# -*- coding: utf-8 -*-
"""SQLite 任务存储：任务、步骤、产物和事件统一持久化。

可靠性约定：
- 状态迁移使用条件更新（CAS），检查与写入在同一 BEGIN IMMEDIATE 事务内完成。
- 租约带单调递增 generation（fencing token）；持旧代次的执行者不能再写任务、步骤或产物。
"""
import hashlib
import json
import os
import sqlite3
import uuid
from collections import namedtuple
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from core.tasks.models import (
    TASK_STATUSES, TASK_TRANSITIONS, STEP_STATUSES,
    TASK_PENDING, TASK_RUNNING, TASK_COMPLETED, TASK_FAILED, TASK_NEEDS_HUMAN,
    STEP_PENDING, TaskStateConflict, LeaseLost, StepInputConflict,
    HumanInterventionRequired,
)

SCHEMA_VERSION = 3

# 租约最小有效期；默认仍是 3600 秒，这里只放宽下限以便短租约场景（测试、心跳验证）。
MIN_LEASE_SECONDS = 1

TaskLease = namedtuple("TaskLease", ["task_id", "token", "generation", "expires_at"])


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def lease_now():
    """租约时间戳用毫秒精度：秒级截断会让短租约在原地过期。"""
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def default_db_path():
    """默认放在用户配置目录，避免任务数据库、日志和缓存进入 Git。"""
    override = os.environ.get("AI_CAR_TASK_DB", "").strip()
    if override:
        return os.path.abspath(os.path.expanduser(override))
    return str(Path.home() / ".ai-car" / "runtime" / "tasks.sqlite3")


def _json_dump(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str)


def canonical_json(value):
    """规范化 JSON：键排序、无空格，用于输入摘要，保证 key 顺序不影响身份。"""
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str
    )


def _json_load(value, fallback=None):
    if value in (None, ""):
        return fallback
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return fallback


class TaskStore:
    """每次操作独立连接 SQLite，退出操作时显式关闭连接。"""

    def __init__(self, db_path=None, timeout=30):
        self.db_path = os.path.abspath(os.path.expanduser(db_path or default_db_path()))
        self.timeout = timeout
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def _connect(self):
        """提供带事务语义且保证关闭的连接上下文。

        sqlite3.Connection 自身的 with 只负责提交/回滚，不负责 close；
        外层 finally 确保 Windows 上及时释放数据库文件句柄。
        """
        conn = sqlite3.connect(self.db_path, timeout=self.timeout)
        try:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("PRAGMA busy_timeout=%d" % int(self.timeout * 1000))
            with conn:
                yield conn
        finally:
            conn.close()

    def initialize(self):
        with self._connect() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS tasks (
                    task_id TEXT PRIMARY KEY,
                    kind TEXT NOT NULL,
                    status TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    result_json TEXT,
                    error TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    started_at TEXT,
                    finished_at TEXT,
                    lease_generation INTEGER NOT NULL DEFAULT 0
                );
                CREATE INDEX IF NOT EXISTS idx_tasks_status_created
                    ON tasks(status, created_at);

                CREATE TABLE IF NOT EXISTS task_steps (
                    task_id TEXT NOT NULL,
                    step_name TEXT NOT NULL,
                    step_order INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    idempotency_key TEXT NOT NULL,
                    input_json TEXT,
                    input_digest TEXT NOT NULL DEFAULT '',
                    output_json TEXT,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    error TEXT,
                    started_at TEXT,
                    finished_at TEXT,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY(task_id, step_name),
                    FOREIGN KEY(task_id) REFERENCES tasks(task_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS artifacts (
                    artifact_id TEXT PRIMARY KEY,
                    task_id TEXT NOT NULL,
                    step_name TEXT,
                    kind TEXT NOT NULL,
                    path TEXT NOT NULL,
                    metadata_json TEXT,
                    created_at TEXT NOT NULL,
                    UNIQUE(task_id, kind, path),
                    FOREIGN KEY(task_id) REFERENCES tasks(task_id) ON DELETE CASCADE
                );
                CREATE INDEX IF NOT EXISTS idx_artifacts_task
                    ON artifacts(task_id);

                CREATE TABLE IF NOT EXISTS evidence (
                    evidence_id TEXT PRIMARY KEY,
                    task_id TEXT NOT NULL,
                    step_name TEXT,
                    metric TEXT NOT NULL,
                    value_json TEXT NOT NULL,
                    unit TEXT,
                    source_ref TEXT NOT NULL,
                    observed_at TEXT NOT NULL,
                    period TEXT,
                    definition TEXT,
                    status TEXT NOT NULL,
                    metadata_json TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(task_id) REFERENCES tasks(task_id) ON DELETE CASCADE
                );
                CREATE INDEX IF NOT EXISTS idx_evidence_task
                    ON evidence(task_id, metric);

                CREATE TABLE IF NOT EXISTS task_leases (
                    task_id TEXT PRIMARY KEY,
                    owner_token TEXT NOT NULL,
                    generation INTEGER NOT NULL DEFAULT 0,
                    expires_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(task_id) REFERENCES tasks(task_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS task_events (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT NOT NULL,
                    step_name TEXT,
                    event_type TEXT NOT NULL,
                    message TEXT,
                    details_json TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(task_id) REFERENCES tasks(task_id) ON DELETE CASCADE
                );
                CREATE INDEX IF NOT EXISTS idx_events_task
                    ON task_events(task_id, event_id);
            """)
            self._migrate_schema(conn)
            conn.execute("PRAGMA user_version=%d" % SCHEMA_VERSION)

    def _migrate_schema(self, conn):
        """幂等迁移：只补列，不重建表、不清数据，可重复执行。"""
        additions = {
            "tasks": (("lease_generation", "INTEGER NOT NULL DEFAULT 0"),),
            "task_leases": (("generation", "INTEGER NOT NULL DEFAULT 0"),),
            "task_steps": (("input_digest", "TEXT NOT NULL DEFAULT ''"),),
        }
        for table, columns in additions.items():
            existing = {row["name"] for row in conn.execute(
                "PRAGMA table_info(%s)" % table
            )}
            for column, ddl in columns:
                if column not in existing:
                    conn.execute("ALTER TABLE %s ADD COLUMN %s %s" % (table, column, ddl))

    @staticmethod
    def _assert_fence(conn, task_id, fence):
        """校验 fencing token；不匹配即拒绝写入。

        fence 可以是 TaskLease、dict 或 (token, generation) 二元组。
        """
        if fence is None:
            return
        if isinstance(fence, dict):
            token = fence.get("token") or fence.get("owner_token")
            generation = fence.get("generation")
        elif hasattr(fence, "token"):
            token = fence.token
            generation = getattr(fence, "generation", None)
        elif isinstance(fence, (tuple, list)) and len(fence) == 2:
            token, generation = fence
        else:
            raise ValueError("fence 格式无效，应传 TaskLease 或 (owner_token, generation)")
        if not token:
            raise ValueError("fence 缺少 owner_token")
        row = conn.execute(
            "SELECT owner_token, generation, expires_at FROM task_leases WHERE task_id=?",
            (task_id,),
        ).fetchone()
        if row is None:
            raise LeaseLost("任务租约不存在，当前执行者已失去写权限：%s" % task_id)
        if row["owner_token"] != token:
            raise LeaseLost("任务租约已被其他执行者接管：%s" % task_id)
        if generation is not None and int(row["generation"]) != int(generation):
            raise LeaseLost(
                "任务租约代次已失效（当前 %s，持有 %s）：%s" %
                (row["generation"], generation, task_id)
            )
        if row["expires_at"] <= lease_now():
            raise LeaseLost("任务租约已过期：%s" % task_id)

    def create_task(self, kind, payload=None, task_id=None):
        if not kind or not str(kind).strip():
            raise ValueError("任务 kind 不能为空")
        task_id = task_id or uuid.uuid4().hex
        now = utc_now()
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO tasks
                   (task_id, kind, status, payload_json, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (task_id, str(kind), TASK_PENDING, _json_dump(payload or {}), now, now),
            )
            self._event(conn, task_id, None, "task_created", "任务已创建",
                        {"kind": str(kind)})
        return self.get_task(task_id)

    def get_task(self, task_id, include_steps=True):
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM tasks WHERE task_id=?", (task_id,)).fetchone()
            if row is None:
                return None
            result = dict(row)
            result["payload"] = _json_load(result.pop("payload_json"), {})
            result["result"] = _json_load(result.pop("result_json"), None)
            if include_steps:
                rows = conn.execute(
                    "SELECT * FROM task_steps WHERE task_id=? ORDER BY step_order, step_name",
                    (task_id,),
                ).fetchall()
                result["steps"] = [self._decode_step(x) for x in rows]
            return result

    def list_tasks(self, status=None, limit=50):
        limit = max(1, min(int(limit), 500))
        with self._connect() as conn:
            if status:
                if status not in TASK_STATUSES:
                    raise ValueError("未知任务状态：%s" % status)
                rows = conn.execute(
                    "SELECT * FROM tasks WHERE status=? ORDER BY created_at DESC LIMIT ?",
                    (status, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM tasks ORDER BY created_at DESC LIMIT ?", (limit,)
                ).fetchall()
            out = []
            for row in rows:
                item = dict(row)
                item["payload"] = _json_load(item.pop("payload_json"), {})
                item["result"] = _json_load(item.pop("result_json"), None)
                out.append(item)
            return out

    def set_task_status(self, task_id, status, error=None, result=None,
                        expected_status=None, fence=None):
        """原子状态迁移：读、校验、条件更新和事件写入在同一事务内完成。"""
        if status not in TASK_STATUSES:
            raise ValueError("未知任务状态：%s" % status)
        now = utc_now()
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            self._assert_fence(conn, task_id, fence)
            row = conn.execute(
                "SELECT status FROM tasks WHERE task_id=?", (task_id,)
            ).fetchone()
            if row is None:
                raise KeyError("任务不存在：%s" % task_id)
            old = row["status"]
            if expected_status is not None and old != expected_status:
                raise TaskStateConflict(
                    "任务状态冲突：当前 %s，期望 %s（task_id=%s）" %
                    (old, expected_status, task_id)
                )
            if status != old and status not in TASK_TRANSITIONS[old]:
                raise ValueError("非法任务状态迁移：%s -> %s" % (old, status))
            started = now if status == TASK_RUNNING and old != TASK_RUNNING else None
            finished = now if status in (TASK_COMPLETED, TASK_FAILED, TASK_NEEDS_HUMAN) else None
            cur = conn.execute(
                """UPDATE tasks SET status=?, error=?, result_json=COALESCE(?, result_json),
                   updated_at=?, started_at=COALESCE(started_at, ?),
                   finished_at=? WHERE task_id=? AND status=?""",
                (status, error, _json_dump(result) if result is not None else None,
                 now, started, finished, task_id, old),
            )
            if cur.rowcount != 1:
                raise TaskStateConflict(
                    "任务状态已被其他执行者修改：%s（本进程读到 %s）" % (task_id, old)
                )
            self._event(conn, task_id, None, "task_status",
                        "%s -> %s" % (old, status), {"error": error} if error else {})
        return self.get_task(task_id)

    def ensure_step(self, task_id, step_name, step_order, version="1",
                    input_data=None, fence=None):
        """登记步骤身份。身份 = task_id + step_name + version + 规范化输入摘要。

        输入发生变化时明确拒绝复用旧 output，绝不静默用旧结果处理新输入。
        """
        idem = hashlib.sha256(
            ("%s:%s:%s" % (task_id, step_name, version)).encode("utf-8")
        ).hexdigest()
        normalized_input = input_data or {}
        digest = hashlib.sha256(
            canonical_json(normalized_input).encode("utf-8")
        ).hexdigest()
        now = utc_now()
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            self._assert_fence(conn, task_id, fence)
            conn.execute(
                """INSERT OR IGNORE INTO task_steps
                   (task_id, step_name, step_order, status, idempotency_key,
                    input_json, input_digest, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (task_id, step_name, int(step_order), STEP_PENDING, idem,
                 _json_dump(normalized_input), digest, now),
            )
            row = conn.execute(
                "SELECT * FROM task_steps WHERE task_id=? AND step_name=?",
                (task_id, step_name),
            ).fetchone()
            if row["idempotency_key"] != idem:
                raise ValueError(
                    "步骤版本已变化，请使用新的 step name 或显式迁移：%s" % step_name
                )
            stored = row["input_digest"] or ""
            if stored and stored != digest:
                raise StepInputConflict(
                    "步骤输入已变化，拒绝复用旧结果：%s（旧 %s / 新 %s）；"
                    "如需按新输入重跑，请使用新的 step name。" %
                    (step_name, stored[:12], digest[:12])
                )
            if not stored:
                # 旧库遗留行没有摘要：只有“从未执行过”的步骤可以补登记；
                # 已有执行记录的步骤无法证明本次输入与历史一致，必须转人工。
                if row["status"] != STEP_PENDING or (row["output_json"] or ""):
                    raise HumanInterventionRequired(
                        "步骤「%s」缺少输入摘要且已有执行记录，无法证明本次输入与历史一致；"
                        "请核对后使用新的 step name 重跑，或人工确认复用。" % step_name
                    )
                conn.execute(
                    """UPDATE task_steps SET input_digest=?, updated_at=?
                       WHERE task_id=? AND step_name=? AND (input_digest IS NULL OR input_digest='')""",
                    (digest, now, task_id, step_name),
                )
                self._event(conn, task_id, step_name, "step_input_backfilled",
                            "旧步骤输入摘要已补登记", {"input_digest": digest})
                row = conn.execute(
                    "SELECT * FROM task_steps WHERE task_id=? AND step_name=?",
                    (task_id, step_name),
                ).fetchone()
            decoded = self._decode_step(row)
        return decoded

    def start_step(self, task_id, step_name, fence=None):
        now = utc_now()
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            self._assert_fence(conn, task_id, fence)
            row = conn.execute(
                "SELECT status, attempts FROM task_steps WHERE task_id=? AND step_name=?",
                (task_id, step_name),
            ).fetchone()
            if row is None:
                raise KeyError("步骤不存在：%s" % step_name)
            if row["status"] != "succeeded":
                # 允许 pending/failed/needs_human 重试，也允许 running（上一轮进程中断后的恢复）。
                cur = conn.execute(
                    """UPDATE task_steps SET status='running', attempts=attempts+1,
                       error=NULL, started_at=?, finished_at=NULL, updated_at=?
                       WHERE task_id=? AND step_name=? AND status=?""",
                    (now, now, task_id, step_name, row["status"]),
                )
                if cur.rowcount != 1:
                    raise TaskStateConflict("步骤状态已被其他执行者修改：%s" % step_name)
                self._event(conn, task_id, step_name, "step_started",
                            "步骤开始，第 %d 次尝试" % (row["attempts"] + 1), {})
        return self.get_step(task_id, step_name)

    def finish_step(self, task_id, step_name, output=None, fence=None):
        now = utc_now()
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            self._assert_fence(conn, task_id, fence)
            cur = conn.execute(
                """UPDATE task_steps SET status='succeeded', output_json=?, error=NULL,
                   finished_at=?, updated_at=?
                   WHERE task_id=? AND step_name=? AND status='running'""",
                (_json_dump(output), now, now, task_id, step_name),
            )
            if cur.rowcount != 1:
                row = conn.execute(
                    "SELECT status FROM task_steps WHERE task_id=? AND step_name=?",
                    (task_id, step_name),
                ).fetchone()
                if row is None:
                    raise KeyError("步骤不存在：%s" % step_name)
                raise TaskStateConflict(
                    "步骤当前状态为 %s，不能标记完成：%s" % (row["status"], step_name)
                )
            self._event(conn, task_id, step_name, "step_succeeded", "步骤完成", {})
        return self.get_step(task_id, step_name)

    def fail_step(self, task_id, step_name, error, needs_human=False, fence=None):
        status = "needs_human" if needs_human else "failed"
        now = utc_now()
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            self._assert_fence(conn, task_id, fence)
            cur = conn.execute(
                """UPDATE task_steps SET status=?, error=?, finished_at=?, updated_at=?
                   WHERE task_id=? AND step_name=? AND status='running'""",
                (status, str(error), now, now, task_id, step_name),
            )
            if cur.rowcount != 1:
                row = conn.execute(
                    "SELECT status FROM task_steps WHERE task_id=? AND step_name=?",
                    (task_id, step_name),
                ).fetchone()
                if row is None:
                    raise KeyError("步骤不存在：%s" % step_name)
                raise TaskStateConflict(
                    "步骤当前状态为 %s，不能标记失败：%s" % (row["status"], step_name)
                )
            self._event(conn, task_id, step_name, "step_%s" % status,
                        str(error), {})
        return self.get_step(task_id, step_name)

    def get_step(self, task_id, step_name):
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM task_steps WHERE task_id=? AND step_name=?",
                (task_id, step_name),
            ).fetchone()
            return self._decode_step(row) if row else None

    def add_artifact(self, task_id, kind, path, step_name=None, metadata=None, fence=None):
        artifact_id = uuid.uuid4().hex
        now = utc_now()
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            self._assert_fence(conn, task_id, fence)
            conn.execute(
                """INSERT INTO artifacts
                   (artifact_id, task_id, step_name, kind, path, metadata_json, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(task_id, kind, path) DO UPDATE SET
                     step_name=excluded.step_name,
                     metadata_json=excluded.metadata_json""",
                (artifact_id, task_id, step_name, str(kind), str(path),
                 _json_dump(metadata or {}), now),
            )
            row = conn.execute(
                "SELECT * FROM artifacts WHERE task_id=? AND kind=? AND path=?",
                (task_id, str(kind), str(path)),
            ).fetchone()
            self._event(conn, task_id, step_name, "artifact_registered",
                        "%s: %s" % (kind, path), metadata or {})
        return self._decode_artifact(row)

    def find_artifact(self, task_id, kind, path):
        """按 task_id + kind + path 查询产物登记，用于恢复时校验归属。"""
        target = os.path.abspath(str(path))
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM artifacts WHERE task_id=? AND kind=?",
                (task_id, str(kind)),
            ).fetchall()
        for row in rows:
            item = self._decode_artifact(row)
            if os.path.abspath(item["path"]) == target:
                return item
        return None

    def list_artifacts(self, task_id):
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM artifacts WHERE task_id=? ORDER BY created_at, artifact_id",
                (task_id,),
            ).fetchall()
            return [self._decode_artifact(x) for x in rows]

    def add_evidence(self, task_id, metric, value, source_ref, observed_at,
                     period="", unit="", definition="", status="verified",
                     step_name=None, metadata=None):
        """登记一条可追溯证据；source_ref 可以是 URL 或仓库内/本地来源文件。"""
        if not str(metric or "").strip():
            raise ValueError("证据 metric 不能为空")
        if not str(source_ref or "").strip():
            raise ValueError("证据 source_ref 不能为空")
        if not str(observed_at or "").strip():
            raise ValueError("证据 observed_at 不能为空")
        if status not in ("verified", "provisional", "conflict", "rejected"):
            raise ValueError("未知证据状态：%s" % status)
        evidence_id = uuid.uuid4().hex
        now = utc_now()
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO evidence
                   (evidence_id, task_id, step_name, metric, value_json, unit,
                    source_ref, observed_at, period, definition, status,
                    metadata_json, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (evidence_id, task_id, step_name, str(metric), _json_dump(value),
                 str(unit or ""), str(source_ref), str(observed_at), str(period or ""),
                 str(definition or ""), status, _json_dump(metadata or {}), now),
            )
            self._event(conn, task_id, step_name, "evidence_registered",
                        "%s 来源已登记" % metric,
                        {"source_ref": source_ref, "status": status})
            row = conn.execute(
                "SELECT * FROM evidence WHERE evidence_id=?", (evidence_id,)
            ).fetchone()
            return self._decode_evidence(row)

    def list_evidence(self, task_id, include_rejected=True):
        with self._connect() as conn:
            if include_rejected:
                rows = conn.execute(
                    "SELECT * FROM evidence WHERE task_id=? ORDER BY created_at, evidence_id",
                    (task_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM evidence WHERE task_id=? AND status!='rejected' "
                    "ORDER BY created_at, evidence_id", (task_id,),
                ).fetchall()
            return [self._decode_evidence(x) for x in rows]

    def resolve_human_step(self, task_id, step_name, resolution=None):
        """人工处理完成后显式解锁该步骤；不会自动绕过人工闸门。"""
        if resolution is not None and not isinstance(resolution, dict):
            raise ValueError("resolution 必须是 dict")
        now = utc_now()
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            task = conn.execute(
                "SELECT status, payload_json FROM tasks WHERE task_id=?", (task_id,)
            ).fetchone()
            step = conn.execute(
                "SELECT status FROM task_steps WHERE task_id=? AND step_name=?",
                (task_id, step_name),
            ).fetchone()
            if task is None or step is None:
                raise KeyError("任务或步骤不存在")
            if task["status"] != "needs_human" or step["status"] != "needs_human":
                raise ValueError("只有 needs_human 状态的步骤可以人工解锁")
            cur_step = conn.execute(
                """UPDATE task_steps SET status='pending', error=NULL,
                   finished_at=NULL, updated_at=?
                   WHERE task_id=? AND step_name=? AND status='needs_human'""",
                (now, task_id, step_name),
            )
            if cur_step.rowcount != 1:
                raise TaskStateConflict("步骤状态已变化，解锁失败：%s" % step_name)
            payload = _json_load(task["payload_json"], {}) or {}
            resolution = resolution or {}
            if resolution.get("reuse_existing") is True:
                approved = list(payload.get("approved_existing") or [])
                if step_name not in approved:
                    approved.append(step_name)
                payload["approved_existing"] = approved
            cur_task = conn.execute(
                """UPDATE tasks SET status='pending', error=NULL, finished_at=NULL,
                   payload_json=?, updated_at=? WHERE task_id=? AND status='needs_human'""",
                (_json_dump(payload), now, task_id)
            )
            if cur_task.rowcount != 1:
                raise TaskStateConflict("任务状态已变化，解锁失败：%s" % task_id)
            self._event(conn, task_id, step_name, "human_gate_resolved",
                        "人工处理完成，允许重新执行",
                        resolution)
        return self.get_task(task_id)

    def acquire_lease(self, task_id, lease_seconds=3600):
        """原子获取租约并递增 fencing generation；返回 TaskLease。"""
        now_dt = datetime.now(timezone.utc)
        now = lease_now()
        expires = (now_dt + timedelta(
            seconds=max(MIN_LEASE_SECONDS, int(lease_seconds))
        )).isoformat(timespec="milliseconds")
        token = uuid.uuid4().hex
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT status, lease_generation FROM tasks WHERE task_id=?",
                (task_id,),
            ).fetchone()
            if row is None:
                raise KeyError("任务不存在：%s" % task_id)
            current = conn.execute(
                "SELECT owner_token, expires_at FROM task_leases WHERE task_id=?",
                (task_id,),
            ).fetchone()
            if current and current["expires_at"] > now:
                raise RuntimeError(
                    "任务正在由另一个进程执行，租约到期时间：%s" % current["expires_at"]
                )
            generation = int(row["lease_generation"] or 0) + 1
            conn.execute(
                "UPDATE tasks SET lease_generation=? WHERE task_id=?",
                (generation, task_id),
            )
            conn.execute(
                """INSERT INTO task_leases(task_id, owner_token, generation, expires_at, updated_at)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(task_id) DO UPDATE SET
                     owner_token=excluded.owner_token,
                     generation=excluded.generation,
                     expires_at=excluded.expires_at,
                     updated_at=excluded.updated_at""",
                (task_id, token, generation, expires, now),
            )
            self._event(conn, task_id, None, "lease_acquired",
                        "获取执行租约", {"generation": generation})
        return TaskLease(task_id, token, generation, expires)

    def acquire_task_lease(self, task_id, lease_seconds=3600):
        """兼容旧调用：只返回 owner_token。需要 fencing 时请用 acquire_lease。"""
        return self.acquire_lease(task_id, lease_seconds).token

    def renew_lease(self, lease, lease_seconds=None):
        """续期并校验 owner + generation + 未过期。"""
        if not isinstance(lease, TaskLease):
            raise TypeError("renew_lease 需要 acquire_lease 返回的 TaskLease")
        return self._renew(lease.task_id, lease.token, lease.generation, lease_seconds)

    def renew_task_lease(self, task_id, owner_token, lease_seconds=3600, generation=None):
        """兼容旧调用：返回新的到期时间字符串。"""
        return self._renew(task_id, owner_token, generation, lease_seconds).expires_at

    def _renew(self, task_id, owner_token, generation, lease_seconds):
        now_dt = datetime.now(timezone.utc)
        now = lease_now()
        seconds = 3600 if lease_seconds is None else lease_seconds
        expires = (now_dt + timedelta(
            seconds=max(MIN_LEASE_SECONDS, int(seconds))
        )).isoformat(timespec="milliseconds")
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT owner_token, generation, expires_at FROM task_leases WHERE task_id=?",
                (task_id,),
            ).fetchone()
            if row is None:
                raise LeaseLost("任务执行租约已丢失，停止继续生产：%s" % task_id)
            if row["owner_token"] != owner_token:
                raise LeaseLost("任务执行租约已被其他执行者接管：%s" % task_id)
            if generation is not None and int(row["generation"]) != int(generation):
                raise LeaseLost(
                    "任务执行租约代次已失效（当前 %s，持有 %s）：%s" %
                    (row["generation"], generation, task_id)
                )
            if row["expires_at"] <= now:
                raise LeaseLost("任务执行租约已过期，需重新获取：%s" % task_id)
            current_generation = int(row["generation"])
            cur = conn.execute(
                """UPDATE task_leases SET expires_at=?, updated_at=?
                   WHERE task_id=? AND owner_token=? AND generation=?""",
                (expires, now, task_id, owner_token, current_generation),
            )
            if cur.rowcount != 1:
                raise LeaseLost("任务执行租约续期失败：%s" % task_id)
        return TaskLease(task_id, owner_token, current_generation, expires)

    def release_task_lease(self, task_id, owner_token, generation=None):
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if generation is None:
                cur = conn.execute(
                    "DELETE FROM task_leases WHERE task_id=? AND owner_token=?",
                    (task_id, owner_token),
                )
            else:
                cur = conn.execute(
                    """DELETE FROM task_leases
                       WHERE task_id=? AND owner_token=? AND generation=?""",
                    (task_id, owner_token, int(generation)),
                )
            return cur.rowcount == 1

    def force_release_task_lease(self, task_id):
        """仅在确认原生产进程已退出后使用。"""
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            cur = conn.execute(
                "DELETE FROM task_leases WHERE task_id=?", (task_id,)
            )
            return cur.rowcount == 1

    def get_task_lease(self, task_id):
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM task_leases WHERE task_id=?", (task_id,)
            ).fetchone()
            return dict(row) if row else None

    def verify_lease(self, task_id, owner_token, generation=None):
        """只读校验当前是否仍持有租约；失败抛 LeaseLost。"""
        with self._connect() as conn:
            self._assert_fence(conn, task_id, (owner_token, generation))
            row = conn.execute(
                "SELECT * FROM task_leases WHERE task_id=?", (task_id,)
            ).fetchone()
        return dict(row)

    def add_event(self, task_id, event_type, message="", step_name=None, details=None):
        with self._connect() as conn:
            self._event(conn, task_id, step_name, event_type, message, details or {})

    def list_events(self, task_id):
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM task_events WHERE task_id=? ORDER BY event_id",
                (task_id,),
            ).fetchall()
            out = []
            for row in rows:
                item = dict(row)
                item["details"] = _json_load(item.pop("details_json"), {})
                out.append(item)
            return out

    @staticmethod
    def _event(conn, task_id, step_name, event_type, message, details):
        conn.execute(
            """INSERT INTO task_events
               (task_id, step_name, event_type, message, details_json, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (task_id, step_name, event_type, message, _json_dump(details), utc_now()),
        )

    @staticmethod
    def _decode_step(row):
        item = dict(row)
        item["input"] = _json_load(item.pop("input_json"), {})
        item["output"] = _json_load(item.pop("output_json"), None)
        return item

    @staticmethod
    def _decode_evidence(row):
        item = dict(row)
        item["value"] = _json_load(item.pop("value_json"), None)
        item["metadata"] = _json_load(item.pop("metadata_json"), {})
        return item

    @staticmethod
    def _decode_artifact(row):
        item = dict(row)
        item["metadata"] = _json_load(item.pop("metadata_json"), {})
        return item
