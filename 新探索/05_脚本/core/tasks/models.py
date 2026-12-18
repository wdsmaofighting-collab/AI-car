# -*- coding: utf-8 -*-
"""任务中心的数据模型与状态定义。"""
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Optional


TASK_PENDING = "pending"
TASK_RUNNING = "running"
TASK_COMPLETED = "completed"
TASK_FAILED = "failed"
TASK_NEEDS_HUMAN = "needs_human"

STEP_PENDING = "pending"
STEP_RUNNING = "running"
STEP_SUCCEEDED = "succeeded"
STEP_FAILED = "failed"
STEP_NEEDS_HUMAN = "needs_human"

TASK_STATUSES = {
    TASK_PENDING, TASK_RUNNING, TASK_COMPLETED, TASK_FAILED, TASK_NEEDS_HUMAN,
}
STEP_STATUSES = {
    STEP_PENDING, STEP_RUNNING, STEP_SUCCEEDED, STEP_FAILED, STEP_NEEDS_HUMAN,
}

TASK_TRANSITIONS = {
    TASK_PENDING: {TASK_RUNNING, TASK_FAILED, TASK_NEEDS_HUMAN},
    TASK_RUNNING: {TASK_COMPLETED, TASK_FAILED, TASK_NEEDS_HUMAN},
    TASK_FAILED: {TASK_RUNNING, TASK_NEEDS_HUMAN},
    TASK_NEEDS_HUMAN: {TASK_PENDING, TASK_RUNNING},
    TASK_COMPLETED: set(),
}


@dataclass
class WorkflowStep:
    """一个工作流步骤。handler 接收上下文 dict，返回可 JSON 序列化的结果。"""
    name: str
    handler: Callable[[Dict[str, Any]], Any]
    max_attempts: int = 2
    version: str = "1"

    def __post_init__(self):
        if not self.name or not self.name.strip():
            raise ValueError("步骤名称不能为空")
        if self.max_attempts < 1:
            raise ValueError("max_attempts 必须至少为 1")


@dataclass
class WorkflowResult:
    task_id: str
    status: str
    outputs: Dict[str, Any] = field(default_factory=dict)
    failed_step: Optional[str] = None
    error: Optional[str] = None


class HumanInterventionRequired(Exception):
    """步骤遇到不能安全自动处理的问题，应暂停并等待人工判断。"""


class TaskStateConflict(RuntimeError):
    """并发迁移竞争失败：当前状态已被其他执行者改变。"""


class LeaseLost(RuntimeError):
    """执行租约丢失、过期或被其他执行者接管：本进程不得继续写入。"""


class StepInputConflict(ValueError):
    """同一步骤的输入发生变化：不得继续复用旧 output。"""
