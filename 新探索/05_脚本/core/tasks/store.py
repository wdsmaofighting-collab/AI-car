# -*- coding: utf-8 -*-
"""SQLite 任务存储：任务、步骤、产物和事件统一持久化。"""
import hashlib
import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from core.tasks.models import (
    TASK_STATUSES, TASK_TRANSITIONS, STEP_STATUSES,
    TASK_PENDING, STEP_PENDING,
)


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def default_db_path():
    """默认放在用户配置目录，避免任务数据库、日志和缓存进入 Git。"""
    override = os.environ.get("AI_CAR_TASK_DB", "").strip()
    if override:
        return os.path.abspath(os.path.expanduser(override))
    return str(Path.home() / ".ai-car" / "runtime" / "tasks.sqlite3")


def _json_dump(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str)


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
                    finished_at TEXT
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
            conn.execute("PRAGMA user_version=1")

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

    def set_task_status(self, task_id, status, error=None, result=None):
        if status not in TASK_STATUSES:
            raise ValueError("未知任务状态：%s" % status)
        now = utc_now()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT status FROM tasks WHERE task_id=?", (task_id,)
            ).fetchone()
            if row is None:
                raise KeyError("任务不存在：%s" % task_id)
            old = row["status"]
            if status != old and status not in TASK_TRANSITIONS[old]:
                raise ValueError("非法任务状态迁移：%s -> %s" % (old, status))
            started = now if status == "running" and old != "running" else None
            finished = now if status in ("completed", "failed", "needs_human") else None
            conn.execute(
                """UPDATE tasks SET status=?, error=?, result_json=COALESCE(?, result_json),
                   updated_at=?, started_at=COALESCE(started_at, ?),
                   finished_at=? WHERE task_id=?""",
                (status, error, _json_dump(result) if result is not None else None,
                 now, started, finished, task_id),
            )
            self._event(conn, task_id, None, "task_status",
                        "%s -> %s" % (old, status), {"error": error} if error else {})
        return self.get_task(task_id)

    def ensure_step(self, task_id, step_name, step_order, version="1", input_data=None):
        idem = hashlib.sha256(
            ("%s:%s:%s" % (task_id, step_name, version)).encode("utf-8")
        ).hexdigest()
        now = utc_now()
        with self._connect() as conn:
            conn.execute(
                """INSERT OR IGNORE INTO task_steps
                   (task_id, step_name, step_order, status, idempotency_key,
                    input_json, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (task_id, step_name, int(step_order), STEP_PENDING, idem,
                 _json_dump(input_data or {}), now),
            )
            row = conn.execute(
                "SELECT * FROM task_steps WHERE task_id=? AND step_name=?",
                (task_id, step_name),
            ).fetchone()
            if row["idempotency_key"] != idem:
                raise ValueError(
                    "步骤版本已变化，请使用新的 step name 或显式迁移：%s" % step_name
                )
            return self._decode_step(row)

    def start_step(self, task_id, step_name):
        now = utc_now()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT status, attempts FROM task_steps WHERE task_id=? AND step_name=?",
                (task_id, step_name),
            ).fetchone()
            if row is None:
                raise KeyError("步骤不存在：%s" % step_name)
            if row["status"] == "succeeded":
                return self.get_step(task_id, step_name)
            conn.execute(
                """UPDATE task_steps SET status='running', attempts=attempts+1,
                   error=NULL, started_at=?, finished_at=NULL, updated_at=?
                   WHERE task_id=? AND step_name=?""",
                (now, now, task_id, step_name),
            )
            self._event(conn, task_id, step_name, "step_started",
                        "步骤开始，第 %d 次尝试" % (row["attempts"] + 1), {})
        return self.get_step(task_id, step_name)

    def finish_step(self, task_id, step_name, output=None):
        now = utc_now()
        with self._connect() as conn:
            cur = conn.execute(
                """UPDATE task_steps SET status='succeeded', output_json=?, error=NULL,
                   finished_at=?, updated_at=?
                   WHERE task_id=? AND step_name=?""",
                (_json_dump(output), now, now, task_id, step_name),
            )
            if cur.rowcount != 1:
                raise KeyError("步骤不存在：%s" % step_name)
            self._event(conn, task_id, step_name, "step_succeeded", "步骤完成", {})
        return self.get_step(task_id, step_name)

    def fail_step(self, task_id, step_name, error, needs_human=False):
        status = "needs_human" if needs_human else "failed"
        now = utc_now()
        with self._connect() as conn:
            cur = conn.execute(
                """UPDATE task_steps SET status=?, error=?, finished_at=?, updated_at=?
                   WHERE task_id=? AND step_name=?""",
                (status, str(error), now, now, task_id, step_name),
            )
            if cur.rowcount != 1:
                raise KeyError("步骤不存在：%s" % step_name)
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

    def add_artifact(self, task_id, kind, path, step_name=None, metadata=None):
        artifact_id = uuid.uuid4().hex
        now = utc_now()
        with self._connect() as conn:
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
            conn.execute(
                """UPDATE task_steps SET status='pending', error=NULL,
                   finished_at=NULL, updated_at=? WHERE task_id=? AND step_name=?""",
                (now, task_id, step_name),
            )
            payload = _json_load(task["payload_json"], {}) or {}
            resolution = resolution or {}
            if resolution.get("reuse_existing") is True:
                approved = list(payload.get("approved_existing") or [])
                if step_name not in approved:
                    approved.append(step_name)
                payload["approved_existing"] = approved
            conn.execute(
                """UPDATE tasks SET status='pending', error=NULL, finished_at=NULL,
                   payload_json=?, updated_at=? WHERE task_id=?""",
                (_json_dump(payload), now, task_id)
            )
            self._event(conn, task_id, step_name, "human_gate_resolved",
                        "人工处理完成，允许重新执行",
                        resolution)
        return self.get_task(task_id)

    def acquire_task_lease(self, task_id, lease_seconds=3600):
        """原子获取单任务执行租约，阻止两个进程同时生产同一任务。"""
        now_dt = datetime.now(timezone.utc)
        now = now_dt.isoformat(timespec="seconds")
        expires = (now_dt + timedelta(seconds=max(60, int(lease_seconds)))).isoformat(
            timespec="seconds"
        )
        token = uuid.uuid4().hex
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            exists = conn.execute(
                "SELECT 1 FROM tasks WHERE task_id=?", (task_id,)
            ).fetchone()
            if exists is None:
                raise KeyError("任务不存在：%s" % task_id)
            row = conn.execute(
                "SELECT owner_token, expires_at FROM task_leases WHERE task_id=?",
                (task_id,),
            ).fetchone()
            if row and row["expires_at"] > now:
                raise RuntimeError(
                    "任务正在由另一个进程执行，租约到期时间：%s" % row["expires_at"]
                )
            conn.execute(
                """INSERT INTO task_leases(task_id, owner_token, expires_at, updated_at)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(task_id) DO UPDATE SET
                     owner_token=excluded.owner_token,
                     expires_at=excluded.expires_at,
                     updated_at=excluded.updated_at""",
                (task_id, token, expires, now),
            )
        return token

    def renew_task_lease(self, task_id, owner_token, lease_seconds=3600):
        now_dt = datetime.now(timezone.utc)
        now = now_dt.isoformat(timespec="seconds")
        expires = (now_dt + timedelta(seconds=max(60, int(lease_seconds)))).isoformat(
            timespec="seconds"
        )
        with self._connect() as conn:
            cur = conn.execute(
                """UPDATE task_leases SET expires_at=?, updated_at=?
                   WHERE task_id=? AND owner_token=?""",
                (expires, now, task_id, owner_token),
            )
            if cur.rowcount != 1:
                raise RuntimeError("任务执行租约已丢失，停止继续生产")
        return expires

    def release_task_lease(self, task_id, owner_token):
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM task_leases WHERE task_id=? AND owner_token=?",
                (task_id, owner_token),
            )
            return cur.rowcount == 1

    def force_release_task_lease(self, task_id):
        """仅在确认原生产进程已退出后使用。"""
        with self._connect() as conn:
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
