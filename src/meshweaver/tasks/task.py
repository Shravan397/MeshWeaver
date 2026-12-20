"""Task model and execution status lifecycle."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4


class TaskStatus(Enum):
    """Possible execution states for a task."""

    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


class TaskLifecycleStage(str, Enum):
    """Detailed lifecycle checkpoints recorded for observability."""

    CREATED = "CREATED"
    SUBMITTED = "SUBMITTED"
    QUEUED = "QUEUED"
    SCHEDULED = "SCHEDULED"
    ASSIGNED = "ASSIGNED"
    ACCEPTED = "ACCEPTED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    RETRYING = "RETRYING"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


@dataclass
class Task:
    """Represent a task submitted for execution."""

    task_type: str
    payload: dict[str, Any]
    name: str | None = None
    timeout_seconds: float | None = None
    max_retries: int = 3
    task_id: str = field(default_factory=lambda: str(uuid4()), init=False)
    status: TaskStatus = field(default=TaskStatus.PENDING, init=False)
    created_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc),
        init=False,
    )
    started_at: datetime | None = field(default=None, init=False)
    completed_at: datetime | None = field(default=None, init=False)
    lifecycle_history: list[dict[str, Any]] = field(default_factory=list, init=False)

    def __post_init__(self) -> None:
        if not self.lifecycle_history:
            self.record_stage(TaskLifecycleStage.CREATED, "Task object created")

    def record_stage(
        self,
        stage: TaskLifecycleStage | str,
        detail: str = "",
        *,
        worker_id: str | None = None,
        attempt: int | None = None,
    ) -> None:
        """Append a timestamped lifecycle event to this task's history."""
        stage_name = (
            stage.value if isinstance(stage, TaskLifecycleStage) else str(stage)
        )
        entry: dict[str, Any] = {
            "stage": stage_name,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "detail": detail,
        }
        if worker_id is not None:
            entry["worker_id"] = worker_id
        if attempt is not None:
            entry["attempt"] = attempt
        self.lifecycle_history.append(entry)

    def snapshot(self) -> Task:
        """Return a detached copy preserving init=False identity and state fields."""
        cloned = Task.__new__(Task)
        cloned.task_type = self.task_type
        cloned.payload = copy.deepcopy(self.payload)
        cloned.name = self.name
        cloned.timeout_seconds = self.timeout_seconds
        cloned.max_retries = self.max_retries
        cloned.task_id = self.task_id
        cloned.status = self.status
        cloned.created_at = self.created_at
        cloned.started_at = self.started_at
        cloned.completed_at = self.completed_at
        cloned.lifecycle_history = [dict(item) for item in self.lifecycle_history]
        return cloned

    def update_status(self, new_status: TaskStatus) -> None:
        """Update task status when the transition is valid."""
        allowed_transitions = {
            TaskStatus.PENDING: {TaskStatus.RUNNING, TaskStatus.CANCELLED},
            TaskStatus.RUNNING: {
                TaskStatus.COMPLETED,
                TaskStatus.FAILED,
                TaskStatus.CANCELLED,
                TaskStatus.EXPIRED,
            },
            TaskStatus.COMPLETED: set(),
            TaskStatus.FAILED: set(),
            TaskStatus.CANCELLED: set(),
            TaskStatus.EXPIRED: set(),
        }

        if not isinstance(new_status, TaskStatus):
            raise ValueError("new_status must be a TaskStatus value")

        if new_status not in allowed_transitions[self.status]:
            raise ValueError(
                f"Invalid task status transition: "
                f"{self.status.value} -> {new_status.value}"
            )

        now = datetime.now(timezone.utc)
        if new_status == TaskStatus.RUNNING and self.started_at is None:
            self.started_at = now
        if new_status in {
            TaskStatus.COMPLETED,
            TaskStatus.FAILED,
            TaskStatus.CANCELLED,
            TaskStatus.EXPIRED,
        }:
            self.completed_at = now
        self.status = new_status

    def reset_for_retry(self, reason: str = "Task reset for retry") -> None:
        """Return a running task to PENDING without changing its identity."""
        if self.status != TaskStatus.RUNNING:
            raise ValueError("Only RUNNING tasks can be reset for retry")
        self.status = TaskStatus.PENDING
        self.record_stage(TaskLifecycleStage.RETRYING, reason)
